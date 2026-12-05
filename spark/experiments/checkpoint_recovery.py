"""Controlled Structured Streaming file-source checkpoint/restart demonstration.

This verifies Spark checkpoint recovery mechanics on a local file source. It is
NOT evidence of Kafka offset recovery or exactly-once writes to an external DB.
Run: python -m spark.experiments.checkpoint_recovery --output-dir data/benchmarks
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession, functions as F, types as T


def _write_batch(path: Path, batch_id: str, start_id: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    rows = [{"event_id": f"{batch_id}-{i}", "value": float(i), "event_time": datetime.now(timezone.utc).isoformat()}
            for i in range(start_id, start_id + 3)]
    (path / f"{batch_id}.json").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")


def run(output_root: Path) -> Path:
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = output_root / f"m19-checkpoint-{run_id}"
    input_dir, checkpoint_dir, sink_dir = root / "input", root / "checkpoint", root / "parquet_output"
    _write_batch(input_dir, "batch_one", 1)
    schema = T.StructType([T.StructField("event_id", T.StringType()), T.StructField("value", T.DoubleType()),
                           T.StructField("event_time", T.StringType())])
    spark = (SparkSession.builder.appName("AirPulse-M19-Checkpoint-Recovery")
             .master("local[2]").config("spark.driver.memory", "1g")
             .config("spark.sql.shuffle.partitions", "2").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    def execute_available_now() -> None:
        stream = spark.readStream.schema(schema).json(str(input_dir)).withColumn("run_seen_at", F.current_timestamp())
        query = (stream.writeStream.format("parquet").outputMode("append")
                 .option("path", str(sink_dir)).option("checkpointLocation", str(checkpoint_dir))
                 .trigger(availableNow=True).start())
        query.awaitTermination(120)
        if query.isActive:
            query.stop()
            raise TimeoutError("Structured Streaming availableNow query exceeded 120 seconds")
        if query.exception() is not None:
            raise RuntimeError(str(query.exception()))

    try:
        execute_available_now()
        first_count = spark.read.parquet(str(sink_dir)).count()
        _write_batch(input_dir, "batch_two", 4)
        execute_available_now()  # same checkpoint: previously seen file is not reprocessed
        final_df = spark.read.parquet(str(sink_dir))
        final_count = final_df.count()
        unique_ids = final_df.select("event_id").distinct().count()
        result = {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source": "local JSON file stream (controlled test fixture)",
            "checkpoint_path": str(checkpoint_dir),
            "sink_path": str(sink_dir),
            "first_run_output_rows": first_count,
            "after_restart_output_rows": final_count,
            "unique_event_ids": unique_ids,
            "recovery_check_passed": first_count == 3 and final_count == 6 and unique_ids == 6,
            "limitations": ["File-source checkpoint/restart demonstration only; Kafka offsets were not tested.",
                            "Parquet sink result does not establish exactly-once delivery to SQLite or external systems."],
        }
        root.mkdir(parents=True, exist_ok=True)
        (root / "checkpoint_recovery_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        if not result["recovery_check_passed"]:
            raise AssertionError(f"Checkpoint recovery verification failed: {result}")
        print(f"Checkpoint recovery passed: {root}")
        return root
    finally:
        spark.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/benchmarks"))
    args = parser.parse_args()
    run(args.output_dir)


if __name__ == "__main__":
    main()
