"""Read-only first-pass profiler for the supplied Zippto dataset.

This script intentionally does not clean or modify data. We first inspect
actual values and data-quality patterns, then implement cleaning rules.
"""
from __future__ import annotations

from pathlib import Path
import json
import sys
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = PROJECT_ROOT / "datasets" / "raw"
REPORT_DIR = PROJECT_ROOT / "backend" / "python-engine" / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_FILES = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv",
]


def main() -> int:
    report: dict[str, object] = {"project": "NightPulse AI", "mode": "read-only initial profiling", "files": {}}
    missing = []

    for filename in EXPECTED_FILES:
        path = RAW_DIR / filename
        if not path.exists():
            missing.append(filename)
            continue

        # Read IDs as strings to preserve identifiers exactly.
        df = pd.read_csv(path, low_memory=False)
        file_info: dict[str, object] = {
            "rows": int(len(df)),
            "columns": list(df.columns),
            "dtypes": {str(k): str(v) for k, v in df.dtypes.items()},
            "missing_values": {str(k): int(v) for k, v in df.isna().sum().items()},
            "exact_duplicate_rows": int(df.duplicated().sum()),
        }

        if "order_id" in df.columns:
            file_info["duplicate_order_id_rows_after_first"] = int(df.duplicated(subset=["order_id"], keep="first").sum())
            file_info["unique_order_ids"] = int(df["order_id"].nunique(dropna=True))
        for col in ["city", "status", "source_system", "is_test", "experiment_group", "hour"]:
            if col in df.columns:
                counts = df[col].astype("string").fillna("<NULL>").value_counts(dropna=False).head(100)
                file_info[f"value_counts_{col}"] = {str(k): int(v) for k, v in counts.items()}

        if "created_at" in df.columns:
            sample = df["created_at"].dropna().astype(str).head(20).tolist()
            file_info["created_at_sample_first_20"] = sample

        report["files"][filename] = file_info
        print(f"[OK] {filename}: {len(df):,} rows, {len(df.columns)} columns")

    report["missing_expected_files"] = missing
    cost_sheet = RAW_DIR / "cost_sheet.json"
    report["cost_sheet_json_present"] = cost_sheet.exists()
    if cost_sheet.exists():
        try:
            with cost_sheet.open("r", encoding="utf-8") as f:
                report["cost_sheet_json_preview"] = json.load(f)
        except Exception as exc:  # report parse error without stopping other profiling
            report["cost_sheet_json_error"] = str(exc)

    out = REPORT_DIR / "initial_dataset_profile.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nReport saved: {out}")
    if missing:
        print("Missing files:", ", ".join(missing))
    if not cost_sheet.exists():
        print("NOTE: cost_sheet.json is missing. Full contribution-margin calculations remain blocked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
