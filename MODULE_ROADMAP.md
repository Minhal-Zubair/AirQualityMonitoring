# Major implementation blocks

| Block | Blueprint modules | Scope | Exit condition |
|---|---|---|---|
| Phase 1 | M0–M2 | Repository, environment checks, source research | M0 pass; M1 verified on laptop; M2 source evidence and approved source decision |
| Phase 2 | M3–M4 | Canonical schema, quality layer, adapters and scheduler | Fixture-backed schema tests and at least one permitted adapter |
| Phase 3 | M5–M6 | Single-broker Kafka KRaft and producer | Topics, smoke tests and canonical messages in raw topic |
| Phase 4 | M7–M10 | Spark batch, Kafka streaming, AQI analytics, windows/watermarks | Spark batch and streaming tests pass with checkpoints |
| Phase 5 | M11–M13 | SQLite/Parquet, FastAPI, WebSockets | Persistence/API contracts and reconnect tests pass |
| Phase 6 | M14–M18 | React design system and all product pages | All 10 blueprint pages integrated with real API states |
| Phase 7 | M19–M20 | PDC benchmark suite and performance/system-health UI | Reproducible measured results and honest metrics |
| Phase 8 | M21–M22 | Reliability/security, docs, deployment and final demo | Full acceptance checklist and demo rehearsal |

Large blocks bundle related modules; dependencies and blueprint acceptance criteria remain in force. A block is not marked complete merely because files were written.
