import argparse
import json
from datetime import datetime, timezone

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    avg,
    col,
    coalesce,
    concat,
    current_timestamp,
    date_sub,
    expr,
    lit,
    max as spark_max,
    min as spark_min,
    regexp_extract,
    round as spark_round,
    row_number,
    sum as spark_sum,
    to_date,
    when,
)
from pyspark.sql.window import Window


def build_spark(app_name: str) -> SparkSession:
    return SparkSession.builder.appName(app_name).enableHiveSupport().getOrCreate()


def ensure_dim_plots(spark: SparkSession) -> None:
    plots = []
    center_lat = 15.335000
    center_lon = 108.252806
    lat_span = 0.0009
    lon_span = 0.0009
    rows = 5
    cols = 5
    lat_step = lat_span / rows
    lon_step = lon_span / cols

    idx = 1
    for r in range(rows):
        for c in range(cols):
            plot_id = f"P{idx:02d}"
            north = center_lat + lat_span / 2 - r * lat_step
            south = center_lat + lat_span / 2 - (r + 1) * lat_step
            west = center_lon - lon_span / 2 + c * lon_step
            east = center_lon - lon_span / 2 + (c + 1) * lon_step
            centroid_lat = (north + south) / 2
            centroid_lon = (east + west) / 2
            geom_wkt = f"POLYGON(({west} {north}, {east} {north}, {east} {south}, {west} {south}, {west} {north}))"
            plots.append(
                (
                    plot_id,
                    f"C{r + 1}",
                    f"Plot {plot_id}",
                    round(1.0 / 25, 4),
                    geom_wkt,
                    centroid_lat,
                    centroid_lon,
                )
            )
            idx += 1

    dim = spark.createDataFrame(
        plots,
        [
            "plot_id",
            "compartment_id",
            "plot_name",
            "area_ha",
            "geom_wkt",
            "centroid_lat",
            "centroid_lon",
        ],
    ).withColumn("updated_ts", current_timestamp())

    dim.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.dim_plots")


def transform_sensor_to_silver(spark: SparkSession) -> None:
    bronze = spark.table("lakehouse_bronze.sensor_events")
    silver = (
        bronze.withColumn("event_ts", col("message_ts"))
        .withColumn("event_date", to_date(col("message_ts")))
        .withColumn(
            "quality_flag",
            when(col("value").isNull(), lit("bad")).otherwise(lit("good")),
        )
        .select(
            "event_ts",
            "event_date",
            "source_event_id",
            "pre_ingest_id",
            col("device_id"),
            col("plot_id"),
            col("sensor_type"),
            col("value"),
            col("unit"),
            col("quality_flag"),
            col("ingest_ts"),
        )
    )
    silver.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.sensor_readings")


def transform_weather_to_silver(spark: SparkSession) -> None:
    weather = spark.table("lakehouse_bronze.weather_raw")
    weather_hourly = weather.select(
        col("weather_ts"),
        col("weather_date"),
        col("provider"),
        col("lat"),
        col("lon"),
        col("temp_c"),
        col("humidity_pct"),
        col("rainfall_mm"),
        col("wind_mps"),
        lit("good").alias("quality_flag"),
        col("ingest_ts"),
    )
    weather_hourly.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.weather_hourly")

    plots = spark.table("lakehouse_silver.dim_plots").select("plot_id")
    plot_weather_hourly = (
        weather_hourly.crossJoin(plots)
        .select(
            "weather_ts",
            "weather_date",
            "plot_id",
            "temp_c",
            "humidity_pct",
            "rainfall_mm",
            "wind_mps",
            "quality_flag",
            "ingest_ts",
        )
    )
    plot_weather_hourly.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.plot_weather_hourly")

    plot_weather_daily = (
        plot_weather_hourly.groupBy(col("weather_date").alias("date"), col("plot_id"))
        .agg(
            spark_sum("rainfall_mm").alias("rainfall_sum_mm"),
            avg("temp_c").alias("temp_avg_c"),
            avg("humidity_pct").alias("humidity_avg_pct"),
            avg("wind_mps").alias("wind_avg_mps"),
        )
        .withColumn("updated_ts", current_timestamp())
    )
    plot_weather_daily.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.plot_weather_daily")


