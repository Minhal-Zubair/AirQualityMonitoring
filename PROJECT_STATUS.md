# Project Status

Last updated: 2026-12-04 (M7 batch verified; M6 live producer verified)

| Module | Status | Evidence / note |
|---|---|---|
| M0 — Repository initialization | COMPLETE (Phase 1 package) | Structure, control files, ignore rules and verification script included; run `python3 scripts/verify_module0.py` after extraction. |
| M1 — Environment compatibility | COMPLETE — USER ENVIRONMENT VERIFIED | User previously verified WSL2 Ubuntu, Python 3.11.18, Java 17, Docker, Compose and Node. Re-run `scripts/verify_environment.py` only if environment changes. |
| M2 — Data-source research and validation | PARTIAL | Official documentation reviewed. Open-Meteo is a modelled CAMS source; OpenAQ requires API key; Punjab EPA public dashboard exists but public API access is unverified; Hawanama reports a mix of monitoring-station and satellite-estimate data; Saans documents modelled CAMS data. Actual city responses and access/terms evidence still need local probe and review. |
| M3 — Canonical schema & validation | COMPLETE (tests pass) | Schema v1 in `backend/app/schemas/`; 48 unit tests incl. invalid cases (Ghana, negative, bad units/timestamps, tampering). Fixtures are SYNTHETIC; see D-009. |
| M4 — Provider collectors | IMPLEMENTED — MOCK-TESTED ONLY | Open-Meteo + OpenAQ v3 adapters in `collectors/`; 60 tests with mocked HTTP (19 HTTP layer, 17 Open-Meteo, 24 OpenAQ). **Never run against the live APIs**; OpenAQ query parameters unverified (D-010). |
| M5 — Kafka infrastructure | COMPLETE — CORE RUNTIME VERIFIED | User verified broker `healthy`, all four required topics, and successful produce/consume via both direct CLI and PowerShell smoke test (2026-12-04). Persistence across container stop/start was not separately tested. |
| M6 — Kafka producer | COMPLETE — LOCAL TESTS AND LIVE PRODUCER VERIFIED | Producer tests passed; user successfully published six canonical Open-Meteo MODELLED records to `air-quality-raw` (2026-12-04). |
| M7 — Spark batch foundation | COMPLETE — USER ENVIRONMENT VERIFIED | PySpark 3.5.8, local[2], DataFrame, SQL, RDD, partitions and execution plan verified; 7 automated tests passed. See `reports/m7-verification.txt`. |
| M8 — Spark Structured Streaming with Kafka | COMPLETE — CORE INTEGRATION VERIFIED | 4 unit tests passed; six valid Kafka records processed; invalid JSON routed to DLQ. Shutdown/recovery follow-up remains. See reports/m8-verification.txt. |
| M9 — AQI analytics and cleaning | COMPLETE — UNIT TESTS AND RUNTIME VERIFIED | 26 tests passed; Spark cleaning processed 36 saved MODELLED records across six cities and six pollutants. Internal AQI unavailable because current-only samples lack required averaging periods. See `reports/m9-verification.txt`. |

## M0 verification
- Run: `python3 scripts/verify_module0.py`
- Expected: all required files/directories exist, required ignore rules exist, no `.env` or secret file is included in the release.

## M1 verification
- Run: `python3 scripts/verify_environment.py`
- Capture output in `reports/environment-verification.txt`.
- No automatic installations or system changes are performed by the script.

## M2 verification
- Run `python3 scripts/validate_sources.py --provider open-meteo --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar`.
- Save actual response fixtures under `data/samples/`.
- If OpenAQ access is available, set `OPENAQ_API_KEY` in the shell (never commit it) and run its provider probe.
- Ground-sensor source coverage remains unverified until actual station-level records, timestamps, units, source classification and access terms are evidenced.

## M3/M4 verification
- Run from repo root: `python3 -m unittest discover -s backend/tests -v`
- Latest package test result (Python runtime in packaging environment): **114 tests, OK**. Includes real captured Open-Meteo/OpenAQ fixture checks and four M6 producer unit tests. The M6 producer tests use a fake Kafka client; no live broker/API is contacted.
- M0 check (`python3 scripts/verify_module0.py`) still passes.
- Not yet verified: live Open-Meteo/OpenAQ calls, Python 3.11 (project target; tests were run on 3.12 only), OpenAQ city coverage.

## M5 verification (user-confirmed 2026-12-04)
- Validate: `docker compose -f infrastructure/kafka/docker-compose.yml config -q`
- Start: `./infrastructure/scripts/start_kafka.sh`
- Create/verify topics: `./infrastructure/scripts/create_topics.sh` and `./infrastructure/scripts/verify_topics.sh`
- Produce/consume: `./infrastructure/scripts/smoke_test_kafka.sh`
- Persistence: follow the restart procedure in `docs/kafka-design.md`.
- User-confirmed: broker healthy; four topics listed; direct CLI and PowerShell smoke tests both produced and consumed a message.
- Persistence across stop/start remains an optional follow-up and was not separately tested. Do not use `down -v` or `cleanup_kafka.ps1`.

## M6 verification
- Run `python -m pip install -r requirements-m6.txt` once in the project venv.
- Ensure Kafka is healthy, then run `python scripts/produce_air_quality.py --cities Lahore`.
- Verify JSON canonical messages in `air-quality-raw` using the consumer command in `docs/m6-producer.md`.
- Unit tests are offline: `python -m unittest backend.tests.test_m6_kafka_producer -v`.


## M7 verification (user-confirmed 2026-12-04)
- Environment: Python 3.11.18, Java 17, PySpark 3.5.8.
- Spark master: `local[2]`; default parallelism: 2.
- Job: `python spark/jobs/m7_batch.py`.
- Input: saved Open-Meteo provider response samples parsed through the existing M4 collector; no live API request during the batch job.
- Result: 36 validated canonical MODELLED records from six Pakistani candidate cities; six pollutant records per city in this captured sample set.
- Verified operations: DataFrame creation/filtering/aggregation, Spark SQL, RDD `map`/`reduceByKey`, two RDD partitions, DataFrame repartitioning and formatted physical execution plan.
- Tests: `python -m unittest discover -s spark/tests -p 'test_*.py' -v` — 7 tests, OK.
- These are saved sample observations, not live readings or a performance benchmark. Each city/pollutant has one observation in this sample set.
- Non-fatal Spark warnings about hostname loopback and native Hadoop library were observed.
