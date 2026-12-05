# AirPulse Pakistan — M17 ZIP

M17 adds Historical Trends and CSV Export to the existing M16 React + TypeScript + Vite dashboard. This is an overlay ZIP, not a standalone project.

## Included
- Historical Trends page using the existing `GET /api/v1/history` endpoint.
- Start/end date, city and pollutant filters.
- API-backed pagination (25 records per page).
- CSV export of the currently loaded page only.
- Loading, request-error and empty-result states.
- Explicit data-integrity note; no synthetic history, AQI or inferred values.
- Sidebar navigation entry for Historical Trends.

## Apply
Extract this ZIP into the existing repository root and merge/replace the included files. Do not extract into a nested project folder.

## Verify (WSL Ubuntu)
From repository root:

```bash
cd frontend
npm run typecheck
npm run build
```

No new npm dependency is required.

## Run
Keep the backend running from repository root:

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

In another terminal:

```bash
cd frontend
npm run dev -- --host 0.0.0.0
```

Open `http://localhost:5173`, then choose **Historical Trends**.

## API contract
The page calls `GET /api/v1/history` with `start`, `end`, `city`, `pollutant`, `limit` and `offset`. The existing API supports date-range validation and bounded pagination. CSV export downloads only the rows currently loaded in the browser (up to 25); it does not claim to export every matching record.

Date filters are sent as start-of-day and end-of-day timestamps. The API is the source of truth for returned rows and total count. An empty database remains an empty state.

## Git
After verification, from Windows PowerShell at repository root:

```powershell
git status --short
git add README_M17.md docs/m17-history-export.md frontend/src/App.tsx frontend/src/api/client.ts frontend/src/layouts/DashboardLayout.tsx frontend/src/main.tsx frontend/src/pages/HistoryPage.tsx frontend/src/styles/m17.css
git diff --cached --check
git commit -m "feat(m17): add historical trends and csv export"
git push origin main
```

Do not commit `node_modules/`, `dist/`, or local `.env` files.
