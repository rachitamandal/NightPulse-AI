# NightPulse AI
Premium SaaS decision-intelligence platform for quick-commerce experimentation and profitability.

## Phase 1: Local data foundation

### Requirements
- Windows 10/11
- Python 3.11.9
- VS Code (recommended)

### Put the dataset files here
Copy the supplied files into `datasets/raw/`:
- orders.csv
- customers.csv
- stores.csv
- riders.csv
- experiment_assignment.csv
- cost_rider_by_hour.csv
- cost_sheet.json (not present in the uploads inspected so far; add when available)

Keep the raw files unchanged. All cleaned outputs and reports will be written separately.

### Create the Python environment (PowerShell)
From the `NightPulse-AI` project folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\python-engine\requirements.txt
```

If PowerShell blocks activation, run this once in the current terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### Run the initial dataset inspection

```powershell
python backend\python-engine\src\data_quality\inspect_dataset.py
```

The script creates a profiling report under `backend/python-engine/reports/`. It does not modify the source CSV files and does not perform final cleaning yet.

## Development principles
1. Never overwrite raw data.
2. Every metric must be reproducible from documented SQL/Python logic.
3. Keep simulated results clearly labelled as simulated.
4. Do not claim profitability until the full cost inputs are available.
5. Enforce organization-level data isolation when SaaS authentication is added.
