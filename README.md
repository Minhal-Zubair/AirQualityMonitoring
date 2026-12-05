# AirPulse Pakistan

**Real-Time Air Quality Monitoring and Parallel Analytics System Using Apache Spark**

AirPulse Pakistan is a resource-conscious, real-time air-quality monitoring and analytics project for Pakistani cities. It combines data collection, Kafka messaging, Apache Spark processing, persistent storage, a read-only REST API, WebSockets and a React dashboard.

The project is designed for local multi-core Spark execution on a student laptop. It is not presented as a multi-machine Spark cluster.

## Table of Contents

1. [Project Goals and Data Integrity](#project-goals-and-data-integrity)
2. [Technology Stack](#technology-stack)
3. [Hardware and Runtime Profile](#hardware-and-runtime-profile)
4. [Architecture and Data Flow](#architecture-and-data-flow)
5. [Module Implementation Guide](#module-implementation-guide)
6. [Requirements and Setup](#requirements-and-setup)
7. [Running the Application](#running-the-application)
8. [Testing and Verification](#testing-and-verification)
9. [PDC Benchmarks and Experiments](#pdc-benchmarks-and-experiments)
10. [API and WebSocket Reference](#api-and-websocket-reference)
11. [Data Storage](#data-storage)
12. [Known Limitations](#known-limitations)
13. [Repository Structure](#repository-structure)

---

## Project Goals and Data Integrity

The system aims to:

- Collect available air-quality observations from configured providers.
- Validate and normalize records into a canonical schema.
- Process streaming records using Apache Kafka and PySpark.
- Generate configurable event-time window aggregates and threshold alerts.
- Persist queryable records in SQLite and analytical history in Parquet.
- Expose stored data through a FastAPI REST API and WebSocket endpoint.
- Display live availability, observations, history, alerts, sources, benchmark evidence and system health in a web dashboard.
- Demonstrate Apache Spark concepts through reproducible experiments and measured benchmarks.

### Data integrity rules

- Ground observations, modelled estimates, forecasts and unknown values must remain distinguishable.
- Missing measurements remain null; they are never silently replaced with zero.
- No fabricated stations, observations, historical values, alerts or benchmark results.
- Benchmark fixture data is explicitly labelled `TEST_FIXTURE` and is not real air-quality data.
- Unknown service status must remain `Unknown`; it must not be inferred from an unrelated successful health check.
- AQI, health severity and regulatory thresholds must not be invented or assumed.

## Technology Stack

| Layer | Technologies |
|---|---|
| Data collection | Python, Open-Meteo, OpenAQ integrations |
| Messaging | Apache Kafka, KRaft |
| Stream processing | Apache Spark, PySpark Structured Streaming |
| Storage | SQLite, Parquet |
| Backend | Python, FastAPI, Pydantic |
| Live updates | WebSockets |
| Frontend | React 18, TypeScript, Vite |
| Visualization | Dashboard charts and Leaflet map |
| Testing | pytest, unittest, TypeScript checks |
| Runtime | Windows 11, WSL2 Ubuntu, Java 17 |

## Hardware and Runtime Profile

Target development environment:

- Windows 11 with WSL2 Ubuntu.
- AMD Ryzen 5 7430U, 6 cores / 12 threads.
- 8 GB RAM and SSD.
- Java 17.
- Python 3.11.
- Node.js and npm.
- Docker Desktop for Kafka infrastructure.

### Conservative Spark settings

- Master: `local[2]`
- Driver memory: 1 GiB
- Default SQL shuffle partitions: 2
- Kafka: one KRaft broker, without Zookeeper.
- Backend and frontend run directly in WSL during development.

Avoid running all heavy services simultaneously on the 8 GB laptop. Stop unused services and keep benchmark datasets bounded.

## Architecture and Data Flow

```text
External Data Providers
        |
        v
Python Collectors
        |
        v
Canonical Record Schema
        |
        v
Kafka: air-quality-raw
        |
        v
Spark Validation (M8)
        |
        +------ Invalid records ------> air-quality-dead-letter
        |
        v
Kafka: air-quality-processed
        |
        +------> M10 Window Aggregation and Alerts
        |                    |
        |                    v
        |             air-quality-alerts
        |
        v
M11 Persistence
        |
        +------> SQLite
        |
        +------> Parquet
                    |
                    v
             FastAPI REST API
                    |
          +---------+---------+
          |                   |
          v                   v
       React UI          WebSocket Stream
          |
          +-- Overview and Map
          +-- City Monitoring
          +-- Air Quality Analytics
          +-- Historical Trends
          +-- Alerts
          +-- Data Sources
          +-- PDC Performance
          +-- System Health
```

## Module Implementation Guide

This section consolidates the module documentation. Detailed module-specific design notes remain available in the individual README and `docs/` files.

### Foundation: M0–M6

**M0–M2: Repository, environment and data-source groundwork**
- Repository and project control files.
- Environment verification scripts.
- Data-source validation and sample fixture groundwork.
- Open-Meteo and OpenAQ provider integration groundwork.

**M3: Canonical record schema**
- Defines the normalized air-quality record structure.
- Provides validation for incoming records.

**M4: Data collectors**
- Open-Meteo and OpenAQ collector implementations.
- Provider records are mapped towards the canonical schema.

**M5: Kafka infrastructure**
- Single-broker Kafka KRaft configuration.
- Topic creation and lifecycle scripts.
- No Zookeeper or Kafka UI required.

**M6: Canonical Kafka producer**
- Publishes canonical records to Kafka.
- Local tests pass; a complete live collector-to-Kafka run must be verified separately.

Useful documentation:
- `docs/kafka-design.md`
- `docs/m6-producer.md`

### M7–M9: Processing Pipeline

These modules form the processing stages preceding M10.

- M8 is the validation boundary described by M10: it consumes `air-quality-raw`, publishes valid canonical records to `air-quality-processed`, and routes invalid records to `air-quality-dead-letter`.
- M10 consumes the validated processed topic.
- Consult the corresponding source files and project handoff documentation for the detailed implementation of M7–M9.

### M10: Event-Time Windows and Alerts

**Implementation**
- Spark Structured Streaming event-time windows.
- Watermarking and late-data handling.
- Kafka input from `air-quality-processed`.
- Configurable alert publishing to `air-quality-alerts`.
- Window durations such as one, five or fifteen minutes.

**Run tests**
```bash
python -m py_compile spark/jobs/m10_windows.py
python -m unittest spark.tests.test_m10_windows -v
```

**Run the streaming job**
```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m10_windows.py \
  --window-duration "1 minute" \
  --watermark-delay "10 minutes"
```

**Optional operator-configured threshold**
```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m10_windows.py \
  --window-duration "5 minutes" \
  --watermark-delay "10 minutes" \
  --thresholds-json '{"pm25":{"value":35.0,"unit":"µg/m³"}}'
```

The threshold above is an example configuration, not an official Pakistani or health recommendation. No threshold is assumed when none is supplied.

**Important semantics**
- Windows use `observed_at_utc`, not Kafka arrival time.
- Events beyond the advanced watermark may be dropped from append-mode output.
- Kafka sink delivery is at-least-once, not exactly-once.
- Deterministic `alert_id` values support downstream deduplication.

Documentation: `docs/m10-windows-watermarks.md`

### M11: Persistence

**Implementation**
- Consumes canonical records from `air-quality-processed`.
- Consumes alert events from `air-quality-alerts`.
- Stores queryable records and batch metadata in SQLite.
- Stores analytical history in Parquet.
- Uses stable record/alert IDs for SQLite upserts.
- Tracks completed micro-batches for retry handling.

**Tests**
```bash
python -m py_compile spark/jobs/m11_persistence.py
python -m unittest spark.tests.test_m11_persistence -v
```

**Run**
```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m11_persistence.py
```

**Optional storage paths**
```bash
spark-submit \
  --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8 \
  spark/jobs/m11_persistence.py \
  --sqlite-path data/airpulse.db \
  --parquet-path data/parquet \
  --checkpoint-path data/checkpoints/m11_persistence
```

SQLite uses transactional upserts and a processed-batch manifest. Parquet batch paths are deterministic. This is application-level idempotency for a single query/checkpoint identity, not a distributed transaction between SQLite and the filesystem.

Do not run two independent M11 queries against the same storage paths simultaneously. Back up SQLite and Parquet together.

### M12: FastAPI REST Backend

**Implementation**
- Read-only REST layer over the M11 SQLite records table.
- API response schemas and repository/service separation.
- Health, overview, cities, latest, history, map, analytics, alerts, sources, PDC and system endpoints.
- OpenAPI documentation.

**Run**
```bash
source .venv/bin/activate
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

OpenAPI UI: `http://localhost:8000/docs`

**Test**
```bash
python -m pytest backend/tests/test_m12_api.py -v
```

The API does not create a database or invent observations. If the M11 database/table is missing, list endpoints return empty results and database health is degraded. Kafka, Spark and source status remain unknown until actual health integrations exist.

Documentation: `docs/m12-api.md`

### M13: WebSocket Streaming

**Implementation**
- WebSocket endpoint: `/ws/v1/stream`
- Read-only SQLite polling helpers.
- Optional city-filtered stream.

**Test**
```bash
python -m pytest backend/tests/test_m13_websocket.py -v
```

**Run backend**
```bash
uvicorn backend.app.main:app --reload
```

WebSocket URLs:
```text
ws://127.0.0.1:8000/ws/v1/stream
ws://127.0.0.1:8000/ws/v1/stream?city=Lahore
```

The database defaults to `data/airpulse.db`. Set `AIRPULSE_DB_PATH` if the database is stored elsewhere.

Documentation: `docs/m13-websockets.md`

### M14: Frontend Foundation

**Implementation**
- React 18, TypeScript and Vite.
- Responsive dashboard shell with sidebar and topbar.
- Reusable status pills, metric cards and design tokens.
- Initial overview scaffold.
- Placeholder and unknown states instead of fabricated measurements.

**Run**
```bash
cd frontend
npm ci
npm run typecheck
npm run build
npm run dev
```

Open `http://localhost:5173`.

Requirements: Node.js 20.19+ or 22.12+, npm 10+.

### M15: Overview and Live Map

**Implementation**
- API client for the M12 REST contract.
- Leaflet map using stored API coordinates.
- API-backed overview metrics and latest-observation table.
- City and pollutant filters.
- Loading, error and empty states.

**Verify**
```bash
cd frontend
npm run typecheck
npm run build
```

The map displays only coordinates returned by the backend. OpenStreetMap tiles require internet access. The module does not create synthetic readings or AQI values.

### M16: City Monitoring and Analytics

**Implementation**
- City Monitoring page using `/api/v1/cities` and city-filtered `/api/v1/latest`.
- City cards with API-returned record totals and timestamps.
- Air Quality Analytics page using `/api/v1/analytics`.
- Pollutant record-count chart with sample-size notes.
- Loading, empty and API error states.

**Verify**
```bash
cd frontend
npm run typecheck
npm run build
```

Analytics counts are record counts, not pollutant concentrations. The bounded API sample can contain up to 500 records. This module does not calculate AQI, severity or forecasts.

### M17: Historical Trends and CSV Export

**Implementation**
- Historical Trends page using `/api/v1/history`.
- Start/end date, city and pollutant filters.
- API pagination of 25 records per page.
- CSV export of the currently loaded page only.
- Explicit loading, error and empty-result states.

**Verify**
```bash
cd frontend
npm run typecheck
npm run build
```

The CSV export contains only the rows currently loaded in the browser, up to 25. It does not claim to export every matching database record.

### M18: Alerts and Data Sources

**Implementation**
- Alerts page using `/api/v1/alerts`.
- Data Sources page using `/api/v1/sources`.
- Pagination, empty and error states.
- Typed API client methods and dashboard navigation.

**Data integrity**
- Alert records come from the `air-quality-alerts` topic.
- The current source service checks whether the SQLite `source_logs` table exists.
- Source-log rows are not exposed by the current API contract.
- The UI does not invent provider status, sync times or alert events.

**Verify**
```bash
cd frontend
npm run typecheck
npm run build
```

### M19: PDC Experiments and Benchmarks

**Implemented experiments**
- Deterministic `TEST_FIXTURE` benchmark input.
- Equivalent sequential Python and Spark DataFrame aggregations with correctness assertions.
- DataFrame partition sweep: 1, 2, 4 and 8.
- RDD filter, map and reduceByKey operations.
- Spark SQL over a temporary view.
- Lazy logical and physical plan evidence.
- Cache versus no-cache measurements using `MEMORY_ONLY`.
- Shuffle/repartition experiment.
- Repeated raw trials, throughput, speedup, efficiency and environment metadata.
- Separate Structured Streaming file-source checkpoint/restart demonstration.

**Resource policy**
- Spark `local[2]`.
- 1 GiB driver memory.
- Two default shuffle partitions.
- Default benchmark dataset: 50,000 rows.
- Supported benchmark size: 1,000–250,000 rows.

**Run benchmark**
```bash
source .venv/bin/activate
python -m spark.benchmarks.run_benchmarks --rows 50000 --trials 3
```

**Lighter benchmark**
```bash
python -m spark.benchmarks.run_benchmarks --rows 10000 --trials 2
```

**Checkpoint/restart experiment**
```bash
python -m spark.experiments.checkpoint_recovery
```

**Tests**
```bash
python -m pytest -q spark/tests/test_benchmark_utils.py
```

**Artifacts**
Each run creates a unique directory under `data/benchmarks/` containing:
- `summary.json`: measured results, variation, throughput, speedup, efficiency, environment and limitations.
- `raw_trials.csv`: individual trial measurements.
- `dataset_manifest.json`: fixture classification, generator, seed and row count.
- Logical and physical Spark plan evidence.

The checkpoint experiment creates its own report, input fixtures, checkpoint state and Parquet output.

**Interpretation**
- Startup/warm-up time is recorded separately from steady-state timings.
- Sequential and Spark implementations perform equivalent operations and are correctness-checked.
- Speedup = sequential average time / Spark average time.
- Parallel efficiency = speedup / 2 local workers.
- Spark may be slower than sequential Python on small datasets because of startup, scheduling and shuffle overhead.
- Partition counts above two do not increase the number of local worker cores.
- The checkpoint experiment proves local file-source restart behavior only. It does not prove Kafka offset recovery or exactly-once SQLite writes.
- Spark UI at `http://localhost:4040` is available only while the Spark application is running.

Never present benchmark fixture records as real air-quality observations.

### M20: PDC Performance and System Health

**PDC Performance page**
- Reads saved M19 benchmark summaries through `GET /api/v1/pdc`.
- Displays available benchmark runs, fixture row counts, sequential baseline, Spark partition timings, throughput, speedup, efficiency and environment metadata.
- Shows recorded benchmark limitations.
- Uses an empty state if no valid benchmark artifacts exist.

**System Health page**
- Calls `GET /api/v1/system`.
- Shows API request availability and the repository's database probe.
- Kafka, Spark, collector and WebSocket remain `Unknown` unless actual live probes or heartbeats are configured.
- Refreshes the displayed system-health snapshot every 15 seconds. This is a UI polling interval, not a provider update-frequency claim.

**Backend tests**
```bash
source .venv/bin/activate
python -m pytest backend/tests/test_observability.py -q
python -m pytest backend/tests -q
```

**Frontend verification**
```bash
cd frontend
npm run typecheck
npm run build
```

**API contracts**
- `GET /api/v1/pdc`: valid M19 summary artifacts, newest first, availability flag, items, latest run ID and provenance note.
- `GET /api/v1/system`: component statuses, details, observation timestamp and explanation of unknown states.

Documentation: `docs/m20-observability.md`

---

## Requirements and Setup

### 1. Verify the environment

From the repository root in WSL Ubuntu:

```bash
python3 scripts/verify_module0.py
python3 scripts/verify_environment.py
```

The environment verifier reports installed tools. It does not automatically install packages, upgrade software or modify system settings.

### 2. Activate Python environment

```bash
source .venv/bin/activate
```

If the project virtual environment has not been created, follow the setup instructions in `versions.md` and the project's environment documentation.

### 3. Install frontend dependencies

```bash
cd frontend
npm ci
```

Use `npm ci` to install from the committed lockfile. Do not delete `package-lock.json` to fix platform-specific optional dependency issues.

### 4. Validate external data sources

This probe requires internet access:

```bash
python3 scripts/validate_sources.py \
  --provider open-meteo \
  --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar
```

It saves timestamped response fixtures under `data/samples/`. OpenAQ additionally requires an API key supplied through the `OPENAQ_API_KEY` environment variable.

---

## Running the Application

Run services in separate WSL Ubuntu terminals. Activate the Python virtual environment in terminals that run Python services.

### Terminal 1: Kafka

```bash
./infrastructure/scripts/start_kafka.sh
./infrastructure/scripts/create_topics.sh
```

Kafka host applications use `localhost:9092`. Containers on the Compose network use `kafka:29092`.

See `docs/kafka-design.md` for topic and lifecycle details.

### Terminal 2: Backend

From the repository root:

```bash
source .venv/bin/activate
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

Backend API: `http://localhost:8000/api/v1`

OpenAPI docs: `http://localhost:8000/docs`

### Terminal 3: Frontend

```bash
cd frontend
npm run dev -- --host 0.0.0.0
```

Open: `http://localhost:5173`

If the backend URL differs, configure `VITE_API_BASE_URL` using the frontend environment example. Configure allowed frontend origins using `AIRPULSE_CORS_ORIGINS` as described in the backend documentation.

### Spark streaming jobs

Start the relevant Kafka topics and upstream jobs before running downstream jobs. For example, M10 requires validated records on `air-quality-processed`, while M11 consumes processed records and alert events.

Use the module-specific commands above and the detailed documentation under `docs/`.

---

## Testing and Verification

### Backend

Run all backend tests:

```bash
source .venv/bin/activate
PYTHONPATH=. python -m pytest backend/tests -q
```

### Spark

```bash
source .venv/bin/activate
PYTHONPATH=. python -m pytest spark/tests -q
```

### Frontend

```bash
cd frontend
npm run typecheck
npm run build
```

### Git checks

Run from Windows PowerShell at the repository root:

```powershell
git status --short
git diff --check
```

Do not commit `node_modules/`, `dist/`, local `.env` files, generated checkpoint directories or large generated Parquet data.

Only claim a test, live service or end-to-end pipeline as verified after it has actually been run and its result recorded.

---

## API and WebSocket Reference

The API is versioned under `/api/v1`.

| Endpoint | Purpose |
|---|---|
| `/api/v1/health` | API and database health information |
| `/api/v1/overview` | Dashboard overview |
| `/api/v1/cities` | Available cities and their stored data |
| `/api/v1/latest` | Latest stored observations |
| `/api/v1/history` | Bounded, filterable historical records |
| `/api/v1/map` | Stored map coordinates |
| `/api/v1/analytics` | API-backed pollutant analytics |
| `/api/v1/alerts` | Persisted alert records |
| `/api/v1/sources` | Data-source availability information |
| `/api/v1/pdc` | Saved benchmark artifact summaries |
| `/api/v1/system` | Conservative component health snapshot |

WebSocket:
```text
/ws/v1/stream
/ws/v1/stream?city=Lahore
```

For exact request parameters and response schemas, use `http://localhost:8000/docs` and `docs/`.

---

## Data Storage

### SQLite

Default database:
```text
data/airpulse.db
```

The M11 persistence layer stores queryable records and processed-batch metadata. M12 reads the records table without creating or modifying the database.

### Parquet

Default analytical storage:
```text
data/parquet/
```

M11 writes deterministic batch/topic paths. Do not manually edit active batch directories while a streaming job is running.

### Spark checkpoints

Checkpoint paths are configured per streaming job under `data/checkpoints/`. Preserve the correct checkpoint when restarting a job whose state must be recovered.

### Benchmark artifacts

```text
data/benchmarks/
```

Keep useful benchmark JSON/CSV evidence. Avoid committing large checkpoint state, generated Parquet datasets or temporary fixture directories.

---

## Known Limitations

- Actual provider availability depends on external APIs, network access and provider coverage.
- A successful API/database check does not prove Kafka, Spark, collector or WebSocket availability.
- Kafka and Spark statuses remain unknown until actual probes or heartbeats are implemented.
- M10 Kafka delivery is at-least-once; deterministic IDs support deduplication but do not make the sink exactly-once.
- M11 SQLite and Parquet are not a distributed transaction.
- M13 WebSocket streaming reads newly persisted records; it is not a direct Kafka WebSocket bridge.
- M16 analytics uses bounded record counts, not pollutant concentration severity.
- M17 CSV export downloads only the currently loaded page.
- M18 source-log records are not exposed by the current API contract.
- M19 benchmarks use synthetic deterministic test fixtures, not ground observations.
- M19 checkpoint recovery demonstrates local file-source recovery only.
- M20 saved benchmark artifacts do not represent current live Spark jobs, stages, tasks or streaming-query status.
- Spark runs locally on the available laptop cores; it is not a multi-node cluster.
- No official AQI, health or regulatory threshold is assumed without an explicitly configured and validated source.

---

## Repository Structure

```text
airpulse-pakistan/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── repositories/
│   │   ├── schemas/
│   │   └── services/
│   └── tests/
├── collectors/
├── data/
│   ├── benchmarks/
│   ├── checkpoints/
│   ├── parquet/
│   └── samples/
├── docs/
├── frontend/
│   └── src/
│       ├── api/
│       ├── layouts/
│       ├── pages/
│       └── styles/
├── infrastructure/
├── scripts/
├── spark/
│   ├── benchmarks/
│   ├── experiments/
│   ├── jobs/
│   └── tests/
├── DECISIONS.md
├── HANDOFF.md
├── PROJECT_SPECIFICATION.md
├── PROJECT_STATUS.md
├── README.md
└── versions.md
```

## Project Documentation

- `PROJECT_SPECIFICATION.md` — overall project specification.
- `PROJECT_STATUS.md` — current implementation and verification status.
- `HANDOFF.md` — development handoff and next steps.
- `DECISIONS.md` — recorded architecture and implementation decisions.
- `versions.md` — runtime and dependency versions.
- `docs/` — detailed module design, API contracts, Kafka, WebSocket, benchmark and observability documentation.

Individual `README_M10.md` through `README_M20.md` files are retained as module-specific installation and delivery notes. This main README is the consolidated project guide.