def transform_satellite_to_silver(spark: SparkSession) -> None:
    sat = spark.table("lakehouse_bronze.satellite_scenes")

    ndvi = spark_round(lit(0.62) - col("cloud_cover") * lit(0.003), 3)
    evi = spark_round(ndvi * lit(0.78), 3)

    plots = spark.table("lakehouse_silver.dim_plots").select("plot_id")
    veg = (
        sat.select(
            col("scene_id"),
            col("provider"),
            col("acquisition_date").alias("date"),
            col("cloud_cover"),
            ndvi.alias("ndvi_mean"),
            spark_round(ndvi * lit(0.96), 3).alias("ndvi_p50"),
            spark_round(ndvi * lit(0.8), 3).alias("ndvi_p10"),
            spark_round(ndvi * lit(1.1), 3).alias("ndvi_p90"),
            evi.alias("evi_mean"),
            when(col("cloud_cover") <= 40, lit("good")).otherwise(lit("suspect")).alias("quality_flag"),
        )
        .crossJoin(plots)
        .withColumn("updated_ts", current_timestamp())
    )

    veg.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.plot_veg_index_daily")


def transform_notes_images_to_silver(spark: SparkSession) -> None:
    notes = spark.table("lakehouse_bronze.staff_notes_ocr")
    notes_clean = (
        notes.select(
            "note_id",
            "staff_id",
            "plot_id",
            "note_ts",
            "note_date",
            col("ocr_text").alias("text_clean"),
            col("ocr_text").rlike("(?i)disease").alias("keyword_disease"),
            col("ocr_text").rlike("(?i)drought|dry").alias("keyword_drought"),
            col("ocr_text").rlike("(?i)pest").alias("keyword_pest"),
            col("ocr_text").rlike("(?i)fire|smoke").alias("keyword_fire"),
            when(col("ocr_confidence") < 0.9, lit("medium")).otherwise(lit("low")).alias("severity_guess"),
            "ingest_ts",
        )
    )
    notes_clean.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.staff_notes_clean")

    photos = spark.table("lakehouse_bronze.field_photos")
    photos_clean = (
        photos.select(
            "photo_id",
            "staff_id",
            "plot_id",
            "taken_ts",
            "taken_date",
            "gps_lat",
            "gps_lon",
            "image_uri",
            col("description").rlike("(?i)disease").alias("tag_disease"),
            col("description").rlike("(?i)drought|dry").alias("tag_drought"),
            col("description").rlike("(?i)pest").alias("tag_pest"),
            (~col("description").rlike("(?i)disease|drought|dry|pest")).alias("tag_other"),
            "ingest_ts",
        )
    )
    photos_clean.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.field_photos_clean")


