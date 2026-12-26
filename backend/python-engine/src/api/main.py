
"""
NightPulse AI - FastAPI Service
Exposes validated analytics reports through REST API.
"""

import json
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.ai.base_agent import BaseAgent

from src.analytics.analytics_engine import (
    LAUNCH_DATE,
    canonicalize_delivered_orders,
    parse_ist,
    money,
)



# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[4]

REPORT_DIR = (
    PROJECT_ROOT
    / "backend"
    / "python-engine"
    / "reports"
)

ANALYTICS_REPORT = REPORT_DIR / "analytics_report.json"
ANALYTICS_SUMMARY = REPORT_DIR / "analytics_summary.txt"

# --------------------------------------------------
# DATASET PATHS FOR M5 DRILL-DOWN
# --------------------------------------------------

DATASET_DIR = PROJECT_ROOT / "datasets"

RAW_DIR = DATASET_DIR / "raw"
PROCESSED_DIR = DATASET_DIR / "processed"

DELIVERED_ORDERS = PROCESSED_DIR / "delivered_orders.csv"
REFUND_RECORDS = PROCESSED_DIR / "refund_records.csv"

STORES_DATA = RAW_DIR / "stores.csv"
RIDER_COST_DATA = RAW_DIR / "cost_rider_by_hour.csv"
COST_SHEET = RAW_DIR / "cost_sheet.json"


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="NightPulse AI API",
    description="Business analytics and decision intelligence API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


# --------------------------------------------------
# HELPER
# --------------------------------------------------

def load_analytics_report():
    if not ANALYTICS_REPORT.exists():
        raise HTTPException(
            status_code=404,
            detail="Analytics report not found. Run analytics_engine.py first.",
        )

    try:
        with ANALYTICS_REPORT.open("r", encoding="utf-8") as file:
            return json.load(file)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="Analytics report contains invalid JSON.",
        )


# --------------------------------------------------
# M5: DRILL-DOWN DATA ENGINE
# --------------------------------------------------

DATA_DIR = PROJECT_ROOT / "datasets"
PROCESSED_DIR = DATA_DIR / "processed"
RAW_DIR = DATA_DIR / "raw"


