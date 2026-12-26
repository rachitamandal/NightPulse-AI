import io
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "datasets" / "raw"

DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"

def main():
    RAW.mkdir(parents=True, exist_ok=True)

    print("Downloading official Zippto dataset...")
    request = urllib.request.Request(
        DATASET_URL,
        headers={"User-Agent": "NightPulse-AI/1.0"}
    )

    with urllib.request.urlopen(request, timeout=120) as response:
        dataset_bytes = response.read()

    print(f"Downloaded: {len(dataset_bytes):,} bytes")

    allowed_files = {
        "orders.csv",
        "customers.csv",
        "stores.csv",
        "riders.csv",
        "experiment_assignment.csv",
        "cost_rider_by_hour.csv",
        "cost_sheet.json",
        "questions.md",
        "README.md",
    }

    with zipfile.ZipFile(io.BytesIO(dataset_bytes)) as archive:
        for name in archive.namelist():
            if Path(name).name in allowed_files:
                target = RAW / Path(name).name
                target.write_bytes(archive.read(name))
                print(f"Extracted: {target.name}")

    python_engine = ROOT / "backend" / "python-engine" / "src"

    scripts = [
        python_engine / "data_cleaning" / "clean_dataset.py",
        python_engine / "analytics" / "analytics_engine.py",
    ]

    for script in scripts:
        print(f"\nRunning: {script.name}")
        subprocess.run(
            [sys.executable, str(script)],
            cwd=ROOT,
            check=True,
        )

    print("\nNightPulse AI deployment data preparation complete.")

if __name__ == "__main__":
    main()