def transform_anomalies_and_events(spark: SparkSession) -> None:
    sensor = spark.table("lakehouse_silver.sensor_readings")
    anomalies = (
        sensor.filter(
            ((col("sensor_type") == "temperature_c") & (col("value") >= 38))
            | ((col("sensor_type") == "soil_moisture_pct") & (col("value") <= 18))
            | ((col("sensor_type") == "humidity_pct") & (col("value") <= 28))
        )
        .withColumn("anomaly_id", expr("uuid()"))
        .withColumn("anomaly_score", lit(0.85))
        .withColumn("rule_name", lit("threshold_rule"))
        .withColumn("details", concat(lit("sensor_type="), col("sensor_type"), lit(",value="), col("value")))
        .select(
            "anomaly_id",
            "plot_id",
            "sensor_type",
            "event_ts",
            "event_date",
            "anomaly_score",
            "rule_name",
            "details",
            "ingest_ts",
        )
    )
    anomalies.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.sensor_anomalies")

    plots = spark.table("lakehouse_silver.dim_plots").select("plot_id", "centroid_lat", "centroid_lon")

    sensor_events = (
        anomalies.join(plots, "plot_id", "left")
        .withColumn("event_id", expr("uuid()"))
        .withColumn("event_type", lit("anomaly"))
        .withColumn("source_type", lit("sensor"))
        .withColumn("source_id", col("anomaly_id"))
        .withColumn("severity", lit("medium"))
        .withColumn("title", lit("Sensor anomaly detected"))
        .withColumn("detail", col("details"))
        .withColumnRenamed("centroid_lat", "lat")
        .withColumnRenamed("centroid_lon", "lon")
        .select(
            "event_id",
            "plot_id",
            "event_date",
            "event_ts",
            "event_type",
            "source_type",
            "source_id",
            "severity",
            "title",
            "detail",
            "lat",
            "lon",
            "ingest_ts",
        )
    )

    notes = spark.table("lakehouse_silver.staff_notes_clean")
    note_events = (
        notes.join(plots, "plot_id", "left")
        .withColumn("event_id", expr("uuid()"))
        .withColumn("event_type", lit("report"))
        .withColumn("source_type", lit("note"))
        .withColumn("source_id", col("note_id"))
        .withColumn(
            "severity",
            when(col("keyword_fire"), lit("high")).when(col("keyword_drought"), lit("medium")).otherwise(lit("low")),
        )
        .withColumn("title", lit("Staff note report"))
        .withColumn("detail", col("text_clean"))
        .withColumnRenamed("note_date", "event_date")
        .withColumnRenamed("note_ts", "event_ts")
        .withColumnRenamed("centroid_lat", "lat")
        .withColumnRenamed("centroid_lon", "lon")
        .select(
            "event_id",
            "plot_id",
            "event_date",
            "event_ts",
            "event_type",
            "source_type",
            "source_id",
            "severity",
            "title",
            "detail",
            "lat",
            "lon",
            "ingest_ts",
        )
    )

    photos = spark.table("lakehouse_silver.field_photos_clean")
    photo_events = (
        photos.withColumn("event_id", expr("uuid()"))
        .withColumn("event_type", lit("photo"))
        .withColumn("source_type", lit("photo"))
        .withColumn("source_id", col("photo_id"))
        .withColumn("severity", when(col("tag_disease") | col("tag_drought") | col("tag_pest"), lit("medium")).otherwise(lit("low")))
        .withColumn("title", lit("Field photo update"))
        .withColumn("detail", lit("Photo metadata ingested"))
        .withColumnRenamed("taken_date", "event_date")
        .withColumnRenamed("taken_ts", "event_ts")
        .withColumnRenamed("gps_lat", "lat")
        .withColumnRenamed("gps_lon", "lon")
        .select(
            "event_id",
            "plot_id",
            "event_date",
            "event_ts",
            "event_type",
            "source_type",
            "source_id",
            "severity",
            "title",
            "detail",
            "lat",
            "lon",
            "ingest_ts",
        )
    )

    all_events = sensor_events.unionByName(note_events).unionByName(photo_events)
    all_events.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.plot_events")


def transform_runtime_status(spark: SparkSession) -> None:
    status = spark.table("lakehouse_bronze.ingestion_runtime_status")
    w = Window.partitionBy("component").orderBy(col("status_ts").desc())
    latest = (
        status.withColumn("rn", row_number().over(w))
        .filter(col("rn") == 1)
        .drop("rn")
    )
    latest.write.format("delta").mode("overwrite").saveAsTable("lakehouse_silver.ingestion_runtime_status_latest")
    latest.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.ingestion_runtime_status")


