# AirPulse Pakistan — M15 ZIP

This is a **project overlay ZIP** for M15. Extract its contents into the existing `airpulse-pakistan` repository root and allow files to merge/replace when prompted. It is not a standalone repository.

## Included
- React API client for the existing M12 REST contract
- Interactive Leaflet map using stored `/map` coordinates
- API-backed overview metrics and latest-observation table
- City/pollutant filters
- Loading, error and empty states
- M15 documentation and `.env.example`

## Install and verify (WSL Ubuntu)
From the repository root:
```bash
cd frontend
npm install
npm run typecheck
npm run build
```

If `npm install` reports dependency issues, send the complete output before trying random version changes.

## Run
Terminal 1 — backend, from repository root (use the project's existing virtual environment and M12 run instructions):
```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Terminal 2 — frontend:
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173`.

If your backend uses a different URL, copy `frontend/.env.example` to `frontend/.env` and change `VITE_API_BASE_URL`.

## Notes
- The default API URL is `http://localhost:8000/api/v1`.
- FastAPI must allow `http://localhost:5173` in `AIRPULSE_CORS_ORIGINS`.
- Map tiles are served by OpenStreetMap and require internet access.
- The map shows only coordinates returned by the backend. No synthetic readings or AQI values are created.
- WebSocket connection is intentionally not claimed or tested by this module.

## Git
After tests pass, inspect `git status --short`, then stage/commit/push according to the project's normal module workflow. Do not commit `node_modules/`, `dist/`, or local `.env`.
