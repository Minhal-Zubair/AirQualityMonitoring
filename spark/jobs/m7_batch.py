"""AirPulse Pakistan M7: Spark batch processing foundation."""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, DoubleType
)
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from collectors.open_meteo import OpenMeteoCollector
from collectors.config import CollectorSettings


def load_canonical_records():
    """Load saved API responses and validate through the existing M4 collector."""
    collector = OpenMeteoCollector(CollectorSettings())
    records = []

    files = sorted((ROOT / "data/samples").glob("open-meteo_*.json"))

    if not files:
        raise RuntimeError("No Open-Meteo sample files found.")

    for path in files:
        wrapper = json.loads(path.read_text(encoding="utf-8"))
        retrieved = datetime.fromisoformat(
            wrapper["retrieved_at_utc"]
        ).astimezone(timezone.utc)

        result = collector.parse_response(
            wrapper["city"],
            wrapper["response"],
            now=retrieved,
            retrieved_at=retrieved,
        )

        if result.rejected:
            raise RuntimeError(f"Rejected records in {path.name}: {result.rejected}")

        records.extend(record.to_dict() for record in result.records)

    return records


def main():
    records = load_canonical_records()

    if not records:
        raise RuntimeError("No valid canonical records produced.")

    schema = StructType([
        StructField("schema_version", IntegerType(), False),
        StructField("record_id", StringType(), False),
        StructField("data_type", StringType(), False),
        StructField("provider", StringType(), False),
        StructField("city", StringType(), False),
        StructField("pollutant", StringType(), False),
        StructField("value", DoubleType(), True),
        StructField("unit", StringType(), True),
        StructField("observed_at_utc", StringType(), False),
        StructField("quality_status", StringType(), False),
    ])

    spark = (
        SparkSession.builder
        .master("local[2]")
        .appName("AirPulse-M7-Batch")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        print("\n========== AIRPULSE M7 ==========")

        # 1. Create DataFrame using explicit schema
        df = spark.createDataFrame(records, schema=schema).cache()

        print("\n[1] DATAFRAME")
        df.printSchema()
        print("Total records:", df.count())

        # 2. DataFrame transformations
        print("\n[2] FILTER: PM2.5 records")
        pm25 = df.filter(F.col("pollutant") == "pm25")
        pm25.select("city", "pollutant", "value", "unit").show(truncate=False)

        # 3. Grouping and aggregation
        print("\n[3] CITY-WISE POLLUTANT AGGREGATION")
        summary = (
            df.filter(F.col("value").isNotNull())
            .groupBy("city", "pollutant", "unit")
            .agg(
                F.round(F.avg("value"), 2).alias("average_value"),
                F.round(F.max("value"), 2).alias("maximum_value"),
                F.count("*").alias("record_count"),
            )
            .orderBy("city", "pollutant")
        )
        summary.show(50, truncate=False)

        # 4. Spark SQL
        print("\n[4] SPARK SQL")
        df.createOrReplaceTempView("air_quality")

        spark.sql("""
            SELECT city, COUNT(*) AS observations,
                   COUNT(DISTINCT pollutant) AS pollutant_types
            FROM air_quality
            GROUP BY city
            ORDER BY city
        """).show(truncate=False)

        # 5. RDD operations
        print("\n[5] RDD OPERATIONS")
        rdd = spark.sparkContext.parallelize(records, 2)
        city_counts = (
            rdd.map(lambda record: (record["city"], 1))
            .reduceByKey(lambda a, b: a + b)
            .collect()
        )
        print("Records per city:", sorted(city_counts))
        print("RDD partitions:", rdd.getNumPartitions())

        # 6. Partition inspection
        print("\n[6] DATAFRAME PARTITIONS")
        partitioned = df.repartition(2)
        print("Partitions after repartition:", partitioned.rdd.getNumPartitions())

        # 7. Execution plan
        print("\n[7] EXECUTION PLAN")
        summary.explain(mode="formatted")

        print("\n========== M7 COMPLETED ==========")

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
