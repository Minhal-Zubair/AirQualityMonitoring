# M20 handoff

## Scope
PDC Performance and System Health dashboard pages backed by actual M19 artifacts and conservative live health checks.

## Files
- `backend/app/services/observability.py` — M19 summary discovery and system snapshot.
- `backend/app/api/routes.py` — wires `/pdc` and `/system` to the observability service; existing M12/M18 endpoints retained.
- `backend/tests/test_observability.py` — focused backend tests.
- `frontend/src/api/observability.ts` — typed PDC/system API client.
- `frontend/src/pages/PdcPerformancePage.tsx` — artifact-driven benchmark view.
- `frontend/src/pages/SystemHealthPage.tsx` — health status and evidence view.
- `frontend/src/App.tsx`, `frontend/src/layouts/DashboardLayout.tsx` — page navigation integration while preserving M18 pages.
- `frontend/src/styles/m20.css` — responsive M20 styling.

## Verification required after merge
Run backend tests, frontend typecheck and frontend production build. Then manually inspect both pages with the backend running.

## Known limitations
- Kafka, active Spark, collector heartbeat and active WebSocket health are unknown until genuine probes/heartbeats are implemented.
- Live Spark jobs/stages/tasks and streaming batch metrics are not available in the saved M19 summary and are labelled unavailable.
- Benchmark fixture records are not real air-quality observations.
- Do not mark M20 complete until tests and the manual UI checks pass in the user's merged working tree.
