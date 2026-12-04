"""AirPulse M9: Spark cleaning and AQI eligibility analytics."""

import sys
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, DoubleType, ArrayType
)
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from spark.jobs.m7_batch import load_canonical_records


SCHEMA = StructType([
    StructField("record_id", StringType(), False),
    StructField("data_type", StringType(), False),
    StructField("provider", StringType(), False),
    StructField("city", StringType(), False),
    StructField("pollutant", StringType(), False),
    StructField("value", DoubleType(), True),
    StructField("unit", StringType(), True),
    StructField("observed_at_utc", StringType(), False),
    StructField("quality_status", StringType(), False),
    StructField("quality_flags", ArrayType(StringType()), True),
    StructField("provider_reported_us_aqi", DoubleType(), True),
])


def prepare_records():
    """Load M7 canonical records and expose provider AQI separately."""
    records = load_canonical_records()

    prepared = []
    for record in records:
        provenance = record.get("provenance") or {}

        prepared.append({
            "record_id": record["record_id"],
            "data_type": record["data_type"],
            "provider": record["provider"],
            "city": record["city"],
            "pollutant": record["pollutant"],
            "value": float(record["value"]) if record["value"] is not None else None,
            "unit": record["unit"],
            "observed_at_utc": record["observed_at_utc"],
            "quality_status": record["quality_status"],
            "quality_flags": record["quality_flags"],
            "provider_reported_us_aqi": (
                float(provenance["provider_reported_us_aqi"])
                if provenance.get("provider_reported_us_aqi") is not None
                else None
            ),
        })

    return prepared


def main():
    records = prepare_records()

    if not records:
        raise RuntimeError("No canonical records available for M9.")

    spark = (
        SparkSession.builder
        .master("local[2]")
        .appName("AirPulse-M9-Cleaning-AQI")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        print("\n========== AIRPULSE M9 ==========")

        df = spark.createDataFrame(records, schema=SCHEMA).cache()

        print("\n[1] INPUT RECORDS")
        print("Total records:", df.count())

        print("\n[2] DATA CLASSIFICATION")
        df.groupBy("data_type").count().show()

        print("\n[3] QUALITY STATUS")
        df.groupBy("quality_status").count().show()

        print("\n[4] QUALITY FLAGS")
        df.select(
            "record_id", "city", "pollutant", "quality_flags"
        ).show(20, truncate=False)

        print("\n[5] VALUE VALIDATION")
        invalid = df.filter(
            F.col("value").isNull()
            | F.isnan("value")
            | (F.col("value") < 0)
        )

        valid = df.filter(
            F.col("value").isNotNull()
            & (~F.isnan("value"))
            & (F.col("value") >= 0)
        )

        print("Valid concentration records:", valid.count())
        print("Invalid/missing concentration records:", invalid.count())

        print("\n[6] CITY-WISE POLLUTANT SUMMARY")
        (
            valid.groupBy("city", "pollutant", "unit")
            .agg(
                F.round(F.avg("value"), 2).alias("average"),
                F.round(F.max("value"), 2).alias("maximum"),
                F.count("*").alias("record_count"),
            )
            .orderBy("city", "pollutant")
            .show(50, truncate=False)
        )

        print("\n[7] PROVIDER-REPORTED AQI")
        (
            df.filter(F.col("provider_reported_us_aqi").isNotNull())
            .select(
                "city", "provider",
                "provider_reported_us_aqi"
            )
            .distinct()
            .show(truncate=False)
        )

        print("\n[8] INTERNAL AQI STATUS")
        print(
            "Calculated AQI: UNAVAILABLE — current-only records "
            "do not provide the required averaging-period data."
        )

        print("\n========== M9 CLEANING COMPLETED ==========")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
