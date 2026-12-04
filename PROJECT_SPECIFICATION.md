# Project Specification — AirPulse Pakistan

## Identity
**Final title:** AirPulse Pakistan – Real-Time Air Quality Monitoring and Parallel Analytics System Using Apache Spark.

## Source-of-truth hierarchy
1. `AirPulse_Pakistan_Complete_Project_Blueprint.docx` — full scope, architecture, module sequence, acceptance criteria and UI requirements.
2. `AirPulse_Initial_Setup_and_Module_2_Data_Source_Validation.docx` — focused first-work-pack instructions for M0/M1/M2.
3. Uploaded `Live-Air-Quality-Monitoring-main` repository — reference for an existing AQI/Kafka/Spark pipeline and dashboard behavior; it does not override the blueprint.

## Required architecture (preserved)
- Data source adapters and scheduled collection.
- Apache Kafka topics: `air-quality-raw`, `air-quality-processed`, `air-quality-alerts`, `air-quality-dead-letter`.
- PySpark batch/DataFrame processing and Spark Structured Streaming.
- SQLite for application metadata/recent records and Parquet for analytical history/benchmarks.
- FastAPI REST API and WebSocket live updates with REST polling fallback.
- React + TypeScript + Vite, Tailwind, Recharts, Leaflet/React Leaflet.
- Tests, reproducible documentation, PDC experiments and final demo.

## Required UI pages
Overview; Live Map; City Monitoring; Air Quality Analytics; Historical Trends; Pollution Alerts; PDC Performance; Data Sources; System Health; About Project.

## PDC evidence required
RDD; DataFrames; transformations/actions; lazy evaluation; DAG/jobs/stages/tasks; partitions; parallelism; local execution/executor limitations; caching/persistence; shuffle; Spark SQL; event-time windows; watermarking; checkpointing; fault-tolerance/restart; Structured Streaming; sequential-vs-Spark benchmark with reproducible equivalent work; timing, throughput, speedup and efficiency where measurable.

## Data integrity
- Preserve source, station, parameter, source unit/value, measurement time and ingestion time.
- Use UTC internally; display Pakistan Standard Time (`Asia/Karachi`).
- Missing data stays null, never zero-filled.
- Distinguish `GROUND_SENSOR`, `MODELLED`, `FORECAST`, `UNKNOWN`.
- Freshness states: `LIVE`, `STALE`, `UNAVAILABLE`; modelled data must remain visibly labelled `MODELLED` as its data type.
- AQI is calculated only when pollutant, unit, averaging period and documented standard requirements are met. Provider AQI and internally calculated AQI remain separate.
- No invented historical records, station coordinates, alerts or Spark metrics.

## Laptop resource policy
The target laptop has 8 GB RAM. Start with Spark `local[2]`, 1 GiB driver memory, two shuffle partitions and small bounded samples. Kafka is one KRaft broker without Zookeeper or Kafka UI. Start Kafka only during Kafka-dependent work. Run Spark and the broker with conservative resource settings; do not run all services concurrently until measured. Local Spark is not a multi-machine cluster.

## Module roadmap
M0 Repository/control files; M1 environment verification; M2 source research; M3 canonical schema; M4 collectors/adapters; M5 Kafka infrastructure; M6 producer; M7 Spark foundation; M8 Kafka Structured Streaming; M9 cleaning/AQI; M10 windows/watermarks/outputs; M11 SQLite/Parquet; M12 FastAPI; M13 WebSockets; M14 frontend foundation; M15 overview/map; M16 city/analytics; M17 history/export; M18 alerts/sources; M19 PDC benchmarks; M20 PDC/system-health UI; M21 integration/reliability/security; M22 docs/deployment/final demo.
