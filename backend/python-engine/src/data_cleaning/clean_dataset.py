"""
NightPulse AI - conservative dataset cleaning pipeline.

Rules:
- Never modifies files in datasets/raw.
- Removes exact duplicate rows only.
- Excludes test orders.
- Normalizes known city aliases.
- Treats timezone-stamped timestamps as explicit instants and converts them to IST.
- Treats timestamps without timezone information as already being IST.
- Preserves REFUNDED rows separately; does not drop them as duplicate order IDs.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = PROJECT_ROOT / "datasets" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "datasets" / "processed"
REPORT_DIR = PROJECT_ROOT / "backend" / "python-engine" / "reports"
IST = "Asia/Kolkata"

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

TIMEZONE_SUFFIX = re.compile(r"(?:Z|[+-]\d{2}:?\d{2})$", re.IGNORECASE)


def parse_created_at_to_ist(series: pd.Series) -> pd.Series:
    """Parse mixed timestamp strings without misreading naive values as UTC."""
    values = series.astype("string").str.strip()
    has_timezone = values.str.contains(TIMEZONE_SUFFIX, na=False)

    result = pd.Series(pd.NaT, index=series.index, dtype=f"datetime64[ns, {IST}]")

    aware_values = values[has_timezone]
    if not aware_values.empty:
        aware_parsed = pd.to_datetime(aware_values, errors="coerce", utc=True)
        result.loc[aware_values.index] = aware_parsed.dt.tz_convert(IST)

    naive_values = values[~has_timezone]
    if not naive_values.empty:
        naive_parsed = pd.to_datetime(naive_values, errors="coerce", format="mixed")
        result.loc[naive_values.index] = naive_parsed.dt.tz_localize(
            IST, ambiguous="NaT", nonexistent="NaT"
        )

    return result


def main() -> None:
    input_path = RAW_DIR / "orders.csv"
    if not input_path.exists():
        raise FileNotFoundError(
            f"Could not find {input_path}. Copy orders.csv into datasets/raw first."
        )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/6] Reading raw orders...")
    raw = pd.read_csv(input_path, low_memory=False)
    raw_rows = len(raw)

    required = {
        "order_id", "city", "created_at", "status", "gmv",
        "discount", "delivery_fee", "is_test"
    }
    missing_columns = required - set(raw.columns)
    if missing_columns:
        raise ValueError(f"orders.csv is missing required columns: {sorted(missing_columns)}")

    print("[2/6] Removing exact duplicate rows only...")
    exact_duplicates = int(raw.duplicated(keep="first").sum())
    data = raw.drop_duplicates(keep="first").copy()

    print("[3/6] Excluding test orders...")
    # pandas normally reads this column as bool for the supplied dataset.
    test_flags = data["is_test"].astype("string").str.strip().str.lower().isin(
        ["true", "1", "yes", "y"]
    )
    test_rows_removed = int(test_flags.sum())
    data = data.loc[~test_flags].copy()

    print("[4/6] Standardizing cities and timestamps...")
    data["city"] = (
        data["city"].astype("string").str.strip().str.lower().map(CITY_MAP)
        .fillna(data["city"].astype("string").str.strip())
    )
    data["status"] = data["status"].astype("string").str.strip().str.upper()

    raw_timestamp_values = data["created_at"].astype("string").str.strip()
    utc_stamped_rows = int(raw_timestamp_values.str.contains(TIMEZONE_SUFFIX, na=False).sum())
    data["created_at"] = parse_created_at_to_ist(data["created_at"])

    invalid_timestamps = int(data["created_at"].isna().sum())
    if invalid_timestamps:
        print(
            f"[WARNING] {invalid_timestamps:,} timestamps could not be parsed. "
            "They are retained with NaT; inspect before analysis."
        )

    # Keep all non-test transaction rows in one cleaned file. Refund rows are
    # legitimate financial records and may share an order_id with an order.
    cleaned_all = data.copy()
    delivered = cleaned_all.loc[cleaned_all["status"].eq("DELIVERED")].copy()
    refunds = cleaned_all.loc[cleaned_all["status"].eq("REFUNDED")].copy()

    print("[5/6] Writing processed datasets...")
    cleaned_all.to_csv(PROCESSED_DIR / "cleaned_orders_all.csv", index=False)
    delivered.to_csv(PROCESSED_DIR / "delivered_orders.csv", index=False)
    refunds.to_csv(PROCESSED_DIR / "refund_records.csv", index=False)

    # Repeated order IDs are reported, not automatically deleted: the source
    # specification says refunds can be separate negative rows linked to order_id.
    duplicate_order_id_rows = int(cleaned_all.duplicated("order_id", keep="first").sum())

    report = {
        "project": "NightPulse AI",
        "cleaning_policy": {
            "exact_duplicate_rows_removed": exact_duplicates,
            "test_rows_removed_after_exact_deduplication": test_rows_removed,
            "repeated_order_id_rows_retained_for_review": duplicate_order_id_rows,
            "timezone_stamped_rows_converted_to_ist": utc_stamped_rows,
            "naive_timestamps_assumed_ist": True,
            "refund_rows_preserved": True,
            "raw_files_modified": False,
        },
        "row_counts": {
            "raw_orders": raw_rows,
            "after_exact_deduplication": raw_rows - exact_duplicates,
            "after_test_exclusion": len(cleaned_all),
            "cleaned_all_transaction_rows": len(cleaned_all),
            "delivered_order_rows": len(delivered),
            "refund_rows": len(refunds),
        },
        "quality_checks": {
            "invalid_timestamps_after_parsing": invalid_timestamps,
            "missing_values_in_cleaned_all": {
                str(k): int(v)
                for k, v in cleaned_all.isna().sum().items()
                if int(v) > 0
            },
            "cities_after_standardization": sorted(
                cleaned_all["city"].dropna().astype(str).unique().tolist()
            ),
            "statuses_after_cleaning": sorted(
                cleaned_all["status"].dropna().astype(str).unique().tolist()
            ),
        },
        "cost_sheet_json_present": (RAW_DIR / "cost_sheet.json").exists(),
    }

    report_path = REPORT_DIR / "cleaning_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print("[6/6] Cleaning complete.")
    print(f"Raw rows: {raw_rows:,}")
    print(f"Exact duplicate rows removed: {exact_duplicates:,}")
    print(f"Test rows removed: {test_rows_removed:,}")
    print(f"Cleaned transaction rows retained: {len(cleaned_all):,}")
    print(f"Delivered rows: {len(delivered):,}")
    print(f"Refund rows preserved: {len(refunds):,}")
    print(f"Repeated order IDs retained for review: {duplicate_order_id_rows:,}")
    print(f"UTC-stamped timestamps converted to IST: {utc_stamped_rows:,}")
    print(f"Cleaning report: {report_path}")
    print(f"Processed files: {PROCESSED_DIR}")


if __name__ == "__main__":
    main()
