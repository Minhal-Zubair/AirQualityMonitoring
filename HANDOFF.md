# Handoff

**Current delivery:** M0–M9 implementation is present. M5 Kafka runtime, M6 producer, M7 Spark batch, M8 Kafka streaming core integration, and M9 AQI/cleaning tests and runtime have been user-verified. M2 remains PARTIAL; M4 has documented live-access limitations. M8 shutdown/recovery follow-up remains. M9 used 36 saved MODELLED sample records, not live ground-sensor readings.

## Verify on your machine
```bash
cd ~/airpulse-pakistan
python3 scripts/verify_module0.py
python3 -m unittest discover -s backend/tests -v     # latest recorded package verification: 114 tests, OK
```

## What was added
- `backend/app/schemas/` — `canonical.py` (record, `make_record`, ID, validation), `pollutants.py`, `geo.py`, `timeutil.py`. See `docs/canonical-schema.md`.
- `collectors/` — `http.py` (timeouts, retries, rate limiter, redaction), `config.py` (env), `open_meteo.py`, `openaq.py`, `errors.py`, `base.py`. See `docs/collectors.md`.
- `backend/tests/` — M3/M4 tests, `_fakehttp.py` (mocked HTTP), `fixtures/synthetic_*.json`.
- Edited existing files only for status/records: `PROJECT_STATUS.md`, `DECISIONS.md` (D-007–D-011), `HANDOFF.md`, `.env.example` (two optional timeout/retry lines), `MANIFEST.txt`. M0–M2 scripts and docs are untouched.

## Next actions (in order)
1. Run `python3 scripts/validate_sources.py --provider open-meteo --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar`, then rerun the tests: `test_real_samples.py` will push the real responses through the Open-Meteo adapter.
2. `export OPENAQ_API_KEY=...` in your shell (never in a file or chat) and run the OpenAQ probe. Check the real `/v3/locations` response against `collectors/openaq.py` (D-010); the tests will then also verify real locations are never accepted outside Pakistan.
3. Finish M2 acceptance (coverage, cadence, access terms) — still open.
4. Then M5 (Kafka KRaft single broker) and M6 (producer), which should consume `CanonicalRecord.to_dict()` / `.to_json()`.

## Known limitations
- Fixtures are synthetic; collectors have never talked to the live APIs.
- Only `current` Open-Meteo values (no hourly/historical); no commercial Open-Meteo endpoint.
- OpenAQ: no pagination, nearest 10 verified locations per city, `latest` endpoint only (no history), no freshness thresholds (need observed cadence first).
- No scheduler yet (roadmap lists one with M4; the M4 brief did not include it). Calls are on demand.
- Pakistan bounding box is coarse (contains slivers of neighbouring countries); ground records therefore also require a provider country code of PK.
- Tests ran on Python 3.12.3; project target is 3.11.
- Punjab EPA, Hawanama and Saans have no adapters (access route unverified; see `docs/data-sources.md`).


## M5 delivery (implementation added; runtime verification pending)
- Added `infrastructure/kafka/docker-compose.yml`: Apache Kafka 3.9.2, single-node KRaft, 1 GiB container limit, 512 MiB maximum JVM heap, persistent `kafka_data` volume.
- Listener addresses: WSL host `localhost:9092`; Compose-network clients `kafka:29092`; controller `kafka:9093`.
- Added scripts: `start_kafka.sh`, `stop_kafka.sh`, `restart_kafka.sh`, `cleanup_kafka.sh`, `create_topics.sh`, `verify_topics.sh`, `smoke_test_kafka.sh`.
- Added `docs/kafka-design.md` with client bootstrap settings, operations and persistence test.
- No M6 producer or Spark integration implemented.
- Runtime verification still required on user's Docker Desktop: Compose config, broker healthy, all four topics, produce/consume, persistence across stop/start.
- Resume commands from repo root: `docker compose -f infrastructure/kafka/docker-compose.yml config -q`; then `./infrastructure/scripts/start_kafka.sh`.


## M5 runtime verification (user-confirmed, 2026-12-04)
- Docker reports `airpulse-kafka` as `Up (healthy)` after fixing the health-check path to `/opt/kafka/bin/kafka-topics.sh`.
- All four required topics exist: `air-quality-raw`, `air-quality-processed`, `air-quality-alerts`, `air-quality-dead-letter`.
- User produced and consumed `AirPulse-M5-Smoke-Test` successfully.
- PowerShell `verify_topics.ps1` and `smoke_test_kafka.ps1` both passed.
- Kafka persistence across a stop/start cycle has not yet been explicitly checked. Do not run `cleanup_kafka.ps1` or `docker compose down -v`.

