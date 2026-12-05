# AirPulse Pakistan — M16 ZIP

M16 is an additive frontend overlay for the existing `AirQualityMonitoring` repository. It builds on the M14/M15 React + TypeScript + Vite dashboard and the existing M12 read-only REST API.

## Included

- City Monitoring page backed by `GET /api/v1/cities` and city-filtered `GET /api/v1/latest`.
- City cards showing record totals returned by the API and the latest available record timestamp.
- Selected-city table showing the latest stored pollutant observations.
- Air Quality Analytics page backed by `GET /api/v1/analytics`.
- Pollutant record-count chart, with explicit sample-size and data-integrity notes.
- Sidebar navigation between Overview & Map (M15), City Monitoring, and Air Quality Analytics.
- Loading, empty, and API error states; no fabricated readings or calculated AQI.

## Apply the ZIP

Extract this ZIP into the root of your existing `airpulse-pakistan` repository and merge folders when prompted. Allow the included frontend files to replace their matching files. Do not extract into a new nested project folder.

## Install and verify (WSL Ubuntu)

From repository root:

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

No new npm dependency is required by M16.

## Run

Terminal 1 — backend, from repository root (activate your existing virtual environment first):

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Terminal 2 — frontend:

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Data and limitations

- City list and totals reflect persisted records returned by the existing M12 API.
- Analytics visualizes counts grouped by pollutant from the API's bounded sample (up to 500 records); counts are not concentrations.
- This module does not calculate AQI, pollution severity, forecasts, or historical trends.
- Empty database/API responses remain empty states. Missing values are not replaced with zero.
- City-level data-type labels are displayed only when present in returned records.

## Git workflow

After verification, from Windows PowerShell at repository root:

```powershell
git status --short
git add frontend README_M16.md docs/m16-city-analytics.md
git diff --cached --check
git commit -m "feat(m16): add city monitoring and analytics"
git push origin main
```

Do not commit `node_modules/`, `dist/`, or local `.env` files.
