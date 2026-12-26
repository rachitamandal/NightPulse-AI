
"""
NightPulse AI - 12-question business analytics engine.

Inputs:
    datasets/processed/delivered_orders.csv
    datasets/processed/refund_records.csv
    datasets/raw/experiment_assignment.csv
    datasets/raw/cost_rider_by_hour.csv
    datasets/raw/stores.csv
    datasets/raw/orders.csv
    datasets/raw/cost_sheet.json
    backend/python-engine/reports/cleaning_report.json

Outputs:
    backend/python-engine/reports/analytics_report.json
    backend/python-engine/reports/analytics_summary.txt

This script reads source files and writes reports only.
It does not modify datasets.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[4]
RAW = ROOT / "datasets" / "raw"
PROCESSED = ROOT / "datasets" / "processed"
REPORTS = ROOT / "backend" / "python-engine" / "reports"

LAUNCH_DATE = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
IST = "Asia/Kolkata"
TZ_SUFFIX = re.compile(r"(?:Z|[+-]\d{2}:?\d{2})$", re.IGNORECASE)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")

    return pd.read_csv(path, low_memory=False)


def parse_ist(values: pd.Series) -> pd.Series:
    """Explicit timezone timestamps are converted to IST; naive values are IST."""

    s = values.astype("string").str.strip()
    has_tz = s.str.contains(TZ_SUFFIX, na=False)

    out = pd.Series(
        pd.NaT,
        index=values.index,
        dtype=f"datetime64[ns, {IST}]"
    )

    if has_tz.any():
        parsed = pd.to_datetime(
            s[has_tz],
            errors="coerce",
            utc=True
        )
        out.loc[s[has_tz].index] = parsed.dt.tz_convert(IST)

    if (~has_tz).any():
        parsed = pd.to_datetime(
            s[~has_tz],
            errors="coerce",
            format="mixed"
        )

        out.loc[s[~has_tz].index] = parsed.dt.tz_localize(
            IST,
            ambiguous="NaT",
            nonexistent="NaT"
        )

    return out


def money(value: float) -> float:
    return round(float(value), 2)


def pct(numerator: float, denominator: float) -> float | None:
    if denominator == 0:
        return None

    return round(
        float(numerator) / float(denominator) * 100,
        2
    )


def canonicalize_delivered_orders(
    delivered: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """
    Collapse repeated delivered order IDs only when business fields match.

    source_system is excluded from comparison because the same order
    may appear in multiple source systems. Conflicting business records
    stop the analysis.
    """

    if delivered["order_id"].isna().any():
        raise ValueError(
            "Delivered dataset contains missing order IDs."
        )

    business_columns = [
        column for column in delivered.columns
        if column not in ["order_id", "source_system"]
    ]

    duplicate_mask = delivered.duplicated("order_id", keep=False)
    duplicate_rows = delivered.loc[duplicate_mask]

    duplicate_ids = int(duplicate_rows["order_id"].nunique())

    cross_source_duplicate_ids = 0

    if "source_system" in delivered.columns and not duplicate_rows.empty:
        cross_source_duplicate_ids = int(
            duplicate_rows.groupby("order_id")["source_system"]
            .nunique()
            .gt(1)
            .sum()
        )

    # Validate business conflicts only among duplicated order IDs.
    business_variants = duplicate_rows[
        ["order_id"] + business_columns
    ].drop_duplicates()

    conflicting_ids = business_variants.loc[
        business_variants.duplicated("order_id", keep=False),
        "order_id"
    ].unique()

    if len(conflicting_ids) > 0:
        raise ValueError(
            "Conflicting business records found for order IDs: "
            + ", ".join(map(str, conflicting_ids[:10]))
        )

    # Build source-system labels only for duplicated IDs.
    if "source_system" in delivered.columns:
        if not duplicate_rows.empty:
            source_map = duplicate_rows.groupby("order_id")[
                "source_system"
            ].agg(
                lambda values: " | ".join(
                    sorted(set(values.dropna().astype(str)))
                )
            )
            mapped_sources = delivered["order_id"].map(source_map)
            original_sources = (
                delivered["source_system"].astype("string").fillna("")
            )
            delivered["source_systems"] = mapped_sources.fillna(
                original_sources
            )
        else:
            delivered["source_systems"] = (
                delivered["source_system"].astype("string").fillna("")
            )

    original_rows = len(delivered)

    delivered.drop_duplicates(
        subset=["order_id"],
        keep="first",
        inplace=True
    )

    duplicate_rows_collapsed = original_rows - len(delivered)

    audit = {
        "duplicate_order_ids_identified": duplicate_ids,
        "duplicate_rows_collapsed": duplicate_rows_collapsed,
        "cross_source_duplicate_order_ids": cross_source_duplicate_ids,
        "conflicting_business_order_ids": int(len(conflicting_ids)),
        "canonical_delivered_orders": int(len(delivered)),
        "delivered_order_ids_unique_after_canonicalization": (
            not delivered["order_id"].duplicated().any()
        )
    }

    return delivered, audit


def main() -> None:

    REPORTS.mkdir(parents=True, exist_ok=True)

    print("[1/8] Loading cleaned transactions and reference data...")

    delivered = read_csv(PROCESSED / "delivered_orders.csv")
    refunds = read_csv(PROCESSED / "refund_records.csv")
    assignments = read_csv(RAW / "experiment_assignment.csv")
    rider_costs = read_csv(RAW / "cost_rider_by_hour.csv")
    stores = read_csv(RAW / "stores.csv")
    raw_orders = read_csv(RAW / "orders.csv")

    with (RAW / "cost_sheet.json").open(
        "r", encoding="utf-8"
    ) as f:
        cost_sheet = json.load(f)

    with (REPORTS / "cleaning_report.json").open(
        "r", encoding="utf-8"
    ) as f:
        cleaning_report = json.load(f)

    required_delivered = {
        "order_id",
        "customer_id",
        "store_id",
        "city",
        "created_at",
        "gmv",
        "discount",
        "delivery_fee",
        "promised_minutes",
        "delivered_minutes"
    }

    missing = required_delivered - set(delivered.columns)

    if missing:
        raise ValueError(
            f"Delivered dataset missing columns: {sorted(missing)}"
        )

    required_refund = {"order_id", "created_at", "gmv"}
    missing_refund = required_refund - set(refunds.columns)

    if missing_refund:
        raise ValueError(
            f"Refund dataset missing columns: {sorted(missing_refund)}"
        )

    required_assignment = {
        "customer_id",
        "experiment_group",
        "assigned_at"
    }

    missing_assignment = required_assignment - set(assignments.columns)

    if missing_assignment:
        raise ValueError(
            f"Experiment assignment file missing columns: "
            f"{sorted(missing_assignment)}"
        )

    print("[2/8] Parsing timestamps and validating order/refund relationships...")

    delivered["created_at"] = parse_ist(delivered["created_at"])
    refunds["created_at"] = parse_ist(refunds["created_at"])

    if delivered["created_at"].isna().any():
        raise ValueError(
            "Delivered data contains invalid timestamps. Fix before analysis."
        )

    if refunds["created_at"].isna().any():
        raise ValueError(
            "Refund data contains invalid timestamps. Fix before analysis."
        )

    delivered, deduplication_audit = canonicalize_delivered_orders(
        delivered
    )

    print(
        "Repeated order IDs identified: "
        f"{deduplication_audit['duplicate_order_ids_identified']}"
    )

    print(
        "Duplicate rows safely collapsed: "
        f"{deduplication_audit['duplicate_rows_collapsed']}"
    )

    print(
        "Canonical delivered orders: "
        f"{deduplication_audit['canonical_delivered_orders']}"
    )

    # Link refund records to their original delivered orders.
    refunds["original_order_id"] = (
        refunds["order_id"]
        .astype(str)
        .str.replace(r"-R$", "", regex=True)
    )

    refund_match = refunds["original_order_id"].isin(
        delivered["order_id"]
    )

    if not refund_match.all():
        raise ValueError(
            f"{int((~refund_match).sum())} refund rows "
            "do not match a delivered order."
        )

    refunds["gmv"] = pd.to_numeric(
        refunds["gmv"],
        errors="coerce"
    )

    if refunds["gmv"].isna().any():
        raise ValueError(
            "Refund dataset contains missing or invalid GMV values."
        )

    refund_by_order = refunds.groupby(
        "original_order_id"
    )["gmv"].sum()

    delivered["refund_gmv"] = (
        delivered["order_id"]
        .map(refund_by_order)
        .fillna(0.0)
    )

    delivered["hour"] = delivered["created_at"].dt.hour
    delivered["order_date"] = delivered["created_at"].dt.date

    delivered["is_night"] = delivered["hour"].between(0, 3)

    delivered["since_launch"] = (
        delivered["created_at"] >= LAUNCH_DATE
    )

    launch_orders = delivered.loc[
        delivered["since_launch"]
    ].copy()

    launch_night = launch_orders.loc[
        launch_orders["is_night"]
    ].copy()

    launch_day = launch_orders.loc[
        ~launch_orders["is_night"]
    ].copy()

    print("[3/8] Calculating delivery, AOV, repeat and refund metrics...")

    # Q1: Unique cleaned delivered orders.
    q1 = len(delivered)

    # Q2: Net GMV by city since launch.
    city_delivered = launch_orders.groupby("city")["gmv"].sum()
    city_refunds = launch_orders.groupby("city")["refund_gmv"].sum()

    city_net_gmv = (
        city_delivered + city_refunds
    ).sort_values(ascending=False)

    # Q3: Night-order share.
    q3 = pct(len(launch_night), len(launch_orders))

    # Q4: Average order value.
    def aov(frame: pd.DataFrame) -> float | None:
        if frame.empty:
            return None

        return money(frame["gmv"].sum() / len(frame))

    # Q5: On-time delivery percentage.
    def on_time(frame: pd.DataFrame) -> dict:

        valid = (
            frame["delivered_minutes"].notna()
            & frame["promised_minutes"].notna()
        )

        denom = int(valid.sum())

        ontime = int(
            (
                frame.loc[valid, "delivered_minutes"]
                <= frame.loc[valid, "promised_minutes"]
            ).sum()
        )

        return {
            "on_time_orders": ontime,
            "orders_with_delivery_time": denom,
            "missing_delivery_time_orders": int(len(frame) - denom),
            "on_time_percentage": pct(ontime, denom)
        }

    # Q8: Night repeat customer rate.
    night_customer_counts = launch_night.groupby("customer_id").size()

    customers_with_night = int(night_customer_counts.shape[0])
    repeat_customers = int((night_customer_counts >= 2).sum())

    q8 = pct(repeat_customers, customers_with_night)

    # Q9: Refund rate by original order value.
    def refund_rate(frame: pd.DataFrame) -> dict:

        gross = float(frame["gmv"].sum())
        refunded = float(frame["refund_gmv"].sum())

        return {
            "original_gmv_inr": money(gross),
            "refunded_gmv_inr_absolute": money(abs(refunded)),
            "refund_rate_percentage": pct(abs(refunded), gross)
        }

    print("[4/8] Calculating contribution margin with store-night costs...")

    gross_margin = float(cost_sheet["gross_margin_on_goods"])
    packaging_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(
        cost_sheet["night_store_cost_per_store_per_night_inr"]
    )

    rider_costs["hour"] = pd.to_numeric(
        rider_costs["hour"], errors="raise"
    ).astype(int)

    rider_costs["rider_cost_per_order"] = pd.to_numeric(
        rider_costs["rider_cost_per_order"], errors="raise"
    )

    if (
        rider_costs["hour"].duplicated().any()
        or set(rider_costs["hour"]) != set(range(24))
    ):
        raise ValueError(
            "Hourly rider cost file must contain exactly one row for each hour 0-23."
        )

    if rider_costs["rider_cost_per_order"].isna().any():
        raise ValueError(
            "Hourly rider cost file contains missing cost values."
        )

    rider_cost_map = (
        rider_costs.set_index("hour")[
            "rider_cost_per_order"
        ].to_dict()
    )

    stores["night_enabled"] = (
        stores["night_enabled"]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )

    night_enabled_stores = stores.loc[
        stores["night_enabled"]
    ].copy()

    if launch_orders.empty:
        raise ValueError(
            "No delivered orders found on or after the launch date."
        )

    launch_end_date = launch_orders["created_at"].max().date()

    calendar_nights = pd.date_range(
        start=LAUNCH_DATE.date(),
        end=launch_end_date,
        freq="D"
    )

    store_night_count = int(
        len(night_enabled_stores) * len(calendar_nights)
    )

    total_night_store_cost = (
        store_night_count * store_night_cost
    )

    delivered["rider_cost"] = delivered["hour"].map(rider_cost_map)

    if delivered["rider_cost"].isna().any():
        raise ValueError(
            "Some orders do not have an hourly rider cost."
        )

    delivered["net_revenue_before_refunds"] = (
        gross_margin * (delivered["gmv"] - delivered["discount"])
        + delivered["delivery_fee"]
    )

    delivered["refund_revenue_impact"] = (
        gross_margin * delivered["refund_gmv"]
    )

    delivered["net_revenue_after_refunds"] = (
        delivered["net_revenue_before_refunds"]
        + delivered["refund_revenue_impact"]
    )

    delivered["variable_cost"] = (
        delivered["rider_cost"] + packaging_cost
    )

    delivered["contribution_before_store_cost"] = (
        delivered["net_revenue_after_refunds"]
        - delivered["variable_cost"]
    )

    # Rebuild launch subsets AFTER financial columns are calculated.
    launch_orders = delivered.loc[
        delivered["since_launch"]
    ].copy()

    launch_night = launch_orders.loc[
        launch_orders["is_night"]
    ].copy()

    launch_day = launch_orders.loc[
        ~launch_orders["is_night"]
    ].copy()

    # Allocate store costs to each city.
    city_store_count = (
        night_enabled_stores.groupby("city")["store_id"].nunique()
    )

    city_store_cost = (
        city_store_count * len(calendar_nights) * store_night_cost
    )

    def contribution_summary(
        frame: pd.DataFrame,
        store_cost: float = 0.0
    ) -> dict:

        n = len(frame)

        net_rev = float(
            frame["net_revenue_after_refunds"].sum()
        ) if n else 0.0

        rider = float(
            frame["rider_cost"].sum()
        ) if n else 0.0

        packaging = n * packaging_cost

        contribution_before_store_cost = (
            net_rev - rider - packaging
        )

        contribution_after_store_cost = (
            contribution_before_store_cost - store_cost
        )

        return {
            "orders": int(n),
            "net_revenue_after_refunds_inr": money(net_rev),
            "rider_cost_inr": money(rider),
            "packaging_cost_inr": money(packaging),
            "contribution_before_store_cost_inr": money(
                contribution_before_store_cost
            ),
            "contribution_before_store_cost_per_order_inr": (
                money(contribution_before_store_cost / n)
                if n else None
            ),
            "night_store_cost_inr": money(store_cost),
            "night_store_cost_per_order_inr": (
                money(store_cost / n) if n else None
            ),
            "contribution_margin_inr": money(
                contribution_after_store_cost
            ),
            "contribution_margin_per_order_inr": (
                money(contribution_after_store_cost / n)
                if n else None
            )
        }

    night_cm = contribution_summary(
        launch_night,
        total_night_store_cost
    )

    day_cm = contribution_summary(
        launch_day,
        0.0
    )

    city_cm = {}

    for city in sorted(launch_orders["city"].dropna().unique()):

        city_night = launch_night.loc[
            launch_night["city"] == city
        ]

        city_cm[city] = contribution_summary(
            city_night,
            float(city_store_cost.get(city, 0.0))
        )

    city_cm_ranked = sorted(
        city_cm.items(),
        key=lambda item: (
            float("inf")
            if item[1]["contribution_margin_per_order_inr"] is None
            else item[1]["contribution_margin_per_order_inr"]
        )
    )

    most_negative_city = (
        city_cm_ranked[0][0] if city_cm_ranked else None
    )

    # ---------------------------------------------------------
    # M2: HOURLY AND CITY-WISE UNIT ECONOMICS
    # ---------------------------------------------------------

    # The fixed night-store cost is allocated equally across
    # four night hours for reporting. This is an assumption,
    # not a measurement of actual hourly store expenditure.

    hourly_unit_economics = []

    hourly_night_fixed_cost = total_night_store_cost / 4

    for hour in range(24):

        hour_orders = launch_orders.loc[
            launch_orders["hour"] == hour
        ].copy()

        fixed_cost = (
            hourly_night_fixed_cost if hour < 4 else 0.0
        )

        hourly_summary = contribution_summary(
            hour_orders,
            fixed_cost
        )

        hourly_unit_economics.append({
            "hour": hour,
            "hour_label": f"{hour:02d}:00-{hour:02d}:59",
            "period": "night" if hour < 4 else "day",
            **hourly_summary
        })

    # City-wise night and day contribution margin.
    city_unit_economics = {}

    for city in sorted(launch_orders["city"].dropna().unique()):

        city_orders = launch_orders.loc[
            launch_orders["city"] == city
        ].copy()

        city_night_orders = city_orders.loc[
            city_orders["is_night"]
        ]

        city_day_orders = city_orders.loc[
            ~city_orders["is_night"]
        ]

        city_fixed_cost = float(
            city_store_cost.get(city, 0.0)
        )

        city_unit_economics[city] = {
            "night": contribution_summary(
                city_night_orders,
                city_fixed_cost
            ),
            "day": contribution_summary(
                city_day_orders,
                0.0
            )
        }

    print("[5/8] Calculating randomized experiment results...")

    # Validate experiment assignment records.
    assignments = assignments.copy()

    if assignments["customer_id"].isna().any():
        raise ValueError(
            "Experiment assignments contain missing customer IDs."
        )

    assignments["customer_id"] = (
        assignments["customer_id"].astype(str).str.strip()
    )

    if (assignments["customer_id"] == "").any():
        raise ValueError(
            "Experiment assignments contain blank customer IDs."
        )

    if assignments["customer_id"].duplicated().any():

        examples = assignments.loc[
            assignments["customer_id"].duplicated(keep=False),
            "customer_id"
        ].head(10).tolist()

        raise ValueError(
            "Experiment assignments contain duplicate customer IDs: "
            + ", ".join(map(str, examples))
        )

    if assignments["experiment_group"].isna().any():
        raise ValueError(
            "Experiment assignments contain missing experiment groups."
        )

    assignments["experiment_group"] = (
        assignments["experiment_group"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    valid_groups = {"free_delivery", "control"}

    observed_groups = set(assignments["experiment_group"].unique())

    if observed_groups != valid_groups:
        raise ValueError(
            "Expected exactly the following experiment groups: "
            "free_delivery and control. "
            f"Found: {sorted(observed_groups)}"
        )

    # Parse assignment dates.
    assignments["assigned_at_parsed"] = pd.to_datetime(
        assignments["assigned_at"],
        errors="coerce"
    )

    if assignments["assigned_at_parsed"].isna().any():
        raise ValueError(
            "Experiment assignments contain invalid assigned_at dates."
        )

    assignment_dates = (
        assignments["assigned_at_parsed"].dt.date.unique()
    )

    if len(assignment_dates) != 1:
        raise ValueError(
            "This experiment analysis expects one common assignment date. "
            f"Found: {list(assignment_dates)}"
        )

    assignment_date = pd.Timestamp(assignment_dates[0])

    # The assignment file contains a date but no exact assignment time.
    # Exclude the entire assignment date to avoid including pre-assignment
    # orders from that same day.
    experiment_start_date = (
        assignment_date + pd.Timedelta(days=1)
    )

    experiment_start_ist = experiment_start_date.tz_localize(IST)

    experiment_end_ist = launch_orders["created_at"].max()

    if experiment_start_ist > experiment_end_ist:
        raise ValueError(
            "No delivered orders are available after the experiment "
            "assignment date."
        )

    # Count canonical delivered orders on the assignment date.
    assignment_day_orders = delivered.loc[
        delivered["created_at"].dt.date == assignment_date.date()
    ]

    # Only post-assignment-date night orders are used for Q12.
    experiment_night_orders = delivered.loc[
        (delivered["created_at"] >= experiment_start_ist)
        & (delivered["created_at"] <= experiment_end_ist)
        & delivered["is_night"]
    ].copy()

    # Every customer with a post-assignment night order must belong
    # to the assignment cohort.
    delivered_experiment_customers = set(
        experiment_night_orders["customer_id"].dropna().astype(str)
    )

    assigned_customers = set(assignments["customer_id"])

    unmatched_experiment_customers = (
        delivered_experiment_customers - assigned_customers
    )

    if unmatched_experiment_customers:
        examples = sorted(unmatched_experiment_customers)[:10]

        raise ValueError(
            "Post-assignment night orders contain customers missing "
            "from the experiment assignment cohort: "
            + ", ".join(examples)
        )

    night_orders_by_customer = (
        experiment_night_orders.groupby("customer_id")
        .size()
        .rename("night_orders")
    )

    experiment = assignments.merge(
        night_orders_by_customer,
        left_on="customer_id",
        right_index=True,
        how="left",
        validate="one_to_one"
    )

    experiment["night_orders"] = (
        experiment["night_orders"].fillna(0).astype(int)
    )

    group_results = {}
    group_arrays = {}

    experiment_group_orders = experiment_night_orders.merge(
        assignments[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one"
    )

    for group in ["free_delivery", "control"]:

        vals = experiment.loc[
            experiment["experiment_group"] == group,
            "night_orders"
        ].to_numpy(dtype=float)

        if len(vals) < 2:
            raise ValueError(
                f"Experiment group '{group}' must contain at least "
                "two assigned customers."
            )

        if not pd.Series(vals).notna().all():
            raise ValueError(
                f"Missing night-order observations in group: {group}"
            )

        group_arrays[group] = vals

        group_order_rows = experiment_group_orders.loc[
            experiment_group_orders["experiment_group"] == group
        ]

        group_order_count = len(group_order_rows)

        group_gmv = float(group_order_rows["gmv"].sum())
        group_net_revenue = float(
            group_order_rows["net_revenue_after_refunds"].sum()
        )
        group_rider_cost = float(
            group_order_rows["rider_cost"].sum()
        )
        group_packaging_cost = (
            group_order_count * packaging_cost
        )
        group_contribution = float(
            group_order_rows["contribution_before_store_cost"].sum()
        )

        group_results[group] = {
            "assigned_users": int(len(vals)),
            "night_orders": int(vals.sum()),
            "night_orders_per_assigned_user": round(
                float(vals.mean()), 6
            ),
            "customers_with_at_least_one_night_order": int(
                (vals > 0).sum()
            ),
            "customers_with_zero_night_orders": int(
                (vals == 0).sum()
            ),
            "night_order_conversion_percentage": round(
                float((vals > 0).sum() / len(vals) * 100), 2
            ),
            "night_order_aov_inr": (
                round(group_gmv / group_order_count, 2)
                if group_order_count else None
            ),
            "net_revenue_after_refunds_inr": round(
                group_net_revenue, 2
            ),
            "rider_cost_inr": round(group_rider_cost, 2),
            "packaging_cost_inr": round(group_packaging_cost, 2),
            "contribution_before_store_cost_inr": round(
                group_contribution, 2
            ),
            "contribution_before_store_cost_per_night_order_inr": (
                round(group_contribution / group_order_count, 2)
                if group_order_count else None
            )
        }

    free_values = group_arrays["free_delivery"]
    control_values = group_arrays["control"]

    free_rate = float(free_values.mean())
    control_rate = float(control_values.mean())

    # Absolute and relative lift.
    absolute_lift = free_rate - control_rate

    lift = (
        (absolute_lift / control_rate) * 100
        if control_rate > 0
        else None
    )

    # Welch's independent two-sample t-test.
    welch = stats.ttest_ind(
        free_values,
        control_values,
        equal_var=False,
        nan_policy="raise"
    )

    # Welch-Satterthwaite degrees of freedom.
    n_free = len(free_values)
    n_control = len(control_values)

    var_free = float(free_values.var(ddof=1))
    var_control = float(control_values.var(ddof=1))

    component_free = var_free / n_free
    component_control = var_control / n_control

    standard_error = (
        component_free + component_control
    ) ** 0.5

    denominator = (
        (component_free ** 2 / (n_free - 1))
        + (component_control ** 2 / (n_control - 1))
    )

    if denominator <= 0 or standard_error <= 0:
        raise ValueError(
            "Unable to calculate a valid Welch confidence interval."
        )

    degrees_freedom = (
        (component_free + component_control) ** 2
        / denominator
    )

    confidence_level = 0.95

    critical_value = stats.t.ppf(
        1 - (1 - confidence_level) / 2,
        degrees_freedom
    )

    # 95% confidence interval for absolute lift.
    absolute_ci_lower = (
        absolute_lift - critical_value * standard_error
    )

    absolute_ci_upper = (
        absolute_lift + critical_value * standard_error
    )

    # Approximate 95% confidence interval for relative lift.
    relative_lift_ci = None

    if control_rate > 0:

        relative_standard_error = (
            (
                var_free / n_free
            ) / (control_rate ** 2)
            +
            (
                (free_rate ** 2 * var_control)
                / (n_control * control_rate ** 4)
            )
        ) ** 0.5

        relative_lift_ci = {
            "lower_percentage": round(
                (
                    lift / 100
                    - critical_value * relative_standard_error
                ) * 100,
                2
            ),
            "upper_percentage": round(
                (
                    lift / 100
                    + critical_value * relative_standard_error
                ) * 100,
                2
            ),
            "method": "Welch-based delta method approximation"
        }

    # Experiment allocation balance check.
    total_assigned = n_free + n_control

    free_allocation_percentage = (
        n_free / total_assigned * 100
    )

    control_allocation_percentage = (
        n_control / total_assigned * 100
    )

    # This test assumes the intended allocation ratio was 50:50.
    allocation_test = stats.binomtest(
        k=n_free,
        n=total_assigned,
        p=0.5,
        alternative="two-sided"
    )

    allocation_balance = {
        "assumed_target_allocation": "50:50",
        "free_delivery_allocation_percentage": round(
            free_allocation_percentage, 2
        ),
        "control_allocation_percentage": round(
            control_allocation_percentage, 2
        ),
        "allocation_difference_percentage_points": round(
            abs(
                free_allocation_percentage
                - control_allocation_percentage
            ),
            2
        ),
        "binomial_test_p_value": float(
            allocation_test.pvalue
        ),
        "balanced_at_5_percent_significance": bool(
            allocation_test.pvalue >= 0.05
        ),
        "interpretation": (
            "This checks group-size balance under an assumed 50:50 "
            "allocation. It does not prove randomization or baseline "
            "covariate balance."
        )
    }

    # Weekly experiment trend for novelty-effect analysis.
    first_week_start = (
        experiment_start_ist.normalize()
        - pd.Timedelta(days=experiment_start_ist.weekday())
    )
    last_week_start = (
        experiment_end_ist.normalize()
        - pd.Timedelta(days=experiment_end_ist.weekday())
    )

    weekly_calendar = pd.date_range(
        start=first_week_start,
        end=last_week_start,
        freq="W-MON"
    )

    weekly_results = []

    for week_start in weekly_calendar:
        week_end = min(
            week_start + pd.Timedelta(days=6),
            experiment_end_ist.normalize()
        )

        actual_week_start = max(
            week_start,
            experiment_start_ist.normalize()
        )

        week_orders = experiment_night_orders.loc[
            (experiment_night_orders["created_at"] >= actual_week_start)
            & (
                experiment_night_orders["created_at"]
                < week_end + pd.Timedelta(days=1)
            )
        ]

        weekly_customer_orders = (
            week_orders.groupby("customer_id")
            .size()
            .rename("night_orders")
        )

        weekly_experiment = assignments[
            ["customer_id", "experiment_group"]
        ].merge(
            weekly_customer_orders,
            left_on="customer_id",
            right_index=True,
            how="left",
            validate="one_to_one"
        )

        weekly_experiment["night_orders"] = (
            weekly_experiment["night_orders"]
            .fillna(0)
            .astype(int)
        )

        free_week = weekly_experiment.loc[
            weekly_experiment["experiment_group"] == "free_delivery",
            "night_orders"
        ].to_numpy(dtype=float)

        control_week = weekly_experiment.loc[
            weekly_experiment["experiment_group"] == "control",
            "night_orders"
        ].to_numpy(dtype=float)

        free_week_mean = float(sum(free_week) / len(free_week))
        control_week_mean = float(sum(control_week) / len(control_week))

        weekly_absolute_lift = (
            free_week_mean - control_week_mean
        )

        weekly_relative_lift = (
            weekly_absolute_lift / control_week_mean * 100
            if control_week_mean > 0
            else None
        )

        free_week_converters = int(sum(x > 0 for x in free_week))
        control_week_converters = int(sum(x > 0 for x in control_week))

        weekly_results.append({
            "week_start": str(actual_week_start.date()),
            "week_end": str(week_end.date()),
            "partial_week": bool(
                actual_week_start != week_start
                or week_end != week_start + pd.Timedelta(days=6)
            ),
            "free_delivery": {
                "assigned_users": int(len(free_week)),
                "night_orders": int(sum(free_week)),
                "users_with_night_orders": free_week_converters,
                "night_order_conversion_percentage": round(
                    free_week_converters / len(free_week) * 100, 2
                ),
                "night_orders_per_assigned_user": round(
                    free_week_mean, 6
                )
            },
            "control": {
                "assigned_users": int(len(control_week)),
                "night_orders": int(sum(control_week)),
                "users_with_night_orders": control_week_converters,
                "night_order_conversion_percentage": round(
                    control_week_converters / len(control_week) * 100, 2
                ),
                "night_orders_per_assigned_user": round(
                    control_week_mean, 6
                )
            },
            "absolute_lift_night_orders_per_user": round(
                weekly_absolute_lift, 6
            ),
            "relative_lift_percentage": (
                round(weekly_relative_lift, 2)
                if weekly_relative_lift is not None
                else None
            )
        })

    experiment_results = {
        "weekly_trend": weekly_results,

        "groups": group_results,

        "absolute_lift_night_orders_per_user": round(
            absolute_lift, 6
        ),

        "relative_lift_percentage": (
            round(lift, 2) if lift is not None else None
        ),

        "absolute_lift_95_percent_confidence_interval": {
            "lower": round(float(absolute_ci_lower), 6),
            "upper": round(float(absolute_ci_upper), 6)
        },

        "relative_lift_95_percent_confidence_interval": (
            relative_lift_ci
        ),

        "welch_two_sided_p_value": float(welch.pvalue),

        "statistically_significant_at_5_percent": bool(
            welch.pvalue < 0.05
        ),

        "welch_degrees_of_freedom": round(
            float(degrees_freedom), 2
        ),

        "allocation_balance_check": allocation_balance,

        "analysis_unit": (
            "assigned customer; zero-night-order customers included"
        ),

        "experiment_analysis_window": {
            "assignment_date": str(assignment_date.date()),
            "analysis_start_date_exclusive_of_assignment_day": str(
                experiment_start_date.date()
            ),
            "analysis_end_timestamp_ist": str(experiment_end_ist),
            "assignment_date_orders_excluded": int(
                len(assignment_day_orders)
            ),
            "post_assignment_night_order_rows": int(
                len(experiment_night_orders)
            ),
            "assigned_customers": int(len(assignments)),
            "customers_with_post_assignment_night_orders": int(
                len(delivered_experiment_customers)
            ),
            "assigned_customers_without_night_orders": int(
                len(assignments) - len(delivered_experiment_customers)
            )
        },

        "interpretation_note": (
            "This is an observed post-assignment group comparison. "
            "The assignment file contains a date but no exact assignment "
            "time, so all orders on the assignment date are excluded. "
            "Treatment exposure or free-delivery redemption was not "
            "independently verified; therefore the observed difference "
            "should not be presented as definitive proof of causal impact."
        )
    }

    print("[6/8] Building answers for all 12 business questions...")

    q2 = [
        {"city": city, "net_gmv_inr": money(value)}
        for city, value in city_net_gmv.items()
    ]

    q4 = {
        "night_aov_inr": aov(launch_night),
        "day_aov_inr": aov(launch_day)
    }

    q5 = {
        "night": on_time(launch_night),
        "day": on_time(launch_day)
    }

    q9 = {
        "night": refund_rate(launch_night),
        "day": refund_rate(launch_day)
    }

    raw_ts = raw_orders["created_at"].astype("string").str.strip()

    q11 = int(raw_ts.str.contains(TZ_SUFFIX, na=False).sum())
    answers = {
        "Q1_cleaned_delivered_orders_all_16_weeks": {
            "answer": int(q1),
            "definition": (
                "Unique delivered orders after safe order ID "
                "canonicalization and test-order exclusion."
            )
        },

        "Q2_net_gmv_by_city_since_launch": {
            "answer": q2,
            "definition": (
                "Delivered GMV plus linked negative refund GMV, "
                "grouped by original order city."
            )
        },

        "Q3_night_share_since_launch": {
            "answer_percentage": q3,
            "night_orders": int(len(launch_night)),
            "all_delivered_orders_since_launch": int(len(launch_orders)),
            "definition": (
                "Night is 00:00 inclusive to 04:00 exclusive IST."
            )
        },

        "Q4_night_vs_day_aov_since_launch": {
            "answer": q4,
            "definition": (
                "Delivered GMV divided by delivered order count; "
                "refunds excluded from AOV."
            )
        },

        "Q5_night_vs_day_on_time_percentage": {
            "answer": q5,
            "definition": (
                "Delivered minutes <= promised minutes; rows missing "
                "delivered_minutes excluded from denominator."
            )
        },

        "Q6_night_vs_day_contribution_margin_per_order": {
            "answer": {
                "night": night_cm,
                "day": day_cm
            },
            "cost_assumptions": {
                "gross_margin_on_goods": gross_margin,
                "packaging_cost_per_order_inr": packaging_cost,
                "night_store_cost_per_store_per_night_inr": store_night_cost,
                "night_enabled_stores": int(len(night_enabled_stores)),
                "calendar_nights_since_launch_inclusive": int(
                    len(calendar_nights)
                ),
                "store_nights_including_zero_order_nights": store_night_count,
                "total_night_store_cost_inr": money(total_night_store_cost),
                "analysis_end_date_ist": str(launch_end_date)
            },
            "business_interpretation": (
                "Night contribution before fixed store costs and after "
                "variable costs is reported separately. The final night "
                "contribution deducts all allocated night-enabled "
                "store-night costs, including zero-order store-nights. "
                "A negative final contribution therefore does not mean "
                "each night order is intrinsically unprofitable."
            ),
            "definition": (
                "Net revenue after linked refund impact less rider "
                "and packaging costs; all night-enabled store-night "
                "costs are deducted from night contribution, including "
                "zero-order store-nights."
            )
        },

        "Q7_city_with_lowest_night_contribution_margin_per_order": {
            "answer": most_negative_city,
            "city_contribution_details": city_cm
        },

        "M2_hourly_unit_economics": {
            "answer": hourly_unit_economics,
            "fixed_cost_allocation_method": (
                "Total night-store cost is divided equally "
                "among the four night hours (00:00-04:00 IST)."
            ),
            "definition": (
                "Hourly net revenue after refunds minus rider "
                "and packaging costs, with allocated night-store "
                "cost for the four night hours. Both before-store-cost "
                "and after-store-cost contribution are reported."
            )
        },

        "M2_city_unit_economics": {
            "answer": city_unit_economics,
            "definition": (
                "Contribution margin by city, separately for "
                "night and day. Night includes allocated fixed "
                "store-night costs, including zero-order nights."
            )
        },

        "Q8_night_repeat_rate_since_launch": {
            "answer_percentage": q8,
            "customers_with_at_least_one_night_order": customers_with_night,
            "customers_with_two_or_more_night_orders": repeat_customers,
            "definition": (
                "Among customers with at least one night order, "
                "percentage with two or more."
            )
        },

        "Q9_night_vs_day_refund_rate": {
            "answer": q9,
            "definition": (
                "Absolute linked refunded GMV divided by original "
                "delivered GMV; attributed by original order's night/day time."
            )
        },

        "Q10_duplicate_order_rows_removed": {
            "answer": int(
                cleaning_report["cleaning_policy"][
                    "exact_duplicate_rows_removed"
                ]
            ),
            "definition": (
                "Exact duplicate rows removed by the data-cleaning "
                "pipeline. This is separate from repeated order IDs "
                "collapsed during analytics."
            )
        },

        "Q11_raw_rows_with_timezone_stamps": {
            "answer": q11,
            "definition": (
                "Raw created_at values with an explicit Z or numeric "
                "UTC offset; not inferred from naive timestamps."
            )
        },

        "Q12_free_delivery_experiment_night_orders_per_assigned_user": {
            "answer": experiment_results,
            "definition": (
                "Post-assignment-date comparison using all assigned "
                "customers, including customers with zero night orders. "
                "The entire assignment date is excluded because the "
                "assignment file does not provide an exact assignment time."
            )
        }
    }

    print("[7/8] Writing analytics reports...")

    report = {

        "project": "NightPulse AI",

        "analysis_window": {
            "launch_date_ist": str(LAUNCH_DATE.date()),
            "last_delivered_order_date_ist": str(launch_end_date),
            "night_definition_ist": "00:00:00 <= time < 04:00:00"
        },

        "validation": {
            "delivered_order_ids_unique": (
                not delivered["order_id"].duplicated().any()
            ),
            "delivered_order_deduplication": deduplication_audit,
            "refund_records": int(len(refunds)),
            "refund_records_matched_to_delivered_orders": int(
                refund_match.sum()
            ),
            "unmatched_refund_records": int((~refund_match).sum()),
            "delivered_rows_with_missing_delivery_minutes": int(
                delivered["delivered_minutes"].isna().sum()
            ),
            "experiment_assignment": {
                "assignment_customer_ids_unique": bool(
                    assignments["customer_id"].is_unique
                ),
                "assignment_customer_ids_missing": int(
                    assignments["customer_id"].isna().sum()
                ),
                "assignment_dates": [
                    str(date) for date in assignment_dates
                ],
                "assignment_groups_present": sorted(observed_groups),
                "both_expected_groups_present": (
                    observed_groups == valid_groups
                ),
                "assigned_customer_count": int(len(assignments)),
                "post_assignment_night_order_customers_matched": int(
                    len(delivered_experiment_customers)
                ),
                "post_assignment_night_order_customers_unmatched": int(
                    len(unmatched_experiment_customers)
                ),
                "assignment_date_orders_excluded_from_q12": int(
                    len(assignment_day_orders)
                ),
                "q12_analysis_start_date": str(
                    experiment_start_date.date()
                ),
                "q12_analysis_end_timestamp_ist": str(
                    experiment_end_ist
                ),
                "zero_order_assigned_customers_included": True
            }
        },

        "answers": answers,

        "methodology_notes": [
            "Raw files were not modified.",
            "The cleaning pipeline removed exact duplicate rows and excluded test orders.",
            "Repeated delivered order IDs are canonicalized only after verifying that all business fields match.",
            "Conflicting business records stop the analytics pipeline instead of being silently deleted.",
            "Source-system provenance is preserved in the source_systems column before canonicalization.",
            "Refund transactions are linked by stripping the -R suffix and attributed to the original delivered order.",
            "AOV uses delivered GMV and delivered order count; refund effects are separately reported.",
            "Contribution margin subtracts linked refund revenue impact, rider cost, packaging cost, and applicable store-night costs.",
            "Night store costs include every night-enabled store for every calendar night from launch through the last delivered order date, even if a store had zero night orders.",
            "Experiment comparison uses assigned customer as the unit of analysis and includes zero-order customers.",
            "The experiment assignment file provides a date but no exact assignment time.",
            "All delivered orders on the assignment date are excluded from Q12 to avoid potentially including pre-assignment activity.",
            "Q12 analysis starts on the calendar day after the assignment date.",
            "The allocation balance test assumes a 50:50 target and checks group-size balance only.",
            "Treatment exposure and free-delivery redemption were not independently verified.",
            "The Q12 result is an observed post-assignment group difference and should not be described as definitive causal proof.",
            "M2 reports contribution margin separately for all 24 hourly bands.",
            "Hourly night-store fixed costs are allocated equally across the four night hours for reporting purposes; this is an allocation assumption, not measured hourly store expenditure.",
            "M2 city-wise unit economics reports both night and day contribution margins for every city.",
            "Daytime contribution margin does not include night-store fixed costs.",
            "Hourly contribution before store cost is reported separately from contribution after allocated fixed store cost."
        ]
    }

    report_path = REPORTS / "analytics_report.json"

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    summary_lines = [
        "NIGHTPULSE AI - ANALYTICS SUMMARY",
        f"Analysis window: {LAUNCH_DATE.date()} to {launch_end_date}",
        ""
    ]

    for key, value in answers.items():

        summary_lines.append(f"{key}:")

        summary_lines.append(
            json.dumps(
                value,
                indent=2,
                ensure_ascii=False
            )
        )

        summary_lines.append("")

    summary_path = REPORTS / "analytics_summary.txt"

    summary_path.write_text(
        "\n".join(summary_lines),
        encoding="utf-8"
    )

    print("[8/8] Analytics completed.")

    print(f"Report saved: {report_path}")
    print(f"Summary saved: {summary_path}")

    print("\nQuick results:")

    print(f"Q1 delivered orders: {q1:,}")
    print(f"Q3 night share: {q3}%")
    print(f"Q8 night repeat rate: {q8}%")
    print(f"Q12 experiment lift: {lift}%")
    print(f"Q7 lowest night CM/order city: {most_negative_city}")

    print("\nM2 unit economics:")
    print(f"Hourly bands generated: {len(hourly_unit_economics)}")
    print(f"Cities generated: {len(city_unit_economics)}")

    print("\nQ12 experiment window:")
    print(f"Assignment date: {assignment_date.date()}")
    print(f"Analysis start: {experiment_start_date.date()}")
    print(f"Assignment-date orders excluded: {len(assignment_day_orders):,}")
    print(f"Post-assignment night orders: {len(experiment_night_orders):,}")


if __name__ == "__main__":
    main()
