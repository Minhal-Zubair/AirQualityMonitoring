# AirPulse Pakistan — UI Redesign Merge Guide

## What changed
This package keeps the existing FastAPI backend, Kafka/Spark pipeline, database contracts, API client and page-level data logic. The redesign is focused on the React frontend:

- Refreshed dashboard visual system: cleaner spacing, stronger visual hierarchy, softer surfaces, improved typography and responsive layouts.
- Sidebar navigation has clearer labels and active states.
- Mobile users get a horizontally scrollable icon navigation bar instead of losing access to the page tabs.
- Metric cards now use consistent Lucide icons instead of mixed text glyphs.
- Tables, filters, notices, panels and buttons have clearer hover/focus states and improved readability.
- Existing maps, analytics bars, history filters/export, alerts, data-source pages, PDC views and system-health views remain connected to their existing API-backed logic.

## Merge into the existing project
1. Stop the running frontend (Ctrl+C in its terminal).
2. Make a backup of your current project folder.
3. Extract this ZIP into the existing `airpulse-pakistan` project root.
4. When prompted, choose **Replace files in destination**. The ZIP contains the full source tree, not just a UI patch.
5. Do not delete your existing local `data/`, `logs/`, `run/`, `.venv/`, `frontend/node_modules/`, or `.git/` folders. They are intentionally excluded from this source ZIP so your local database, runtime state, installed dependencies and Git history are preserved.

### Windows Explorer method
Right-click the ZIP → Extract All → choose the existing `airpulse-pakistan` folder as the destination → allow files to be replaced.

### WSL command method
If the ZIP is in Windows Downloads:
```bash
cd /mnt/c/Users/minha/Downloads/airpulse-pakistan-M5/airpulse-pakistan
python3 - <<'PY'
import zipfile
archive = "/mnt/c/Users/minha/Downloads/AirPulse-Redesigned-Complete.zip"
with zipfile.ZipFile(archive) as z:
    z.extractall(".")
print("Merge extraction complete")
PY
```

## Frontend verification after merge
From the project root:
```bash
cd frontend
npm ci
npm run typecheck
npm run build
```

Then start the application using your existing project startup script from the project root:
```bash
cd ..
./scripts/start_airpulse.sh
```

The source ZIP does not contain local observations or the SQLite database. Your existing `data/` directory remains untouched when you merge it as described above.
