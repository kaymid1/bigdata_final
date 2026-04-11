import argparse
import os

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, current_timestamp, from_json, to_date
from pyspark.sql.types import DoubleType, StringType, StructField, StructType, TimestampType


def build_spark(app_name: str) -> SparkSession:
    return (
        SparkSession.builder.appName(app_name)
        .enableHiveSupport()
        .getOrCreate()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream Kafka sensor messages into lakehouse_bronze.sensor_events")
    parser.add_argument("--broker", default=os.getenv("KAFKA_BROKER", "kafka:9092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TOPIC", "forest_sensor_events"))
    parser.add_argument("--checkpoint", default=os.getenv("CHECKPOINT", "s3a://lakehouse/checkpoints/sensor_kafka_to_bronze"))
    parser.add_argument("--trigger-seconds", type=int, default=10)
    args = parser.parse_args()

    spark = build_spark("sensor_kafka_to_bronze")

    schema = StructType(
        [
            StructField("source", StringType()),
            StructField("message_ts", StringType()),
            StructField("source_event_id", StringType()),
            StructField("pre_ingest_id", StringType()),
            StructField("device_id", StringType()),
            StructField("plot_id", StringType()),
            StructField("sensor_type", StringType()),
            StructField("value", DoubleType()),
            StructField("unit", StringType()),
            StructField("raw_payload", StringType()),
        ]
    )

    kafka_df = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", args.broker)
        .option("subscribe", args.topic)
        .option("startingOffsets", "latest")
        .load()
    )

    parsed = kafka_df.select(
        col("timestamp").alias("kafka_ts"),
        col("key").cast("string").alias("message_key"),
        from_json(col("value").cast("string"), schema).alias("payload"),
    )

    out_df = parsed.select(
        current_timestamp().alias("ingest_ts"),
        col("payload.source").alias("source"),
        col("message_key").alias("message_key"),
        col("payload.message_ts").cast(TimestampType()).alias("message_ts"),
        col("payload.source_event_id").alias("source_event_id"),
        col("payload.pre_ingest_id").alias("pre_ingest_id"),
        col("payload.device_id").alias("device_id"),
        col("payload.plot_id").alias("plot_id"),
        col("payload.sensor_type").alias("sensor_type"),
        col("payload.value").alias("value"),
        col("payload.unit").alias("unit"),
        col("payload.raw_payload").alias("raw_payload"),
    )

    query = (
        out_df.writeStream.format("delta")
        .outputMode("append")
        .option("checkpointLocation", args.checkpoint)
        .trigger(processingTime=f"{args.trigger_seconds} seconds")
        .toTable("lakehouse_bronze.sensor_events")
    )

    query.awaitTermination()


if __name__ == "__main__":
    main()
