# Version Register

## Previously reported by the user (not re-probed in this Phase 1 run)
| Component | Reported version / setting | Status |
|---|---|---|
| OS | Windows 11 + WSL2 Ubuntu 24.04 | Previously reported |
| Python | 3.11.18 (venv) | Previously reported |
| Java | 17.0.21.1 | Previously reported |
| PySpark | 3.5.8 | Previously installed |
| Py4J | 0.10.9.9 | Previously installed |
| Docker Desktop | 4.86.0 | Previously reported |
| Docker Engine | 29.7.2 | Previously reported |
| Node.js | 26.14.0 | Previously reported |
| uv | 0.13.12 | Previously reported |
| WSL memory | 4 GB configured; Docker engine reported ~3.5 GiB | Previously reported |

## Project compatibility targets (to verify/pin before each implementation module)
| Component | Target | Notes |
|---|---|---|
| Python | 3.11.x | Matches PySpark 3.5.x baseline used previously |
| Java | 17 | Required for Spark baseline |
| PySpark | 3.5.8 | User previously installed this version |
| Spark Kafka connector | `org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8` | Exact Spark/Scala match; validate when M8 starts |
| Kafka | `apache/kafka:3.9.2` | Pinned in M5 Compose; runtime image pull/start still to verify |
| FastAPI / React / Vite | Pin in M12/M14 | Do not add frontend dependencies in Phase 1 |

Do not upgrade a working environment just to match an arbitrary latest version. Record any compatibility issue and decision before changing pins.

## M5 implementation pins
- Kafka image: `apache/kafka:3.9.2` (declared; not yet pulled/started in this environment).
- Docker Compose: 5.3.1 (user-reported; runtime Compose validation pending).

## M6 producer dependency
- `kafka-python==2.2.15` (pinned in `requirements-m6.txt`; install only when running M6 producer).
