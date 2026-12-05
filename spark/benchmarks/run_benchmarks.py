"""Run measured sequential-vs-Spark and PDC experiments on bounded TEST_FIXTURE data.

Run from the repository root with the project's activated virtual environment:
    python -m spark.benchmarks.run_benchmarks --rows 50000 --trials 3
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spark.benchmarks.benchmark_utils import make_test_fixture, safe_efficiency, safe_speedup, sequential_aggregate


def _max_rss_mb() -> float | None:
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux reports KiB; macOS reports bytes.
        return round(value / (1024 if sys.platform.startswith("linux") else 1024 * 1024), 2)
    except Exception:
        return None


def _environment() -> dict[str, Any]:
    try:
        import pyspark
        pyspark_version = pyspark.__version__
    except Exception:
        pyspark_version = "unavailable"
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_logical_count": os.cpu_count(),
        "pyspark": pyspark_version,
        "spark_master": "local[2]",
        "driver_memory": "1g",
        "default_shuffle_partitions": 2,
        "process_max_rss_mb_at_capture": _max_rss_mb(),
    }


def _spark_aggregate(df, partitions: int):
    from pyspark.sql import functions as F
    partitioned = df.repartition(partitions, "city", "pollutant")
    return (
        partitioned.filter(F.col("value") >= 0)
        .groupBy("city", "pollutant")
        .agg(F.count("*").alias("record_count"), F.sum("value").alias("value_sum"), F.max("value").alias("value_max"))
    )


def _normalize_spark_rows(rows) -> dict[tuple[str, str], tuple[int, float, float]]:
    return {
        (row["city"], row["pollutant"]): (
            int(row["record_count"]), round(float(row["value_sum"]), 4), round(float(row["value_max"]), 4)
        )
        for row in rows
    }


def run(rows_count: int, trials: int, output_root: Path) -> Path:
    if rows_count < 1000 or rows_count > 250000:
        raise ValueError("--rows must be between 1000 and 250000 to keep laptop runs bounded")
    if trials < 2 or trials > 10:
        raise ValueError("--trials must be between 2 and 10")

    from pyspark import StorageLevel
    from pyspark.sql import SparkSession, types as T

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = output_root / f"m19-{run_id}"
    run_dir.mkdir(parents=True, exist_ok=False)
    fixture = make_test_fixture(rows_count)

    spark = (
        SparkSession.builder.appName("AirPulse-M19-PDC-Benchmarks")
        .master("local[2]")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "true")
        .config("spark.sql.adaptive.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    schema = T.StructType([
        T.StructField("city", T.StringType(), False),
        T.StructField("pollutant", T.StringType(), False),
        T.StructField("value", T.DoubleType(), False),
        T.StructField("day", T.IntegerType(), False),
    ])
    df = spark.createDataFrame(fixture, schema=schema)
    df.createOrReplaceTempView("test_fixture_air_quality")

    records: list[dict[str, Any]] = []
    try:
        # Warm Spark once; startup is reported separately and not hidden in steady-state timings.
        startup_started = time.perf_counter()
        df.count()
        spark_warmup_seconds = time.perf_counter() - startup_started

        # Sequential baseline and Spark partition runs execute the same count/sum/max aggregation.
        seq_times: list[float] = []
        seq_expected = None
        for trial in range(1, trials + 1):
            started = time.perf_counter()
            result = sequential_aggregate(fixture)
            elapsed = time.perf_counter() - started
            seq_expected = result
            seq_times.append(elapsed)
            records.append({"experiment": "sequential_baseline", "trial": trial, "partitions": 1,
                            "elapsed_seconds": elapsed, "rows": rows_count,
                            "throughput_rows_per_second": rows_count / elapsed if elapsed else None})

        partition_summaries: list[dict[str, Any]] = []
        for partitions in (1, 2, 4, 8):
            timings: list[float] = []
            spark_result = None
            for trial in range(1, trials + 1):
                started = time.perf_counter()
                spark_result = _normalize_spark_rows(_spark_aggregate(df, partitions).collect())
                elapsed = time.perf_counter() - started
                timings.append(elapsed)
                records.append({"experiment": "spark_dataframe_partition", "trial": trial,
                                "partitions": partitions, "elapsed_seconds": elapsed, "rows": rows_count,
                                "throughput_rows_per_second": rows_count / elapsed if elapsed else None})
            if spark_result != seq_expected:
                raise AssertionError(f"Spark output mismatch at {partitions} partitions")
            average = statistics.mean(timings)
            seq_average = statistics.mean(seq_times)
            speedup = safe_speedup(seq_average, average)
            partition_summaries.append({
                "partitions": partitions,
                "average_seconds": round(average, 6),
                "stdev_seconds": round(statistics.stdev(timings), 6) if len(timings) > 1 else 0,
                "throughput_rows_per_second": round(rows_count / average, 2) if average else None,
                "speedup_vs_sequential": speedup,
                "parallel_efficiency_two_local_workers": safe_efficiency(speedup, 2),
                "output_matches_sequential": True,
            })

        # RDD transformation/action demonstration; bounded collect is only aggregated output.
        rdd = spark.sparkContext.parallelize(fixture, 2)
        rdd_started = time.perf_counter()
        rdd_agg = (rdd.filter(lambda x: x[2] >= 0)
                   .map(lambda x: ((x[0], x[1]), (1, x[2], x[2])))
                   .reduceByKey(lambda a, b: (a[0] + b[0], a[1] + b[1], max(a[2], b[2])))
                   .collect())
        rdd_seconds = time.perf_counter() - rdd_started
        rdd_result = {key: (int(v[0]), round(float(v[1]), 4), round(float(v[2]), 4)) for key, v in rdd_agg}
        if rdd_result != seq_expected:
            raise AssertionError("RDD output does not match sequential baseline")

        # Spark SQL demonstrates structured query execution on the same fixture.
        sql_started = time.perf_counter()
        sql_rows = spark.sql("""SELECT city, pollutant, COUNT(*) AS record_count,
                               SUM(value) AS value_sum, MAX(value) AS value_max
                               FROM test_fixture_air_quality WHERE value >= 0
                               GROUP BY city, pollutant""").collect()
        sql_seconds = time.perf_counter() - sql_started
        if _normalize_spark_rows(sql_rows) != seq_expected:
            raise AssertionError("Spark SQL output does not match sequential baseline")

        # Cache experiment: materialize once, then compare repeated actions.
        cache_df = df.repartition(2).persist(StorageLevel.MEMORY_ONLY)
        cache_df.count()  # materialize cache outside timed repeated actions
        no_cache_times: list[float] = []
        cached_times: list[float] = []
        for _ in range(trials):
            started = time.perf_counter()
            df.groupBy("city", "pollutant").count().collect()
            no_cache_times.append(time.perf_counter() - started)
            started = time.perf_counter()
            cache_df.groupBy("city", "pollutant").count().collect()
            cached_times.append(time.perf_counter() - started)
        cache_df.unpersist()

        # Capture a physical plan showing exchanges/shuffle boundaries and lazy evaluation.
        plan_path = run_dir / "dataframe_physical_plan.txt"
        plan_path.write_text(_spark_aggregate(df, 4)._jdf.queryExecution().executedPlan().toString(), encoding="utf-8")
        lazy_df = df.filter("value >= 0").select("city", "pollutant", "value")
        lazy_plan = lazy_df._jdf.queryExecution().logical().toString()
        (run_dir / "lazy_logical_plan.txt").write_text(lazy_plan, encoding="utf-8")

        # Shuffle demonstration: groupBy + explicit repartition; report measured partition distribution.
        shuffle_df = df.repartition(4, "city").groupBy("city").count()
        shuffle_started = time.perf_counter()
        shuffle_result = shuffle_df.collect()
        shuffle_seconds = time.perf_counter() - shuffle_started
        output_partitions = shuffle_df.rdd.getNumPartitions()

        summary = {
            "schema_version": "1.0",
            "run_id": run_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "data_classification": "TEST_FIXTURE_NOT_REAL_AIR_QUALITY_OBSERVATIONS",
            "dataset": {"rows": rows_count, "seed": 20261205, "cities": 6, "pollutants": 6},
            "methodology": {"trials": trials, "warmup_included_in_steady_state": False,
                            "spark_startup_and_warmup_seconds": round(spark_warmup_seconds, 6),
                            "equivalent_operation": "filter value >= 0; group by city,pollutant; count,sum,max",
                            "spark_master": "local[2]", "local_worker_count_for_efficiency": 2,
                            "partition_sweep": [1, 2, 4, 8]},
            "environment": _environment(),
            "sequential": {"average_seconds": round(statistics.mean(seq_times), 6),
                           "stdev_seconds": round(statistics.stdev(seq_times), 6),
                           "throughput_rows_per_second": round(rows_count / statistics.mean(seq_times), 2)},
            "spark_dataframe_partitions": partition_summaries,
            "concept_experiments": {
                "rdd": {"elapsed_seconds": round(rdd_seconds, 6), "output_matches_sequential": True,
                        "transformations": ["filter", "map", "reduceByKey"], "action": "collect bounded aggregate"},
                "spark_sql": {"elapsed_seconds": round(sql_seconds, 6), "output_matches_sequential": True},
                "cache": {"storage_level": "MEMORY_ONLY", "trials": trials,
                          "no_cache_average_seconds": round(statistics.mean(no_cache_times), 6),
                          "cached_average_seconds": round(statistics.mean(cached_times), 6)},
                "shuffle": {"elapsed_seconds": round(shuffle_seconds, 6), "output_groups": len(shuffle_result),
                            "result_partitions": output_partitions, "operation": "repartition(4, city) + groupBy(city)"},
                "lazy_evaluation": {"logical_plan_file": "lazy_logical_plan.txt",
                                     "action_used_to_trigger_execution": "count/collect"},
                "dag_stage_task_evidence": {"spark_ui_url_when_enabled": "http://localhost:4040",
                                             "note": "Spark UI is available only while the application is running; capture jobs/stages/tasks during execution."},
            },
            "limitations": ["Single-machine local[2] execution; not a multi-node cluster.",
                            "Fixture data is deterministic test input, not real pollution observations.",
                            "CPU/memory metrics are limited to process peak RSS and host logical CPU count; no per-task CPU profiling is claimed."],
        }
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        with (run_dir / "raw_trials.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["experiment", "trial", "partitions", "elapsed_seconds", "rows", "throughput_rows_per_second"])
            writer.writeheader()
            writer.writerows(records)
        (run_dir / "dataset_manifest.json").write_text(json.dumps({
            "classification": "TEST_FIXTURE_NOT_REAL_AIR_QUALITY_OBSERVATIONS",
            "generator": "spark.benchmarks.benchmark_utils.make_test_fixture",
            "seed": 20261205, "rows": rows_count, "fields": ["city", "pollutant", "value", "day"],
            "note": "Synthetic deterministic benchmark input only; never display as live dashboard readings."
        }, indent=2), encoding="utf-8")
        print(f"M19 benchmark artifacts saved: {run_dir}")
        print(f"Sequential average: {summary['sequential']['average_seconds']} s")
        for item in partition_summaries:
            print(f"Spark partitions={item['partitions']}: {item['average_seconds']} s; speedup={item['speedup_vs_sequential']}")
        return run_dir
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=50000, help="bounded deterministic TEST_FIXTURE row count (1000..250000)")
    parser.add_argument("--trials", type=int, default=3, help="repeated trials (2..10)")
    parser.add_argument("--output-dir", type=Path, default=Path("data/benchmarks"))
    args = parser.parse_args()
    run(args.rows, args.trials, args.output_dir)


if __name__ == "__main__":
    main()