def build_gold(spark: SparkSession) -> None:
    plots = spark.table("lakehouse_silver.dim_plots")
    veg = spark.table("lakehouse_silver.plot_veg_index_daily")
    weather_daily = spark.table("lakehouse_silver.plot_weather_daily")
    events = spark.table("lakehouse_silver.plot_events")

    map_daily = (
        veg.join(plots, "plot_id", "left")
        .select(
            veg["date"],
            veg["plot_id"],
            plots["plot_name"],
            plots["compartment_id"],
            plots["area_ha"],
            plots["geom_wkt"],
            plots["centroid_lat"],
            plots["centroid_lon"],
            veg["ndvi_mean"],
            veg["evi_mean"],
            veg["ndvi_p10"],
            veg["ndvi_p90"],
            veg["cloud_cover"],
            veg["quality_flag"],
            current_timestamp().alias("updated_ts"),
        )
    )
    map_daily.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.map_plot_index_daily")

    map_events = events.select(
        "event_date",
        "event_ts",
        col("plot_id"),
        "event_type",
        "severity",
        "title",
        "detail",
        "lat",
        "lon",
        "source_type",
        "source_id",
    )
    map_events.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.map_events")

    anomaly_daily = (
        spark.table("lakehouse_silver.sensor_anomalies")
        .groupBy(col("plot_id"), col("event_date").alias("date"))
        .agg(spark_sum(lit(1)).alias("sensor_anomaly_cnt"))
    )
    report_daily = (
        spark.table("lakehouse_silver.staff_notes_clean")
        .groupBy(col("plot_id"), col("note_date").alias("date"))
        .agg(spark_sum(lit(1)).alias("staff_report_cnt"))
    )

    health = (
        map_daily.select("date", "plot_id", "ndvi_mean")
        .join(weather_daily.select("date", "plot_id", "temp_avg_c", "humidity_avg_pct", "rainfall_sum_mm"), ["date", "plot_id"], "left")
        .join(anomaly_daily, ["date", "plot_id"], "left")
        .join(report_daily, ["date", "plot_id"], "left")
        .fillna({"sensor_anomaly_cnt": 0, "staff_report_cnt": 0, "temp_avg_c": 28.0, "humidity_avg_pct": 70.0, "rainfall_sum_mm": 0.0})
        .withColumn("ndvi_slope_7d", lit(0.0))
        .withColumn("ndvi_slope_30d", lit(0.0))
        .withColumn("fire_risk_score", spark_round(col("temp_avg_c") * 1.9 + (100 - col("humidity_avg_pct")) * 0.7, 2))
        .withColumn("water_stress_score", spark_round(100 - col("rainfall_sum_mm") * 1.2, 2))
        .withColumn("vegetation_density_score", spark_round(col("ndvi_mean") * 100, 2))
        .withColumn(
            "fhi_score",
            spark_round(
                col("ndvi_mean") * 60
                + (100 - col("fire_risk_score")) * 0.2
                + (100 - col("water_stress_score")) * 0.2
                - col("sensor_anomaly_cnt") * 2
                - col("staff_report_cnt") * 1.5,
                2,
            ),
        )
        .withColumn(
            "fhi_status",
            when(col("fhi_score") >= 70, lit("good")).when(col("fhi_score") >= 55, lit("warn")).otherwise(lit("bad")),
        )
        .withColumn("updated_ts", current_timestamp())
        .select(
            "date",
            "plot_id",
            "ndvi_mean",
            "ndvi_slope_7d",
            "ndvi_slope_30d",
            "sensor_anomaly_cnt",
            "staff_report_cnt",
            "fire_risk_score",
            "water_stress_score",
            "vegetation_density_score",
            "fhi_score",
            "fhi_status",
            "updated_ts",
        )
    )
    health.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.forest_health_daily")

    drilldown = (
        map_daily.select("date", "plot_id", "ndvi_mean", "evi_mean")
        .join(weather_daily.select("date", "plot_id", "temp_avg_c", "humidity_avg_pct", "rainfall_sum_mm"), ["date", "plot_id"], "left")
        .fillna({"temp_avg_c": 28.0, "humidity_avg_pct": 70.0, "rainfall_sum_mm": 0.0})
        .withColumn("sensor_summary", lit("{}"))
        .withColumn("anomalies", lit("[]"))
        .withColumn("notes", lit("[]"))
        .withColumn("photos", lit("[]"))
        .withColumn("updated_ts", current_timestamp())
    )
    drilldown.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.plot_daily_drilldown")

    features = (
        health.join(weather_daily.select("date", "plot_id", "rainfall_sum_mm", "temp_avg_c"), ["date", "plot_id"], "left")
        .fillna({"rainfall_sum_mm": 0.0, "temp_avg_c": 28.0})
        .withColumn("rainfall_sum_7d", col("rainfall_sum_mm"))
        .withColumn("rainfall_sum_30d", col("rainfall_sum_mm") * 2)
        .withColumn("temp_avg_7d", col("temp_avg_c"))
        .withColumn("temp_avg_30d", col("temp_avg_c"))
        .withColumn("anomaly_count_7d", col("sensor_anomaly_cnt"))
        .withColumn("report_count_7d", col("staff_report_cnt"))
        .withColumn("keyword_disease_7d", lit(0).cast("bigint"))
        .withColumn("keyword_drought_7d", lit(0).cast("bigint"))
        .withColumn("keyword_pest_7d", lit(0).cast("bigint"))
        .withColumn("keyword_fire_7d", lit(0).cast("bigint"))
        .withColumn("fire_alert_label", when(col("fire_risk_score") >= 70, lit(1)).otherwise(lit(0)).cast("bigint"))
        .withColumn("updated_ts", current_timestamp())
        .select(
            "plot_id",
            "date",
            "ndvi_mean",
            "ndvi_slope_7d",
            "ndvi_slope_30d",
            "rainfall_sum_7d",
            "rainfall_sum_30d",
            "temp_avg_7d",
            "temp_avg_30d",
            "anomaly_count_7d",
            "report_count_7d",
            "keyword_disease_7d",
            "keyword_drought_7d",
            "keyword_pest_7d",
            "keyword_fire_7d",
            "fire_alert_label",
            "updated_ts",
        )
    )
    features.write.format("delta").mode("overwrite").saveAsTable("lakehouse_gold.features_plot_daily")


