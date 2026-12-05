AirPulse Pakistan — M20 Live System Health patch

Target commit: 1dcaaba (main)

Apply:
1. Extract this ZIP into the AirPulse project root (the folder containing backend/, frontend/, scripts/).
2. Open WSL in that project root.
3. Run: .venv/bin/python m20-live-health-patch/apply_m20_live_health_patch.py

The script backs up every overwritten project file under run/backups/m20-live-health-TIMESTAMP/ (already ignored by Git)..
It updates backend health probes, WebSocket connection tracking, frontend evidence display,
and the observability/API test contract.

After applying, run:
  .venv/bin/python -m pytest backend/tests/test_observability.py backend/tests/test_m12_api.py -q
  cd frontend && npm run build

Do not commit until both commands pass. Kafka probe requires kafka-python in the API venv;
if missing, Kafka is shown as Unknown rather than incorrectly marked unavailable.
