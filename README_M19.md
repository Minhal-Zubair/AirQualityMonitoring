# AirPulse Pakistan — Module 19: PDC Experiments & Benchmarks

This is an additive M19 module pack. Extract it into the existing `airpulse-pakistan` repository root. It adds experiment scripts and tests; it does not replace the existing API, frontend, M17 or M18 files.

## What it implements

- Deterministic, explicitly labelled `TEST_FIXTURE` benchmark input (never real air-quality observations).
- Equivalent sequential Python and Spark DataFrame aggregations, with correctness assertions.
- Spark DataFrame partition sweep: 1, 2, 4 and 8 partitions.
- RDD `filter` / `map` / `reduceByKey` transformations and a bounded `collect` action.
- Spark SQL over a temporary view.
- Lazy-evaluation logical plan and physical-plan evidence files.
- Repeated cache vs no-cache measurements using `MEMORY_ONLY`.
- Shuffle/repartition experiment and output partition reporting.
- Repeated raw trials, throughput, speedup, parallel-efficiency calculation and environment metadata.
- A separate Structured Streaming file-source checkpoint/restart test.

## Resource policy

The benchmark uses Spark `local[2]`, 1 GiB driver memory, two default shuffle partitions and a bounded dataset (default 50,000 rows; allowed 1,000–250,000). Keep other heavy services stopped while running it on the 8 GB laptop. Partition experiments above two partitions change task/partition layout, not the number of local worker cores. This is single-machine local parallel execution, not a multi-node cluster.

## Run from repository root (WSL Ubuntu)

```bash
source .venv/bin/activate
python -m spark.benchmarks.run_benchmarks --rows 50000 --trials 3
```

For a lighter first run:

```bash
python -m spark.benchmarks.run_benchmarks --rows 10000 --trials 2
```

Run the checkpoint/restart demonstration separately:

```bash
python -m spark.experiments.checkpoint_recovery
```

Run tests:

```bash
python -m pytest -q spark/tests/test_benchmark_utils.py
```

## Artifacts

Each benchmark execution creates a unique directory under `data/benchmarks/` containing:

- `summary.json` — measured averages, variation, throughput, speedup, efficiency, environment and limitations.
- `raw_trials.csv` — per-trial measurements.
- `dataset_manifest.json` — fixture classification, generator, seed and row count.
- `dataframe_physical_plan.txt` and `lazy_logical_plan.txt` — Spark plan evidence.

The checkpoint demo creates its own unique directory with input fixture files, checkpoint state, Parquet output and `checkpoint_recovery_report.json`.

Do not commit large checkpoint directories or generated Parquet data. Keep benchmark JSON/CSV reports when useful as evidence, and never represent fixture rows as live observations.

## Interpretation rules

- Startup/warm-up time is recorded separately and excluded from steady-state partition timings.
- Sequential and Spark paths perform the same filter and grouped count/sum/max aggregation; Spark output is checked against the sequential result.
- Speedup = sequential average time / Spark average time.
- Parallel efficiency = speedup / 2 local workers. It can exceed 1 in small/noisy runs; report it as a measured ratio, not a promise.
- A faster result is not guaranteed. Spark startup, scheduling and shuffle overhead can make Spark slower on small inputs.
- Process peak RSS and host logical CPU count are coarse available metrics, not per-task CPU profiling.
- Spark UI (`http://localhost:4040`) is available only while the Spark application is running. Capture jobs/stages/tasks during the run if evidence is required.
- Checkpoint script demonstrates local file-source checkpoint/restart only. It does not prove Kafka offset recovery or exactly-once writes to SQLite.
