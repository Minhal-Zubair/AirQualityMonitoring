# AirPulse Pakistan

**Real-Time Air Quality Monitoring and Parallel Analytics System Using Apache Spark**

Current delivery: M0–M5 foundation and runtime-verified Kafka; M6 canonical producer implemented. See `PROJECT_STATUS.md`.

## Project principles
- The complete project blueprint is the product specification.
- The uploaded `Live-Air-Quality-Monitoring` repository is an implementation/UI reference, not a replacement specification.
- Ground observations, modelled estimates, forecasts and unknown data are always distinguished.
- Missing measurements remain null; no invented stations, readings, historical values, alerts or benchmark results.
- Spark runs locally on the student's laptop. This is multi-core local execution, not a multi-machine cluster.

## Laptop-aware execution plan
Target environment: Windows 11 + WSL2 Ubuntu, Ryzen 5 7430U (6 cores / 12 threads), 8 GB RAM, SSD, Java 17, Python 3.11, Docker Desktop.

Initial conservative profile:
- Spark: `local[2]`, driver memory 1 GiB, SQL shuffle partitions 2.
- Kafka: one KRaft broker, no Zookeeper, no Kafka UI; only start when needed.
- Backend/frontend: run in WSL, not in containers during development.
- Do not run every subsystem simultaneously during setup and debugging.
- Keep raw/sample data small until the pipeline is stable.

The final architecture remains Kafka + PySpark Structured Streaming + SQLite/Parquet + FastAPI/WebSockets + React/TypeScript. Resource-conscious execution is not permission to silently remove blueprint features.

## Implemented foundation
- M0–M2 repository, environment and data-source groundwork.
- M3 canonical record schema and validation.
- M4 Open-Meteo and OpenAQ collectors.
- M5 single-broker Kafka KRaft infrastructure (runtime core checks user-verified).
- M6 canonical Kafka producer (local tests pass; live collector-to-Kafka run pending).

## Start in WSL Ubuntu
```bash
cd ~/airpulse-pakistan
python3 scripts/verify_module0.py
python3 scripts/verify_environment.py
```

The environment verifier reports what is installed; it does not auto-install, upgrade, or modify system settings.

## Data-source probe (requires internet)
```bash
python3 scripts/validate_sources.py --provider open-meteo --cities Lahore Karachi Islamabad Faisalabad Multan Peshawar
```
This makes real requests and saves timestamped response fixtures under `data/samples/`. It must be run before M2 can be marked complete. OpenAQ additionally requires an API key in the environment variable `OPENAQ_API_KEY`.

## Current phase status
See `PROJECT_STATUS.md` and `HANDOFF.md`. M2 is intentionally not marked complete until the source probe is run and the ground-sensor access questions are resolved.


## Kafka (M5)
Kafka KRaft setup, topic management and lifecycle commands are documented in `docs/kafka-design.md`. From WSL Ubuntu, run `./infrastructure/scripts/start_kafka.sh`, then `./infrastructure/scripts/create_topics.sh`. Host applications use `localhost:9092`; containers on the Compose network use `kafka:29092`. User verified broker health, all four topics, and produce/consume smoke tests on Docker Desktop. See `docs/kafka-design.md` and `docs/m6-producer.md`.

## M6 producer
See `docs/m6-producer.md` for the one-time dependency install and the command that publishes current Open-Meteo canonical records to Kafka.
