# Setup guide — Phase 1

This phase does not install software. It verifies the already-configured WSL environment and prepares data-source checks.

```bash
cd ~/airpulse-pakistan
python3 scripts/verify_module0.py
python3 scripts/verify_environment.py | tee reports/environment-verification.txt
```

If Python 3.11 and Java 17 are missing, stop and inspect the exact output before installing anything. Do not upgrade PySpark/Java randomly.

For the source probe:
```bash
python3 scripts/validate_sources.py --provider open-meteo --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar
```

OpenAQ requires a key. Export it in the current WSL shell, not in a tracked file:
```bash
export OPENAQ_API_KEY='your-key-in-your-local-shell-only'
python3 scripts/validate_sources.py --provider openaq --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar
```
Never paste the key into ChatGPT or commit it. Remove it from the shell when finished with `unset OPENAQ_API_KEY`.
