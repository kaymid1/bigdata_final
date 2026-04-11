import argparse
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, current_timestamp, expr, from_json, lit, to_date, to_timestamp
from pyspark.sql.types import (
    DoubleType,
    LongType,
    MapType,
    StringType,
    StructField,
    StructType,
)


def build_spark(app_name: str) -> SparkSession:
    return SparkSession.builder.appName(app_name).enableHiveSupport().getOrCreate()


def load_jsonl(spark: SparkSession, path: str):
    return spark.read.json(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load local ingest output jsonl files into Bronze Delta tables")
    parser.add_argument("--input-dir", default="/ingest-output")
    args = parser.parse_args()

    spark = build_spark("load_bronze_from_files")

    input_dir = Path(args.input_dir)

    pre_ingest_path = str(input_dir / "sensor_pre_ingest.jsonl")
    weather_path = str(input_dir / "weather_raw.jsonl")
    satellite_path = str(input_dir / "satellite_scenes.jsonl")
    notes_path = str(input_dir / "staff_notes_ocr.jsonl")
    photos_path = str(input_dir / "field_photos.jsonl")
    status_path = str(input_dir / "ingestion_runtime_status.jsonl")

    try:
        pre_ingest = load_jsonl(spark, pre_ingest_path).select(
            "pre_ingest_id",
            "source_type",
            "source_event_id",
            to_timestamp("event_ts").alias("event_ts"),
            to_date("event_date").alias("event_date"),
            "plot_id",
            "sensor_id",
            "sensor_type",
            "payload_json",
            "quality_gate_status",
            "quality_gate_reason",
            "lineage_json",
            to_timestamp("created_ts").alias("created_ts"),
        )
        print(f"[load_bronze] pre_ingest rows={pre_ingest.count()}")
        pre_ingest.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.pre_ingest_events")

        sensor_events = (
            pre_ingest.select(
                current_timestamp().alias("ingest_ts"),
                lit("pre_ingest_file").alias("source"),
                col("source_event_id").alias("message_key"),
                col("event_ts").alias("message_ts"),
                col("source_event_id"),
                col("pre_ingest_id"),
                col("sensor_id").alias("device_id"),
                col("plot_id"),
                col("sensor_type"),
                from_json(col("payload_json"), StructType([
                    StructField("source_event_id", StringType()),
                    StructField("event_ts", StringType()),
                    StructField("plot_id", StringType()),
                    StructField("sensor_id", StringType()),
                    StructField("sensor_type", StringType()),
                    StructField("value", DoubleType()),
                    StructField("unit", StringType()),
                ])).alias("payload"),
                col("payload_json").alias("raw_payload"),
            )
            .select(
                "ingest_ts",
                "source",
                "message_key",
                "message_ts",
                "source_event_id",
                "pre_ingest_id",
                "device_id",
                "plot_id",
                "sensor_type",
                col("payload.value").alias("value"),
                col("payload.unit").alias("unit"),
                "raw_payload",
            )
        )
        print(f"[load_bronze] sensor_events rows={sensor_events.count()}")
        sensor_events.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.sensor_events")
    except Exception as exc:
        print(f"[load_bronze] sensor/pre_ingest load failed: {exc}")

    try:
        weather = load_jsonl(spark, weather_path).select(
            to_timestamp("ingest_ts").alias("ingest_ts"),
            "provider",
            col("lat").cast(DoubleType()).alias("lat"),
            col("lon").cast(DoubleType()).alias("lon"),
            to_timestamp("weather_ts").alias("weather_ts"),
            to_date("weather_date").alias("weather_date"),
            col("temp_c").cast(DoubleType()).alias("temp_c"),
            col("humidity_pct").cast(DoubleType()).alias("humidity_pct"),
            col("rainfall_mm").cast(DoubleType()).alias("rainfall_mm"),
            col("wind_mps").cast(DoubleType()).alias("wind_mps"),
            "raw_payload",
        )
        print(f"[load_bronze] weather rows={weather.count()}")
        weather.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.weather_raw")
    except Exception as exc:
        print(f"[load_bronze] weather load failed: {exc}")

    try:
        sat = load_jsonl(spark, satellite_path).select(
            to_timestamp("ingest_ts").alias("ingest_ts"),
            "scene_id",
            "provider",
            to_timestamp("acquisition_ts").alias("acquisition_ts"),
            to_date("acquisition_date").alias("acquisition_date"),
            col("cloud_cover").cast(DoubleType()).alias("cloud_cover"),
            "aoi_id",
            expr("cast(bands_uri as map<string,string>)").alias("bands_uri"),
            "product_uri",
            "raw_metadata",
        )
        print(f"[load_bronze] satellite rows={sat.count()}")
        sat.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.satellite_scenes")
    except Exception as exc:
        print(f"[load_bronze] satellite load failed: {exc}")

    try:
        notes = load_jsonl(spark, notes_path).select(
            to_timestamp("ingest_ts").alias("ingest_ts"),
            "note_id",
            "staff_id",
            "plot_id",
            to_timestamp("note_ts").alias("note_ts"),
            to_date("note_date").alias("note_date"),
            "language",
            "ocr_text",
            col("ocr_confidence").cast(DoubleType()).alias("ocr_confidence"),
            "raw_payload",
        )
        print(f"[load_bronze] notes rows={notes.count()}")
        notes.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.staff_notes_ocr")
    except Exception as exc:
        print(f"[load_bronze] notes load failed: {exc}")

    try:
        photos = load_jsonl(spark, photos_path).select(
            to_timestamp("ingest_ts").alias("ingest_ts"),
            "photo_id",
            "staff_id",
            "plot_id",
            to_timestamp("taken_ts").alias("taken_ts"),
            to_date("taken_date").alias("taken_date"),
            col("gps_lat").cast(DoubleType()).alias("gps_lat"),
            col("gps_lon").cast(DoubleType()).alias("gps_lon"),
            "image_uri",
            "description",
            "raw_payload",
        )
        print(f"[load_bronze] photos rows={photos.count()}")
        photos.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.field_photos")
    except Exception as exc:
        print(f"[load_bronze] photos load failed: {exc}")

    try:
        status = load_jsonl(spark, status_path).select(
            to_timestamp("status_ts").alias("status_ts"),
            "component",
            "state",
            col("throughput_per_min").cast(DoubleType()).alias("throughput_per_min"),
            col("lag_seconds").cast(LongType()).alias("lag_seconds"),
            to_timestamp("last_event_ts").alias("last_event_ts"),
            col("error_count").cast(LongType()).alias("error_count"),
            "details_json",
        )
        print(f"[load_bronze] runtime_status rows={status.count()}")
        status.write.format("delta").mode("overwrite").option("overwriteSchema", "true").saveAsTable("lakehouse_bronze.ingestion_runtime_status")
    except Exception as exc:
        print(f"[load_bronze] runtime_status load failed: {exc}")

    spark.stop()


if __name__ == "__main__":
    main()
