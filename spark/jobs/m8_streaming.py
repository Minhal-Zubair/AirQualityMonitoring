"""M8: Validate Kafka records with Spark Structured Streaming."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Iterator

from pyspark.sql import DataFrame, SparkSession
import sys as _airpulse_sys
from pathlib import Path as _airpulse_Path
_airpulse_sys.path.insert(0, str(_airpulse_Path(__file__).resolve().parents[2]))
from spark.telemetry import start_telemetry_poller
from pyspark.sql.types import (
    StringType,
    StructField,
    StructType,
)

ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP_SERVERS = "localhost:9092"
RAW_TOPIC = "air-quality-raw"
PROCESSED_TOPIC = "air-quality-processed"
DLQ_TOPIC = "air-quality-dead-letter"
CHECKPOINT = str(ROOT / "data" / "checkpoints" / "m8_kafka_stream")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("airpulse.m8")


def validate_partition(rows: Iterator, project_root: str):
    """Validate each Kafka message and route it to its output topic."""
    sys.path.insert(0, project_root)

    from backend.app.schemas.canonical import validate_record_dict

    for row in rows:
        raw_value = row.value
        raw_key = row.key

        metadata = {
            "source_topic": row.topic,
            "source_partition": row.partition,
            "source_offset": row.offset,
        }

        try:
            record = json.loads(raw_value)

            if not isinstance(record, dict):
                raise ValueError("JSON message must contain an object")

            issues = validate_record_dict(record)

            if issues:
                messages = [str(issue) for issue in issues]
                raise ValueError("; ".join(messages))

            record_id = record["record_id"]

            yield (
                PROCESSED_TOPIC,
                record_id,
                json.dumps(record, separators=(",", ":"), sort_keys=True),
            )

        except Exception as exc:
            dead_letter = {
                "error": str(exc),
                "original_key": raw_key,
                "original_value": raw_value,
                **metadata,
            }

            yield (
                DLQ_TOPIC,
                raw_key or "",
                json.dumps(dead_letter, separators=(",", ":"), default=str),
            )


OUTPUT_SCHEMA = StructType(
    [
        StructField("topic", StringType(), nullable=False),
        StructField("key", StringType(), nullable=True),
        StructField("value", StringType(), nullable=False),
    ]
)


def process_batch(batch_df: DataFrame, batch_id: int) -> None:
    """Validate one micro-batch and publish its results to Kafka."""
    spark = batch_df.sparkSession

    validated_rdd = batch_df.rdd.mapPartitions(
        lambda rows: validate_partition(rows, str(ROOT))
    )

    output_df = spark.createDataFrame(validated_rdd, schema=OUTPUT_SCHEMA)

    (
        output_df.selectExpr(
            "CAST(key AS STRING) AS key",
            "CAST(value AS STRING) AS value",
            "topic",
        )
        .write.format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
        .save()
    )

    logger.info("Completed micro-batch %s", batch_id)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AirPulse M8 Spark Kafka streaming validator"
    )
    parser.add_argument(
        "--starting-offsets",
        choices=["earliest", "latest"],
        default="latest",
        help="Kafka starting offsets for a new checkpoint",
    )
    args = parser.parse_args()

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("AirPulse-M8-Kafka-Streaming")
        .config("spark.ui.enabled", "true")
        .config("spark.ui.port", "4040")
        .config("spark.port.maxRetries", "0")
        .config("spark.driver.memory", "512m")
        .config("spark.sql.shuffle.partitions", "1")
        .config(
            "spark.jars.packages",
            "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8",
        )
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("WARN")

    logger.info("Starting AirPulse M8 streaming job")
    logger.info("Kafka bootstrap servers: %s", BOOTSTRAP_SERVERS)
    logger.info("Checkpoint: %s", CHECKPOINT)

    kafka_stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
        .option("subscribe", RAW_TOPIC)
        .option("startingOffsets", args.starting_offsets)
        .option("maxOffsetsPerTrigger", "500")
        .option("failOnDataLoss", "false")
        .load()
    )

    source_df = kafka_stream.selectExpr(
        "CAST(key AS STRING) AS key",
        "CAST(value AS STRING) AS value",
        "topic",
        "partition",
        "offset",
    )

    query = (
        source_df.writeStream.foreachBatch(process_batch)
        .option("checkpointLocation", CHECKPOINT)
        .trigger(processingTime="5 seconds")
        .start()
    )

    start_telemetry_poller(query, "m8")
    try:
        query.awaitTermination()
    except KeyboardInterrupt:
        logger.info("Stopping stream gracefully")
        query.stop()
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
