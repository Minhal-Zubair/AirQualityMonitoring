# AirPulse Pakistan — Module 12 package

This is an additive M12 package. It adds a read-only FastAPI REST layer over the M11 SQLite `records` table. It does not replace M3 canonical schemas or modify M10/M11 files.

## Included
- `backend/app/main.py`: FastAPI app factory and OpenAPI docs
- `backend/app/api/routes.py`: health, overview, cities, latest, history, map, analytics, alerts, sources, PDC and system endpoints
- `backend/app/core/config.py`: environment configuration
- `backend/app/repositories/sqlite.py`: read-only SQLite repository compatible with the M11 `records` table
- `backend/app/services/dashboard.py`: response/service logic outside route handlers
- `backend/app/schemas/api.py`: versioned response contract models
- `backend/tests/test_m12_api.py`: temporary SQLite API tests
- `docs/m12-api.md`: API contract and run instructions

## Install and run (from repository root)
```bash
source .venv/bin/activate
python -m pip install -r requirements-m12.txt
export AIRPULSE_DB_PATH=data/airpulse.db
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
OpenAPI UI: `http://127.0.0.1:8000/docs`

## Test
```bash
python -m pytest backend/tests/test_m12_api.py -v
```

The API is read-only. It never creates a database or invents observations. If the M11 database/table is absent, list endpoints return empty results and health reports a degraded database state. Kafka/Spark/source health remains `unknown` until real health integrations are implemented. PDC metrics remain unavailable until M19 measured artifacts exist.