## M6 delivery — Kafka producer
- Added `infrastructure/kafka/producer.py`, a small synchronous producer for validated `CanonicalRecord` objects.
- Messages use `record_id` as Kafka key and canonical JSON as value; acknowledged with `acks=all`.
- Added `scripts/produce_air_quality.py` for current Open-Meteo city records -> `air-quality-raw`.
- Open-Meteo output remains explicitly MODELLED. No ground-sensor claim and no AQI formula introduced.
- Added `requirements-m6.txt`, four mocked producer tests, and `docs/m6-producer.md`.
- Local producer tests do not require a running Kafka broker. User also verified the live producer: six canonical Open-Meteo MODELLED records were published to `air-quality-raw`.

## M8 delivery — Spark Structured Streaming with Kafka (core integration verified 2026-12-04)

- Added `spark/jobs/m8_streaming.py` and `spark/tests/test_m8_streaming.py`.
- Uses PySpark 3.5.8 with connector `spark-sql-kafka-0-10_2.12:3.5.8`.
- Reads `air-quality-raw`, validates canonical JSON records, and routes valid records to `air-quality-processed`.
- Invalid JSON and invalid records are routed to `air-quality-dead-letter`, including source metadata.
- Checkpoint path: `data/checkpoints/m8_kafka_stream`.
- User verified connector resolution, Python compilation, and 4 unit tests.
- Live test: six Open-Meteo MODELLED records were published and verified in the processed topic. Invalid JSON was verified in the dead-letter topic.
- Spark micro-batches 0 and 1 completed. The configured 5-second trigger fell behind under local execution.
- Kafka sink delivery is at-least-once; duplicates are possible.
- Ctrl+C produced a Py4J exception during shutdown. Processing had already succeeded, but clean shutdown and checkpoint restart/recovery are not verified.
- Verification report: `reports/m8-verification.txt`.

## Next module
M10 — Spark windows, watermarks and analytical outputs. Preserve existing M7–M9 jobs. Check the roadmap and current schemas before implementation.


## M7 delivery — Spark batch foundation (verified 2026-12-04)
- Added `spark/jobs/m7_batch.py`. It loads saved Open-Meteo response wrappers from `data/samples/` and reuses `OpenMeteoCollector.parse_response()` to produce validated canonical records.
- The job creates a Spark DataFrame with an explicit analytical schema and runs filtering, city/pollutant aggregation, Spark SQL, RDD `map`/`reduceByKey`, partition inspection and physical-plan inspection.
- Environment: Python 3.11.18, Java 17, PySpark 3.5.8; Spark master `local[2]`.
- User run produced 36 canonical MODELLED records from six cities. These are saved sample captures, not live readings.
- Added `spark/tests/test_m7_batch.py`; user ran the suite: 7 tests, OK.
- Verification report: `reports/m7-verification.txt`.
- Next: M8 — Spark Structured Streaming with Kafka. Kafka integration was not part of M7.


## M8 verification summary
- Unit tests: 4 passed.
- Live Kafka processing: 6 valid MODELLED records verified.
- Invalid JSON: dead-letter routing verified.
- Clean shutdown and checkpoint recovery: pending.


## M9 delivery — AQI analytics and cleaning (verified 2026-12-04)

- Added `spark/jobs/m9_aqi.py` and `spark/jobs/m9_cleaning.py`.
- Added `spark/tests/test_m9_aqi.py` and `spark/tests/test_m9_cleaning.py`.
- User verified 26 unit tests passed.
- Spark cleaning runtime completed successfully with 36 saved MODELLED records: six cities and six pollutants.
- All 36 concentrations were valid; no missing/invalid concentrations in this sample.
- Provider-reported US AQI remains separate from internally calculated AQI.
- Internal AQI is UNAVAILABLE for current-only sample records because required averaging periods are not present.
- This is a limited US EPA-based AQI implementation, not Pakistan AQI. Ozone 1-hour and SO2 24-hour special pathways are not implemented.
- Verification report: `reports/m9-verification.txt`.
