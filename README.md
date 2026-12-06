# AirPulse Pakistan 🇵🇰
### Real-Time Air Quality Monitoring and Big Data Analytics Platform

AirPulse Pakistan is a real-time air-quality monitoring and analytics platform designed to collect, process, store, and visualize air-quality observations for major cities across Pakistan.

The project demonstrates an end-to-end Big Data pipeline using **Apache Kafka, PySpark, Spark Structured Streaming, FastAPI, and React**. It combines automated data collection, stream processing, historical storage, API services, and an interactive dashboard in one integrated system.

The platform currently monitors six Pakistani cities: Lahore, Karachi, Islamabad, Faisalabad, Multan, and Peshawar.

> **Data transparency:** The currently operational production collector uses Open-Meteo air-quality data, which provides modelled estimates rather than direct ground-station measurements. AirPulse clearly identifies this distinction and does not present modelled estimates as ground-sensor observations.

---

## Project Overview

Air pollution is an important environmental and public-health concern. Understanding air-quality conditions requires collecting observations from multiple locations, processing pollutant measurements, tracking historical changes, and presenting the results in an accessible format.

AirPulse Pakistan addresses this problem through an integrated data engineering and analytics pipeline.

The platform is designed to:

- Collect air-quality data for selected Pakistani cities.
- Publish incoming records to Apache Kafka.
- Process streaming and batch data using PySpark.
- Validate and clean incoming records.
- Perform event-time window aggregation.
- Generate rule-based alert candidates.
- Persist processed records in SQLite and Parquet.
- Provide REST API access through FastAPI.
- Visualize air-quality information through a React dashboard.
- Demonstrate practical Apache Spark and Big Data Processing concepts.

---

## Monitored Cities

The current city configuration includes:

| City | Country |
|---|---|
| Lahore | Pakistan |
| Karachi | Pakistan |
| Islamabad | Pakistan |
| Faisalabad | Pakistan |
| Multan | Pakistan |
| Peshawar | Pakistan |

City coverage reflects the application's configured locations. It does not imply that every city has an operational ground-level air-quality sensor.

---

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Stream Processing | Apache Spark / PySpark |
| Streaming Engine | Spark Structured Streaming |
| Message Broker | Apache Kafka |
| Kafka Mode | KRaft |
| Backend | FastAPI |
| Frontend | React, TypeScript, Vite |
| Database | SQLite |
| Historical Storage | Apache Parquet |
| Data Visualization | React-based dashboard and Leaflet maps |
| Containerization | Docker |
| Runtime Environment | Windows 11 + WSL2 Ubuntu |

### Core Technologies

**Apache Kafka**

Used as the message broker between data collection and stream-processing components. The current local deployment uses Kafka in KRaft mode.

**PySpark**

Used for batch processing, Kafka-based streaming, data transformations, window aggregation, and persistence workflows.

**FastAPI**

Provides REST endpoints for dashboard data, historical records, alerts, source information, and system health.

**React**

Provides the interactive frontend for monitoring cities, exploring observations, viewing analytics, and checking system status.

---

## System Architecture

The platform follows an end-to-end data engineering architecture:

```mermaid
flowchart TD
    A[Open-Meteo Air Quality API]
    B[Python Data Collector]
    C[Apache Kafka]
    D[PySpark M8 Streaming]
    E[PySpark M9 Data Cleaning]
    F[PySpark M10 Window Aggregation]
    G[PySpark M11 Persistence]
    H[SQLite Database]
    I[Parquet Storage]
    J[FastAPI Backend]
    K[React Dashboard]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    G --> I
    H --> J
    I --> J
    J --> K
```

### Data Flow

1. The Python collector requests air-quality information for the configured cities.
2. Collected records are validated and published to Kafka.
3. PySpark Structured Streaming consumes records from Kafka.
4. Processing jobs clean and transform incoming data.
5. Window-based processing evaluates configured pollutant thresholds.
6. Persistence jobs save processed records and batch information.
7. FastAPI exposes stored information through REST endpoints.
8. The React dashboard retrieves and displays the available information.

---

## Apache Spark Implementation

Apache Spark is the primary Big Data processing technology used in this project.

The implementation is organized into separate processing modules.

| Module | Implementation | Purpose |
|---|---|---|
| M7 | Batch Processing | Process historical and sample records using Spark DataFrames |
| M8 | Kafka Streaming | Consume records from Kafka using Structured Streaming |
| M9 | Data Cleaning | Validate and transform incoming records |
| M10 | Window Processing | Perform event-time window aggregation and generate alert candidates |
| M11 | Persistence | Store processed records in SQLite and Parquet |