def upsert_dq_run(spark: SparkSession, run_id: str, status: str, summary: dict) -> None:
    payload = [(run_id, "bronze_silver_gold_transform", datetime.now(timezone.utc), status, json.dumps(summary, ensure_ascii=False))]
    df = spark.createDataFrame(payload, ["run_id", "dataset_name", "run_ts", "status", "summary_json"])
    df.write.format("delta").mode("append").saveAsTable("lakehouse_gold.data_quality_runs")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Bronze->Silver->Gold transforms")
    parser.add_argument("--run-id", default=f"transform-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}")
    args = parser.parse_args()

    spark = build_spark("lakehouse_transform_runner")

    try:
        ensure_dim_plots(spark)
        transform_sensor_to_silver(spark)
        transform_weather_to_silver(spark)
        transform_satellite_to_silver(spark)
        transform_notes_images_to_silver(spark)
        transform_anomalies_and_events(spark)
        transform_runtime_status(spark)
        build_gold(spark)

        summary = {
            "dim_plots": spark.table("lakehouse_silver.dim_plots").count(),
            "sensor_readings": spark.table("lakehouse_silver.sensor_readings").count(),
            "weather_rows": spark.table("lakehouse_silver.weather_hourly").count(),
            "gold_map_rows": spark.table("lakehouse_gold.map_plot_index_daily").count(),
            "gold_feature_rows": spark.table("lakehouse_gold.features_plot_daily").count(),
        }
        upsert_dq_run(spark, args.run_id, "pass", summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except Exception as exc:
        upsert_dq_run(spark, args.run_id, "fail", {"error": str(exc)})
        raise
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
