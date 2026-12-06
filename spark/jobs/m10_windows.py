"""M10: Event-time windows, watermarks, and configurable alert publishing.

Consumes validated canonical records from air-quality-processed.
M8 remains responsible for raw-record validation and dead-letter routing.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession
import sys as _airpulse_sys
from pathlib import Path as _airpulse_Path
_airpulse_sys.path.insert(0, str(_airpulse_Path(__file__).resolve().parents[2]))
from spark.telemetry import start_telemetry_poller
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    StringType,
    StructField,
    StructType,
)

ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP_SERVERS = "localhost:9092"
INPUT_TOPIC = "air-quality-processed"
ALERTS_TOPIC = "air-quality-alerts"
CHECKPOINT = str(ROOT / "data" / "checkpoints" / "m10_windows")

logger = logging.getLogger("airpulse.m10")

CANONICAL_SCHEMA = StructType(
    [
        StructField("record_id", StringType(), True),
        StructField("data_type", StringType(), True),
        StructField("provider", StringType(), True),
        StructField("city", StringType(), True),
        StructField("pollutant", StringType(), True),
        StructField("value", DoubleType(), True),
        StructField("unit", StringType(), True),
        StructField("observed_at_utc", StringType(), True),
    ]
)

REQUIRED_COLUMNS = {
    "record_id",
    "data_type",
    "provider",
    "city",
    "pollutant",
    "value",
    "unit",
    "observed_at_utc",
}


def validate_columns(df: DataFrame) -> None:
    """Raise a clear error when required canonical fields are absent."""
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")


def prepare_events(df: DataFrame) -> DataFrame:
    """Parse event time and discard rows that cannot be aggregated safely."""
    return (
        df.withColumn(
            "event_time",
            F.to_timestamp(F.col("observed_at_utc")),
        )
        .withColumn("value", F.col("value").cast("double"))
        .filter(
            F.col("event_time").isNotNull()
            & F.col("value").isNotNull()
            & (~F.isnan(F.col("value")))
            & (F.col("value") >= 0)
            & F.col("city").isNotNull()
            & F.col("pollutant").isNotNull()
            & F.col("unit").isNotNull()
        )
    )


def aggregate_windowed_records(
    prepared_df: DataFrame,
    window_duration: str = "5 minutes",
) -> DataFrame:
    """Aggregate prepared events into event-time windows."""
    return (
        prepared_df.groupBy(
            F.window("event_time", window_duration),
            "city",
            "pollutant",
            "unit",
            "provider",
            "data_type",
        )
        .agg(
            F.round(F.avg("value"), 2).alias("average_value"),
            F.round(F.max("value"), 2).alias("maximum_value"),
            F.count("*").alias("record_count"),
        )
        .select(
            F.col("window.start").alias("window_start"),
            F.col("window.end").alias("window_end"),
            "city",
            "pollutant",
            "unit",
            "provider",
            "data_type",
            "average_value",
            "maximum_value",
            "record_count",
        )
    )


def build_windowed_aggregates(
    stream_df: DataFrame,
    window_duration: str = "5 minutes",
    watermark_delay: str = "10 minutes",
) -> DataFrame:
    """Build a streaming window aggregation with an event-time watermark."""
    if not stream_df.isStreaming:
        raise ValueError("Expected a streaming DataFrame")

    validate_columns(stream_df)
    prepared = prepare_events(stream_df).withWatermark(
        "event_time",
        watermark_delay,
    )
    return aggregate_windowed_records(prepared, window_duration)


def parse_thresholds(raw_json: str | None) -> dict[str, dict[str, Any]]:
    """Parse explicit operator thresholds; no default alert limits are assumed.

    Expected example:
    {"pm25":{"value":35.0,"unit":"µg/m³"}}
    Values are illustrative configuration inputs, not built-in health standards.
    """
    if not raw_json:
        return {}

    parsed = json.loads(raw_json)
    if not isinstance(parsed, dict):
        raise ValueError("Threshold configuration must be a JSON object")

    thresholds: dict[str, dict[str, Any]] = {}
    for pollutant, config in parsed.items():
        if not isinstance(config, dict):
            raise ValueError(
                f"Threshold for {pollutant} must contain value and unit"
            )
        if "value" not in config or "unit" not in config:
            raise ValueError(
                f"Threshold for {pollutant} requires value and unit"
            )

        value = float(config["value"])
        unit = str(config["unit"]).strip()
        if value < 0 or not unit:
            raise ValueError(
                f"Threshold for {pollutant} must have non-negative value and unit"
            )

        thresholds[str(pollutant).lower()] = {
            "value": value,
            "unit": unit,
        }

    return thresholds


def build_alert_events(
    aggregate_df: DataFrame,
    thresholds: dict[str, dict[str, Any]],
) -> DataFrame:
    """Keep only aggregate rows exceeding an explicitly configured threshold."""
    if not thresholds:
        return aggregate_df.filter(F.lit(False)).select(
            F.lit(None).cast("string").alias("alert_id"),
            F.lit(None).cast("string").alias("alert_type"),
            F.lit(None).cast("timestamp").alias("window_start"),
            F.lit(None).cast("timestamp").alias("window_end"),
            F.lit(None).cast("string").alias("city"),
            F.lit(None).cast("string").alias("pollutant"),
            F.lit(None).cast("string").alias("unit"),
            F.lit(None).cast("string").alias("provider"),
            F.lit(None).cast("string").alias("data_type"),
            F.lit(None).cast("double").alias("average_value"),
            F.lit(None).cast("double").alias("maximum_value"),
            F.lit(None).cast("long").alias("record_count"),
            F.lit(None).cast("double").alias("configured_threshold"),
        )

    alert_frames = []
    for pollutant, config in thresholds.items():
        threshold_value = float(config["value"])
        threshold_unit = str(config["unit"])

        selected = aggregate_df.filter(
            (F.lower(F.col("pollutant")) == pollutant)
            & (F.col("unit") == threshold_unit)
            & (F.col("average_value") > threshold_value)
        )

        alert_id = F.sha2(
            F.concat_ws(
                "|",
                F.col("window_start").cast("string"),
                F.col("window_end").cast("string"),
                F.col("city"),
                F.col("pollutant"),
                F.col("provider"),
                F.col("data_type"),
                F.lit(str(threshold_value)),
                F.lit(threshold_unit),
            ),
            256,
        )

        alert_frames.append(
            selected.select(
                alert_id.alias("alert_id"),
                F.lit("WINDOW_AVERAGE_THRESHOLD_EXCEEDED").alias("alert_type"),
                "window_start",
                "window_end",
                "city",
                "pollutant",
                "unit",
                "provider",
                "data_type",
                "average_value",
                "maximum_value",
                "record_count",
                F.lit(threshold_value).alias("configured_threshold"),
            )
        )

    result = alert_frames[0]
    for frame in alert_frames[1:]:
        result = result.unionByName(frame)
    return result


def publish_alert_batch(
    batch_df: DataFrame,
    batch_id: int,
    thresholds: dict[str, dict[str, Any]],
    bootstrap_servers: str = BOOTSTRAP_SERVERS,
) -> None:
    """Publish threshold alerts; empty threshold config means no alerts."""
    if not thresholds:
        logger.info(
            "Micro-batch %s: no alert thresholds configured; no alerts published",
            batch_id,
        )
        batch_df.show(truncate=False)
        return

    alerts = build_alert_events(batch_df, thresholds)
    kafka_rows = alerts.select(
        F.col("alert_id").cast("string").alias("key"),
        F.to_json(F.struct(*[F.col(c) for c in alerts.columns])).alias("value"),
    )

    (
        kafka_rows.write.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap_servers)
        .option("topic", ALERTS_TOPIC)
        .save()
    )
    logger.info("Published alert candidates for micro-batch %s", batch_id)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AirPulse M10 event-time windows and alert publisher"
    )
    parser.add_argument(
        "--window-duration",
        default="5 minutes",
        choices=["1 minute", "5 minutes", "15 minutes"],
        help="Event-time aggregation window",
    )
    parser.add_argument(
        "--watermark-delay",
        default="10 minutes",
        help="Allowed event-time lateness watermark delay",
    )
    parser.add_argument(
        "--starting-offsets",
        choices=["earliest", "latest"],
        default="latest",
        help="Kafka starting offsets for a new checkpoint",
    )
    parser.add_argument(
        "--thresholds-json",
        default="",
        help='Explicit thresholds, e.g. \'{"pm25":{"value":35,"unit":"µg/m³"}}\'',
    )
    args = parser.parse_args()

    thresholds = parse_thresholds(args.thresholds_json)

    spark = (
        SparkSession.builder.master("local[1]")
        .appName("AirPulse-M10-Event-Time-Windows")
        .config("spark.ui.enabled", "true")
        .config("spark.ui.port", "4041")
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

    logger.info("M10 input topic: %s", INPUT_TOPIC)
    logger.info("M10 alerts topic: %s", ALERTS_TOPIC)
    logger.info("Window: %s; watermark: %s", args.window_duration, args.watermark_delay)
    logger.info("Configured alert pollutants: %s", sorted(thresholds))

    kafka_stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
        .option("subscribe", INPUT_TOPIC)
        .option("startingOffsets", args.starting_offsets)
        .option("maxOffsetsPerTrigger", "500")
        .option("failOnDataLoss", "false")
        .load()
    )

    canonical_stream = (
        kafka_stream.select(
            F.from_json(
                F.col("value").cast("string"),
                CANONICAL_SCHEMA,
            ).alias("record")
        )
        .select("record.*")
    )

    aggregates = build_windowed_aggregates(
        canonical_stream,
        window_duration=args.window_duration,
        watermark_delay=args.watermark_delay,
    )

    query = (
        aggregates.writeStream.outputMode("append")
        .foreachBatch(
            lambda batch_df, batch_id: publish_alert_batch(
                batch_df,
                batch_id,
                thresholds,
            )
        )
        .option("checkpointLocation", CHECKPOINT)
        .trigger(processingTime="10 seconds")
        .start()
    )

    start_telemetry_poller(query, "m10")
    try:
        query.awaitTermination()
    except KeyboardInterrupt:
        logger.info("Stopping M10 stream")
        query.stop()
    finally:
        spark.stop()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    main()
