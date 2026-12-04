# AirPulse Pakistan — Module 13

M13 adds a WebSocket endpoint that streams newly persisted M11 SQLite records to dashboard clients.

## Files

- `backend/app/api/websocket.py` — WebSocket endpoint `/ws/v1/stream`
- `backend/app/services/websocket_stream.py` — read-only SQLite polling helpers
- `backend/tests/test_m13_websocket.py` — M13 tests
- `docs/m13-websockets.md` — integration and protocol notes

## Merge into the existing repository

Extract this ZIP into a temporary folder, then copy the `backend` and `docs` folders into the existing project root. The package only adds new M13 files; it does not replace M12 files.

Add the router to the existing `backend/app/main.py` without removing existing code:

```python
from backend.app.api.websocket import router as websocket_router
app.include_router(websocket_router)
```

Place the import with the other imports and `app.include_router(websocket_router)` after the existing FastAPI app object is created.

## Install / test

M13 uses the FastAPI and pytest dependencies already installed for M12.

```bash
python -m pytest backend/tests/test_m13_websocket.py -v
```

## Run

```bash
uvicorn backend.app.main:app --reload
```

Connect a WebSocket client to `ws://127.0.0.1:8000/ws/v1/stream`. For a city-filtered stream use `ws://127.0.0.1:8000/ws/v1/stream?city=Lahore`.

The database defaults to `data/airpulse.db`. Override it with `AIRPULSE_DB_PATH` if your M11 SQLite file is stored elsewhere.
