# Reference repository review

Reviewed uploaded archive: `Live-Air-Quality-Monitoring-main (1).zip` (47 entries).

The repository README describes OpenWeatherMap polling, Kafka, Spark Structured Streaming (plus a pure-Python fallback), SQLite, Flask + Socket.IO and GradientBoostingRegressor predictions. It uses four terminal processes and Docker Compose for Kafka/Zookeeper/Kafka UI. It is a useful end-to-end reference, but it is not directly copied because the complete AirPulse blueprint specifies FastAPI, React/TypeScript, WebSockets, Recharts, Leaflet, SQLite and Parquet.

## Keep as reference
- Separation of producer, Spark processor, storage and dashboard.
- Real stream processing rather than only a static chart.
- Health/alert and historical-data concepts.
- AQI-focused visual hierarchy and dark dashboard direction.

## Do not carry over by default
- OpenWeatherMap API-key dependency (source choice must follow M2 evidence).
- Pure-Python fallback that could obscure whether Spark is actually executing.
- Flask/Socket.IO stack (blueprint requires FastAPI + React).
- GradientBoosting prediction model (not required in blueprint; avoid added RAM/CPU and unsupported prediction claims).
- Zookeeper/Kafka UI if a single KRaft broker is sufficient.

The blueprint's feature list and acceptance criteria remain authoritative.