@lru_cache(maxsize=1)
def load_drilldown_data():
    """Load and prepare canonical financial data for M5."""

    required_files = [
        PROCESSED_DIR / "delivered_orders.csv",
        PROCESSED_DIR / "refund_records.csv",
        RAW_DIR / "stores.csv",
        RAW_DIR / "cost_rider_by_hour.csv",
        RAW_DIR / "cost_sheet.json",
        RAW_DIR / "experiment_assignment.csv",
    ]

    for path in required_files:
        if not path.exists():
            raise FileNotFoundError(f"Required file not found: {path}")

    delivered = pd.read_csv(
    PROCESSED_DIR / "delivered_orders.csv",
    low_memory=False,
    dtype={
        "city": "category",
        "source_system": "category",
        "status": "category",
        "promo_code": "category",
    },
)

    refunds = pd.read_csv(
        PROCESSED_DIR / "refund_records.csv",
        low_memory=False
    )

    stores = pd.read_csv(RAW_DIR / "stores.csv")
    rider_costs = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    experiment = pd.read_csv(RAW_DIR / "experiment_assignment.csv")

    with (RAW_DIR / "cost_sheet.json").open(
        "r", encoding="utf-8"
    ) as file:
        cost_sheet = json.load(file)

    # Canonicalize repeated delivered order IDs.
    delivered["created_at"] = parse_ist(delivered["created_at"])
    delivered, _ = canonicalize_delivered_orders(delivered)

    # Release source-only columns after duplicate validation.
    unused_columns = [
        c for c in [
            "rider_id", "status", "promo_code", "is_test",
            "source_system", "source_systems"
        ]
        if c in delivered.columns
    ]
    delivered.drop(columns=unused_columns, inplace=True)

    if delivered["created_at"].isna().any():
        raise ValueError("Invalid timestamps found in delivered orders.")

    # Validate and map experiment assignment to customers.
    required_assignment_columns = {
        "customer_id", "experiment_group", "assigned_at"
    }

    if not required_assignment_columns.issubset(experiment.columns):
        raise ValueError("Experiment assignment file has missing columns.")

    experiment["customer_id"] = (
        experiment["customer_id"].astype(str).str.strip()
    )

    experiment["experiment_group"] = (
        experiment["experiment_group"].astype(str).str.strip().str.lower()
    )

    if experiment["customer_id"].duplicated().any():
        raise ValueError("Duplicate customer IDs in experiment assignment.")

    if not experiment["experiment_group"].isin(
        ["control", "free_delivery"]
    ).all():
        raise ValueError("Unexpected experiment group found.")

    delivered["customer_id"] = (
        delivered["customer_id"].astype(str).str.strip()
    )

    # Map experiment fields without creating a full-size merged DataFrame.
    experiment_lookup = experiment.set_index("customer_id")

    delivered["experiment_group"] = (
        delivered["customer_id"]
        .map(experiment_lookup["experiment_group"])
        .fillna("not_assigned")
    )

    delivered["assigned_at"] = delivered["customer_id"].map(
        experiment_lookup["assigned_at"]
    )

    del experiment_lookup

    # Attribute refunds to their original delivered orders.
    refunds["original_order_id"] = (
        refunds["order_id"]
        .astype(str)
        .str.replace(r"-R$", "", regex=True)
    )

    refund_match = refunds["original_order_id"].isin(
        delivered["order_id"].astype(str)
    )

    if not refund_match.all():
        raise ValueError(
            f"{int((~refund_match).sum())} refund records "
            "could not be matched to delivered orders."
        )

    refunds["gmv"] = pd.to_numeric(
        refunds["gmv"], errors="coerce"
    )

    if refunds["gmv"].isna().any():
        raise ValueError("Invalid refund GMV values found.")

    refund_by_order = refunds.groupby(
        "original_order_id"
    )["gmv"].sum()

    delivered["refund_gmv"] = (
        delivered["order_id"]
        .astype(str)
        .map(refund_by_order)
        .fillna(0.0)
    )

    # Validate and prepare store reference data.
    stores["night_enabled"] = (
        stores["night_enabled"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )

    if stores["store_id"].duplicated().any():
        raise ValueError("Duplicate store IDs found in stores.csv.")

    # Normalize IDs before mapping.
    stores["store_id"] = (
        stores["store_id"].astype(str).str.strip()
    )

    delivered["store_id"] = (
        delivered["store_id"].astype(str).str.strip()
    )

    stores["city"] = stores["city"].astype(str).str.strip()

    store_ids = set(stores["store_id"])
    order_store_ids = set(delivered["store_id"].dropna())

    if not order_store_ids.issubset(store_ids):
        raise ValueError("Some delivered orders have unknown store IDs.")

    store_city_map = (
        stores.set_index("store_id")["city"].to_dict()
    )

    store_night_map = (
        stores.set_index("store_id")["night_enabled"].to_dict()
    )

    delivered["city"] = delivered["store_id"].map(store_city_map)

    delivered["night_enabled"] = (
        delivered["store_id"]
        .map(store_night_map)
        .fillna(False)
    )

    # Validate hourly rider costs.
    rider_costs["hour"] = pd.to_numeric(
        rider_costs["hour"], errors="raise"
    ).astype(int)

    rider_costs["rider_cost_per_order"] = pd.to_numeric(
        rider_costs["rider_cost_per_order"], errors="raise"
    )

    if (
        rider_costs["hour"].duplicated().any()
        or set(rider_costs["hour"]) != set(range(24))
        or rider_costs["rider_cost_per_order"].isna().any()
    ):
        raise ValueError(
            "Hourly rider cost data must contain one valid cost "
            "for every hour from 0 to 23."
        )

    rider_cost_map = rider_costs.set_index(
        "hour"
    )["rider_cost_per_order"].to_dict()

    # Prepare order-level financial calculations.
    numeric_columns = [
        "gmv", "discount", "delivery_fee"
    ]

    for column in numeric_columns:
        delivered[column] = pd.to_numeric(
            delivered[column], errors="coerce"
        )

    if delivered[numeric_columns].isna().any().any():
        raise ValueError("Invalid financial values in delivered orders.")

    delivered["hour"] = delivered["created_at"].dt.hour
    delivered["order_date"] = delivered["created_at"].dt.date

    # Monday-start calendar week based on IST order date.
    delivered["week_start"] = delivered["order_date"].apply(
        lambda date: (date - pd.Timedelta(days=date.weekday())).isoformat()
    )

    delivered["is_night"] = delivered["hour"].between(0, 3)
    delivered["since_launch"] = delivered["created_at"] >= LAUNCH_DATE

    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(
        cost_sheet["night_store_cost_per_store_per_night_inr"]
    )

    delivered["rider_cost"] = delivered["hour"].map(rider_cost_map)

    delivered["net_revenue_before_refunds"] = (
        gross_margin * (delivered["gmv"] - delivered["discount"])
        + delivered["delivery_fee"]
    )

    delivered["net_revenue_after_refunds"] = (
        delivered["net_revenue_before_refunds"]
        + gross_margin * delivered["refund_gmv"]
    )

    delivered["packaging_cost"] = packaging_cost
    delivered["variable_cost"] = (
        delivered["rider_cost"] + delivered["packaging_cost"]
    )

    required_order_columns = [
        "created_at",
        "customer_id",
        "store_id",
        "city",
        "hour",
        "order_date",
        "week_start",
        "experiment_group",
        "assigned_at",
        "gmv",
        "refund_gmv",
        "discount",
        "delivery_fee",
        "net_revenue_after_refunds",
        "rider_cost",
        "packaging_cost",
        "delivered_minutes",
        "promised_minutes",
    ]

    launch_orders = delivered.loc[
        delivered["since_launch"],
        required_order_columns
    ].copy()

    del delivered
    if launch_orders.empty:
        raise ValueError("No delivered orders found since launch.")

    analysis_end_date = launch_orders["created_at"].max().date()

    calendar_nights = pd.date_range(
        start=LAUNCH_DATE.date(),
        end=analysis_end_date,
        freq="D"
    )

    night_enabled_stores = stores.loc[
        stores["night_enabled"]
    ].copy()

    return {
        "orders": launch_orders,
        "stores": stores.copy(),
        "night_enabled_stores": night_enabled_stores,
        "rider_cost_map": rider_cost_map,
        "gross_margin": gross_margin,
        "packaging_cost": packaging_cost,
        "store_night_cost": store_night_cost,
        "calendar_nights": len(calendar_nights),
        "analysis_end_date": str(analysis_end_date),
    }


# --------------------------------------------------
# ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "project": "NightPulse AI",
        "message": "Business Analytics API is running.",
        "version": "1.0.0",
        "documentation": "/docs",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "NightPulse AI API",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/analytics")
def get_all_analytics():
    report = load_analytics_report()

    return {
        "project": report.get("project"),
        "analysis_window": report.get("analysis_window"),
        "validation": report.get("validation"),
        "answers": report.get("answers"),
        "methodology_notes": report.get("methodology_notes"),
    }


@app.get("/api/v1/analytics/summary")
def get_analytics_summary():
    if not ANALYTICS_SUMMARY.exists():
        raise HTTPException(
            status_code=404,
            detail="Analytics summary not found.",
        )

    return {
        "summary": ANALYTICS_SUMMARY.read_text(encoding="utf-8")
    }



# --------------------------------------------------
# M5: CITY -> STORE -> HOUR DRILL-DOWN API
# --------------------------------------------------

@app.get("/api/v1/drilldown")
def get_drilldown(
    city: str | None = Query(default=None),
    store_id: str | None = Query(default=None),
    hour: int | None = Query(default=None, ge=0, le=23),
    week_start: str | None = Query(default=None),
    experiment_group: str | None = Query(default=None),
):
    try:
        data = load_drilldown_data()

        orders = data["orders"]
        stores = data["stores"]

        # Available filter options.
        available_cities = sorted(
            stores["city"].dropna().unique().tolist()
        )

        if city is not None and city not in available_cities:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown city: {city}"
            )

        available_weeks = sorted(orders["week_start"].dropna().unique().tolist())
        available_groups = ["free_delivery", "control"]

        if week_start is not None and week_start not in available_weeks:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown week: {week_start}"
            )

        if experiment_group is not None and experiment_group not in available_groups:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown experiment group: {experiment_group}"
            )

        # Validate store selection.
        selected_store = None

        if store_id is not None:
            matching_stores = stores[
                stores["store_id"] == str(store_id)
            ]

            if matching_stores.empty:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unknown store ID: {store_id}"
                )

            selected_store = matching_stores.iloc[0]

            if city is not None and selected_store["city"] != city:
                raise HTTPException(
                    status_code=400,
                    detail="Selected store does not belong to selected city."
                )

            if city is None:
                city = selected_store["city"]

        # Apply cascading filters.
        filtered = orders

        if city is not None:
            filtered = filtered[filtered["city"] == city]

        if store_id is not None:
            filtered = filtered[
                filtered["store_id"] == str(store_id)
            ]

        if hour is not None:
            filtered = filtered[filtered["hour"] == hour]

        if week_start is not None:
            filtered = filtered[
                filtered["week_start"] == week_start
            ]

        if experiment_group is not None:
            filtered = filtered[
                (filtered["experiment_group"] == experiment_group)
                & (filtered["order_date"] > pd.to_datetime(
                    filtered["assigned_at"]
                ).dt.date)
            ]

        # Determine eligible stores for fixed night cost.
        eligible_stores = data["night_enabled_stores"]

        if city is not None:
            eligible_stores = eligible_stores[
                eligible_stores["city"] == city
            ]

        if store_id is not None:
            eligible_stores = eligible_stores[
                eligible_stores["store_id"] == str(store_id)
            ]

        # Calculate fixed cost for the selected calendar period.
        if week_start is not None:
            selected_week_start = pd.to_datetime(week_start).date()
            selected_week_end = selected_week_start + pd.Timedelta(days=6)

            launch_date = LAUNCH_DATE.date()
            analysis_end = pd.to_datetime(
                data["analysis_end_date"]
            ).date()

            period_start = max(selected_week_start, launch_date)
            period_end = min(selected_week_end, analysis_end)

            selected_calendar_nights = (
                max((period_end - period_start).days + 1, 0)
            )
        else:
            selected_calendar_nights = data["calendar_nights"]

        # Shared store fixed costs are not assigned to an experiment
        # group because they are not customer-group-specific.
        if experiment_group is not None:
            fixed_cost = 0.0
        else:
            total_fixed_cost = (
                len(eligible_stores)
                * selected_calendar_nights
                * data["store_night_cost"]
            )

            # Allocate fixed night cost equally across 00:00-03:59.
            if hour is not None:
                fixed_cost = (
                    total_fixed_cost / 4
                    if 0 <= hour <= 3
                    else 0.0
                )
            else:
                fixed_cost = total_fixed_cost

        # Calculate filtered financial metrics.
        order_count = len(filtered)

        gmv = float(filtered["gmv"].sum())
        refund_gmv = float(filtered["refund_gmv"].sum())
        net_gmv = gmv + refund_gmv

        discount = float(filtered["discount"].sum())
        delivery_fee = float(filtered["delivery_fee"].sum())

        net_revenue = float(
            filtered["net_revenue_after_refunds"].sum()
        )

        rider_cost = float(filtered["rider_cost"].sum())
        packaging_cost = float(filtered["packaging_cost"].sum())

        contribution_before_store_cost = (
            net_revenue - rider_cost - packaging_cost
        )

        contribution_margin = (
            contribution_before_store_cost - fixed_cost
        )

        # Operational metrics.
        if order_count:
            aov = gmv / order_count
            net_revenue_per_order = net_revenue / order_count
            contribution_per_order = (
                contribution_margin / order_count
            )

            on_time_count = int(
                (
                    filtered["delivered_minutes"]
                    <= filtered["promised_minutes"]
                ).sum()
            )

            on_time_rate = (
                on_time_count / order_count * 100
            )

            customer_orders = filtered.groupby(
                "customer_id"
            ).size()

            repeat_rate = (
                float((customer_orders >= 2).sum())
                / len(customer_orders)
                * 100
            )

        else:
            aov = 0.0
            net_revenue_per_order = 0.0
            contribution_per_order = 0.0
            on_time_count = 0
            on_time_rate = 0.0
            repeat_rate = 0.0

        # Cascading store options.
        available_stores = stores

        if city is not None:
            available_stores = available_stores[
                available_stores["city"] == city
            ]

        store_options = (
            available_stores[
                ["store_id", "city", "night_enabled"]
            ]
            .sort_values("store_id")
            .to_dict(orient="records")
        )

        return {
            "filters": {
                "city": city,
                "store_id": store_id,
                "hour": hour,
                "week_start": week_start,
                "experiment_group": experiment_group,
            },
            "filter_options": {
                "cities": available_cities,
                "stores": store_options,
                "hours": list(range(24)),
                "weeks": available_weeks,
                "experiment_groups": available_groups,
            },
            "analysis": {
                "analysis_end_date": data["analysis_end_date"],
                "calendar_nights": (
                    selected_calendar_nights
                ),
                "orders": order_count,
                "gmv": round(gmv, 2),
                "refund_gmv": round(refund_gmv, 2),
                "net_gmv": round(net_gmv, 2),
                "discount": round(discount, 2),
                "delivery_fee": round(delivery_fee, 2),
                "aov": round(aov, 2),
                "net_revenue_after_refunds": round(net_revenue, 2),
                "rider_cost": round(rider_cost, 2),
                "packaging_cost": round(packaging_cost, 2),
                "contribution_before_store_cost": round(
                    contribution_before_store_cost, 2
                ),
                "night_store_cost": round(fixed_cost, 2),
                "contribution_margin": round(
                    contribution_margin, 2
                ),
                "net_revenue_per_order": round(
                    net_revenue_per_order, 2
                ),
                "contribution_per_order": round(
                    contribution_per_order, 2
                ),
                "on_time_orders": on_time_count,
                "on_time_rate_percent": round(on_time_rate, 2),
                "repeat_rate_percent": round(repeat_rate, 2),
            },
            "methodology": {
                "fixed_cost": (
                    "INR 2300 per night-enabled store per calendar night, "
                    "including zero-order nights."
                ),
                "hourly_allocation": (
                    "Total fixed night-store cost is divided equally "
                    "across hours 00:00, 01:00, 02:00 and 03:00. "
                    "Daytime hours receive zero night-store cost."
                ),
                "repeat_rate": (
                    "Percentage of customers in the selected data "
                    "who placed at least two orders."
                ),
                "week_filter": (
                    "Weeks run Monday through Sunday using IST order dates. "
                    "Weekly fixed store costs include only calendar nights "
                    "within the selected week and analysis window."
                ),
                "experiment_group_filter": (
                    "Customer assignments are mapped using customer_id. "
                    "Experiment-group orders are counted only after the "
                    "assignment date (2026-09-28), beginning 2026-09-29. "
                    "Shared store fixed costs are excluded from group-level "
                    "contribution margin because they are not group-specific."
                ),
            },
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Drill-down calculation failed: {str(exc)}"
        )


@app.get("/api/v1/analytics/{question_id}")
def get_single_answer(question_id: str):
    report = load_analytics_report()
    answers = report.get("answers", {})

    if question_id not in answers:
        raise HTTPException(
            status_code=404,
            detail=f"Question '{question_id}' not found.",
        )

    return {
        "question_id": question_id,
        "result": answers[question_id],
    }


# --------------------------------------------------
# ASK NIGHTPULSE AI
# --------------------------------------------------

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.post("/api/v1/ask")
def ask_nightpulse(request: AskRequest):
    report = load_analytics_report()

    analytics_context = {
        "project": report.get("project", {}),
        "analysis_window": report.get("analysis_window", {}),
        "validation": report.get("validation", {}),
        "answers": report.get("answers", {}),
        "methodology_notes": report.get("methodology_notes", {}),
    }

    try:
        agent = BaseAgent()
        answer = agent.ask(
            question=request.question,
            analytics_context=analytics_context,
        )

        return {
            "project": "NightPulse AI",
            "question": request.question,
            "answer": answer,
        }

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))