### Additional Spark Concepts

The project also includes dedicated experiments and performance demonstrations covering relevant Apache Spark concepts, including:

- RDD operations
- DataFrame transformations
- Partitioning
- Caching
- Shuffle operations
- Batch processing
- Structured Streaming
- Checkpointing and recovery
- Sequential Python versus Spark benchmarking

The PDC Performance module provides a place to demonstrate actual processing metrics and experiment results.

**Execution limitation:** The always-on M8/M10/M11 pipeline uses a constrained Spark local profile (`local[1]`, 512 MiB driver heap, one configured shuffle partition, and at most 500 Kafka records per micro-batch) for an 8 GB laptop. Existing M10/M11 checkpoint metadata restored two shuffle partitions during the latest recovery; checkpoints were preserved, so the configured value is not yet effective for those recovered queries. This demonstrates single-worker local streaming, not a multi-machine distributed cluster; benchmark runs may use separate settings.

---

## Data Collection and Sources

### Open-Meteo

The currently operational production collector uses the Open-Meteo Air Quality API.

It collects available pollutant information for the six configured cities.

The collector records:

- City and geographic coordinates
- Pollutant name
- Measurement value and unit
- Observation timestamp
- Ingestion timestamp
- Provider information
- Data classification
- Request and collection status

The configured collection interval is 300 seconds.

### OpenAQ

An OpenAQ adapter has been implemented and tested separately.

However, it is not currently integrated into the production Kafka producer pipeline. Therefore, OpenAQ should not be interpreted as an active production data source.

### Data Classification

AirPulse distinguishes between:

| Classification | Meaning |
|---|---|
| GROUND_SENSOR | Measurement from a physical monitoring sensor |
| MODELLED | Estimated value produced by an atmospheric or environmental model |
| FORECAST | Predicted future value |
| UNKNOWN | Data classification could not be established |

The currently operational Open-Meteo production records are identified as `MODELLED`.

---

## Dashboard Modules

The React dashboard provides multiple application modules.

| Module | Description |
|---|---|
| Overview | Monitoring summary, pollutant information, and geographic coverage |
| Live Map | Observation locations with stored coordinates and explicit source caveats |
| City Monitoring | City-level observations and pollutant details |
| Analytics | Pollutant and data-distribution analytics |
| Historical Trends | Historical observations, filtering, pagination, and CSV export |
| Alerts | Stored alert records and notification functionality |
| Data Sources | Collection cycles, source status, and ingestion information |
| PDC Performance | Spark processing and benchmark demonstrations |
| System Health | Backend, database, Kafka, Spark, collector, and WebSocket health |
| About Project | Architecture, data flow, Spark concepts, and project limitations |

Dashboard information is retrieved through backend APIs rather than relying on hardcoded sample values.

---

## Alert Processing

AirPulse includes a rule-based alert-processing workflow.

The current PM2.5 alert configuration uses a threshold of 35 µg/m³.

The processing pipeline evaluates incoming observations and can generate alert candidates based on the configured rules.

The Alerts module displays stored alert records, including relevant city, pollutant, value, threshold, timestamp, and source information where available.

Browser notification functionality is also implemented in the frontend.

Browser notifications depend on notification permission and the application's running state. Persistent push notifications while the browser is closed are not claimed.

---

## Backend API

The backend is implemented using FastAPI.

It exposes endpoints for health checks, monitoring summaries, historical observations, city information, alerts, analytics, and system status.

Important API endpoints include:

| Endpoint | Purpose |
|---|---|
| `/api/v1/health` | API and database health |
| `/api/v1/overview` | Dashboard overview |
| `/api/v1/latest` | Latest observations |
| `/api/v1/history` | Historical records |
| `/api/v1/cities` | Configured city information |
| `/api/v1/map` | Geographic observation data |
| `/api/v1/analytics` | Analytics summaries |
| `/api/v1/alerts` | Stored alert records |
| `/api/v1/sources` | Data collection history |
| `/api/v1/system` | System component health |

Interactive API documentation is available through FastAPI Swagger UI.

---

## Database and Storage

AirPulse uses SQLite for application-level persisted records and operational metadata.

Apache Parquet is used for historical and processed data storage.

The SQLite database includes tables such as:

- `records`
- `processed_batches`
- `source_logs`

These tables support observation storage, batch tracking, and collector execution history.

Kafka messages and Spark checkpoints are maintained separately to support the streaming workflow.

---

## Installation and Setup

### Prerequisites

The development environment requires:

- Windows 11
- WSL2 with Ubuntu 24.04
- Python 3.11
- Java 17
- Docker Desktop with WSL2 integration
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Minhal-Zubair/AirQualityMonitoring.git
cd AirQualityMonitoring
```

### 2. Create and Activate Python Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python Dependencies

Install the dependencies from the repository's documented requirements files.

### 4. Configure Environment Variables

Review `.env.example` and configure the required local environment settings.

Never commit API keys, credentials, or private environment files.

### 5. Start the Application

From the project root:

```bash
./scripts/start_airpulse.sh
```

### 6. Access the Application

| Service | URL |
|---|---|
| Frontend Dashboard | http://localhost:5173 |
| FastAPI Backend | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |

### 7. Stop the Application

```bash
./scripts/stop_airpulse.sh
```

---

## Testing and Verification

The project includes tests for backend functionality, Kafka integration, Spark jobs, and frontend compilation.

Verification activities include:

- Data schema validation
- Collector tests
- Kafka producer tests
- Spark batch and streaming tests
- Window aggregation tests
- Persistence tests
- Backend API tests
- Frontend TypeScript checks and production builds
- System health checks

During the December 5, 2026 integration verification:

- Overview, latest, history, sources, and system API endpoints returned HTTP 200.
- API health reported an available database.
- The overview API reported 234 persisted records at the time of that check.
- The system health endpoint reported API, database, Kafka, Spark, collector, and WebSocket components as available.
- The latest inspected collector cycle reported 36 records collected and 36 Kafka acknowledgements.

These are verification snapshots, not fixed application totals. Record counts and operational metrics change as the system runs.

---

## Performance and Benchmarking

AirPulse includes Spark experiments and benchmark workflows to demonstrate the practical application of Big Data concepts.

The project compares sequential Python processing with Spark processing under documented local test conditions.

Benchmark results must be interpreted in context.

For small datasets on a single laptop, Spark's execution overhead can make it slower than sequential Python. The project does not claim that Spark always outperforms Python or that the current deployment is a multi-node cluster.

Only measured benchmark results should be used when reporting execution time, speedup, throughput, or efficiency.

---

## Current Limitations

The following limitations are important for interpreting the system correctly:

1. The operational production collector currently uses Open-Meteo modelled air-quality estimates.
2. OpenAQ adapter implementation and tests do not mean OpenAQ is integrated into the production collection pipeline.
3. The current Spark deployment uses local execution mode rather than a multi-machine cluster.
4. Kafka currently uses a single local broker with replication factor 1; it is not a high-availability Kafka cluster.
5. Browser notifications require browser permission and an active application context.
6. Modelled estimates must not be interpreted as direct ground-sensor measurements.
7. AQI values must only be calculated and displayed when the required pollutant, unit, averaging period, and applicable standard are available and validated.
8. Spark benchmark conclusions depend on the dataset size, configuration, hardware, and measured execution conditions.

---

## Project Goals

AirPulse Pakistan demonstrates how Big Data technologies can be applied to an environmental monitoring problem through:

- Automated data collection
- Distributed-data-processing concepts
- Real-time streaming architecture
- Historical data management
- Rule-based alert generation
- REST API development
- Interactive dashboard visualization
- System monitoring and performance analysis

The objective is to build a reproducible, transparent, and technically credible air-quality monitoring platform.

---

## Future Improvements

Potential future improvements include:

- Integration of verified ground-sensor data sources
- Additional validated environmental data providers
- More advanced time-series analysis
- Improved city-level comparison visualizations
- More extensive failure and recovery testing
- Scalable multi-node Spark and Kafka deployment
- Persistent push notifications
- Expanded benchmark experiments
- Further dashboard usability and accessibility improvements

---

## Academic Context

**Project:** AirPulse Pakistan  
**Course:** Parallel and Distributed Computing (PDC)  
**Core Technology:** Apache Spark / PySpark  
**Repository:** [AirQualityMonitoring](https://github.com/Minhal-Zubair/AirQualityMonitoring)

---

## License

Add the project's selected license here before publishing the repository as an open-source project.

---

**AirPulse Pakistan — Turning Air Quality Data into Actionable Insights.**