import argparse
import json
from datetime import datetime, timezone

from pyspark.sql import SparkSession
from pyspark.sql.functions import col, countDistinct, max as spark_max, min as spark_min


def build_spark(app_name: str) -> SparkSession:
    return SparkSession.builder.appName(app_name).enableHiveSupport().getOrCreate()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run quality checks and persist to lakehouse_gold.data_quality_runs")
    parser.add_argument("--run-id", default=f"dq-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}")
    args = parser.parse_args()

    spark = build_spark("lakehouse_quality_checks")

    results: dict[str, object] = {}
    status = "pass"

    try:
        plots = spark.table("lakehouse_silver.dim_plots")
        sensors = spark.table("lakehouse_silver.sensor_readings")
        map_daily = spark.table("lakehouse_gold.map_plot_index_daily")
        features = spark.table("lakehouse_gold.features_plot_daily")
        runtime = spark.table("lakehouse_gold.ingestion_runtime_status")

        results["plot_count"] = plots.count()
        results["distinct_sensor_count"] = sensors.select(countDistinct("device_id").alias("c")).collect()[0]["c"]
        bounds_map = map_daily.select(spark_min("date").alias("min_date"), spark_max("date").alias("max_date")).collect()[0]
        bounds_feature = features.select(spark_min("date").alias("min_date"), spark_max("date").alias("max_date")).collect()[0]
        results["map_date_min"] = str(bounds_map["min_date"]) if bounds_map["min_date"] is not None else None
        results["map_date_max"] = str(bounds_map["max_date"]) if bounds_map["max_date"] is not None else None
        results["feature_date_min"] = str(bounds_feature["min_date"]) if bounds_feature["min_date"] is not None else None
        results["feature_date_max"] = str(bounds_feature["max_date"]) if bounds_feature["max_date"] is not None else None
        results["runtime_components"] = runtime.count()

        if results["plot_count"] != 25:
            status = "fail"
            results["error_plot_count"] = "expected 25"

        if results["distinct_sensor_count"] != 75:
            status = "fail"
            results["error_sensor_count"] = "expected 75"

        if map_daily.count() == 0 or features.count() == 0:
            status = "fail"
            results["error_empty_gold"] = True

    except Exception as exc:
        status = "fail"
        results["error"] = str(exc)

    finally:
        run_df = spark.createDataFrame(
            [
                (
                    args.run_id,
                    "lakehouse_quality_checks",
                    datetime.now(timezone.utc),
                    status,
                    json.dumps(results, ensure_ascii=False),
                )
            ],
            ["run_id", "dataset_name", "run_ts", "status", "summary_json"],
        )
        run_df.write.format("delta").mode("append").saveAsTable("lakehouse_gold.data_quality_runs")
        spark.stop()

    print(json.dumps({"status": status, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
