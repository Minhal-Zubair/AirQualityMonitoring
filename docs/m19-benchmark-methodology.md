# M19 Benchmark Methodology

## Dataset and provenance
The suite creates deterministic synthetic rows using a fixed seed. Every generated row is `TEST_FIXTURE_NOT_REAL_AIR_QUALITY_OBSERVATIONS`. It exists solely to compare equivalent computation paths and must never be inserted into live air-quality tables or displayed as a real observation.

## Comparable operation
All sequential and Spark DataFrame paths filter non-negative values and aggregate by `(city, pollutant)` using count, sum and maximum. Spark results are normalized and compared with the sequential result before a run can be saved as successful.

## Configurations
- Sequential Python baseline.
- Spark DataFrame with 1, 2, 4 and 8 input partitions.
- Spark RDD transformations/actions.
- Spark SQL query.
- Repeated aggregate with and without a materialized `MEMORY_ONLY` cache.
- `repartition` plus `groupBy` shuffle demonstration.

Spark runs in `local[2]`; 4/8 partitions do not create 4/8 worker cores. They change the number of tasks/partitions scheduled over two local workers.

## Metrics
Raw trial elapsed seconds and rows/second are saved. Summary reports mean and standard deviation, speedup relative to sequential, and parallel efficiency relative to two local workers. Spark startup/warm-up is measured separately. Environment metadata includes Python, PySpark, OS/platform, logical CPU count, driver memory and coarse process peak RSS where available.

## Reproducibility
Use the same command, row count, seed and trial count; record the generated run directory. Wall-clock results vary with machine load, thermal state, Java warm-up and background processes. Do not compare runs without noting those conditions. The benchmark does not claim CPU utilization by executor/task unless a separate profiler is used.

## Checkpoint recovery scope
`checkpoint_recovery.py` writes two controlled JSON file batches around two `availableNow` query runs that share the same checkpoint. It verifies the first three rows remain and the second three are added without duplicate event IDs. This is a file-source Structured Streaming checkpoint demonstration, not a Kafka restart test and not an exactly-once database-sink guarantee.

## Spark UI evidence
When enabled, Spark UI normally listens at `http://localhost:4040` while the application is alive. Capture application jobs, stages and tasks during execution. The UI is not expected to remain available after Spark stops; preserve the textual plans and raw results as durable artifacts.
