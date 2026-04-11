import argparse
import json
import sqlite3
from pathlib import Path

import pandas as pd
try:
    from pyhive import hive
except Exception:
    hive = None


APP_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = APP_DIR / "data" / "forest_demo.db"
SCHEMA_PATH = APP_DIR / "sql" / "demo_schema.sql"


FEATURE_CATALOG_ROWS = [
    {
        "feature_name": "ndvi_mean",
        "feature_group": "vegetation",
        "dtype": "REAL",
        "grain": "zone-day",
        "freshness": "daily",
        "source_table": "feature_values",
        "source_column": "ndvi_mean",
        "description": "Daily NDVI mean per plot",
        "sample_value": "0.65",
        "serving_ready": 1,
        "downstream_use": "Forest health trend",
    },
    {
        "feature_name": "ndvi_slope_7d",
        "feature_group": "trend",
        "dtype": "REAL",
        "grain": "zone-day",
        "freshness": "daily",
        "source_table": "feature_values",
        "source_column": "ndvi_slope_7d",
        "description": "7-day NDVI slope",
        "sample_value": "0.01",
        "serving_ready": 1,
        "downstream_use": "Early stress detection",
    },
    {
        "feature_name": "rainfall_sum_7d",
        "feature_group": "weather",
        "dtype": "REAL",
        "grain": "zone-day",
        "freshness": "daily",
        "source_table": "feature_values",
        "source_column": "rainfall_sum_7d",
        "description": "7-day rainfall accumulation",
        "sample_value": "12.3",
        "serving_ready": 1,
        "downstream_use": "Water stress context",
    },
    {
        "feature_name": "temp_avg_7d",
        "feature_group": "weather",
        "dtype": "REAL",
        "grain": "zone-day",
        "freshness": "daily",
        "source_table": "feature_values",
        "source_column": "temp_avg_7d",
        "description": "7-day average temperature",
        "sample_value": "29.1",
        "serving_ready": 1,
        "downstream_use": "Heat risk context",
    },
    {
        "feature_name": "anomaly_count_7d",
        "feature_group": "operations",
        "dtype": "INTEGER",
        "grain": "zone-day",
        "freshness": "daily",
        "source_table": "feature_values",
        "source_column": "anomaly_count_7d",
        "description": "7-day anomaly count",
        "sample_value": "2",
        "serving_ready": 1,
        "downstream_use": "Operations prioritization",
    },
]


def run_query(cursor, sql: str) -> pd.DataFrame:
    cursor.execute(sql)
    rows = cursor.fetchall()
    cols = [d[0] for d in cursor.description]
    return pd.DataFrame(rows, columns=cols)


def sync(db_path: Path, host: str, port: int, username: str, database: str, auth: str) -> None:
    if hive is None:
        raise RuntimeError("pyhive is not installed. Install app requirements before running bridge sync.")

    conn = hive.Connection(host=host, port=port, username=username, database=database, auth=auth)
    cur = conn.cursor()

    for stmt in [
        "SET spark.databricks.delta.stats.skipping=false",
        "SET spark.sql.cbo.enabled=false",
        "SET spark.sql.optimizer.dynamicPartitionPruning.enabled=false",
    ]:
        try:
            cur.execute(stmt)
        except Exception:
            pass

    zones_df = run_query(
        cur,
        """
        SELECT
          p.plot_id AS zone_id,
          p.plot_name AS zone_name,
          p.compartment_id,
          'acacia_plot' AS zone_type,
          p.area_ha,
          CAST(SUBSTRING(p.plot_id, 2) AS INT) / 5 + 1 AS grid_row,
          PMOD(CAST(SUBSTRING(p.plot_id, 2) AS INT) - 1, 5) + 1 AS grid_col,
          p.centroid_lat,
          p.centroid_lon AS centroid_lng,
          120.0 AS elevation_m,
          7.0 AS slope_deg,
          'Acacia mangium' AS dominant_species,
          'healthy' AS risk_level,
          CONCAT(p.plot_id, '_S1') AS sensor_id,
          p.geom_wkt,
          CONCAT(
            '[[',
            CAST(p.centroid_lon - 0.00005 AS STRING), ',', CAST(p.centroid_lat + 0.00005 AS STRING), '],',
            '[', CAST(p.centroid_lon + 0.00005 AS STRING), ',', CAST(p.centroid_lat + 0.00005 AS STRING), '],',
            '[', CAST(p.centroid_lon + 0.00005 AS STRING), ',', CAST(p.centroid_lat - 0.00005 AS STRING), '],',
            '[', CAST(p.centroid_lon - 0.00005 AS STRING), ',', CAST(p.centroid_lat - 0.00005 AS STRING), '],',
            '[', CAST(p.centroid_lon - 0.00005 AS STRING), ',', CAST(p.centroid_lat + 0.00005 AS STRING), ']]'
          ) AS polygon_json
        FROM lakehouse_silver.dim_plots p
        """,
    )

    snapshots_df = run_query(
        cur,
        """
        SELECT
          CAST(m.date AS STRING) AS snapshot_date,
          m.plot_id AS zone_id,
          COALESCE(h.fhi_score, 70.0) AS health_score,
          COALESCE(h.fire_risk_score, 40.0) AS fire_risk_score,
          COALESCE(h.water_stress_score, 35.0) AS water_stress_score,
          COALESCE(h.vegetation_density_score, m.ndvi_mean * 100) AS vegetation_density_score,
          COALESCE(d.rainfall_sum_mm, 0.0) AS soil_moisture_pct,
          COALESCE(d.temp_avg_c, 28.0) AS air_temp_c,
          COALESCE(d.humidity_avg_pct, 70.0) AS humidity_pct,
          COALESCE(d.rainfall_sum_mm, 0.0) AS rainfall_mm,
          m.ndvi_mean,
          m.evi_mean,
          COALESCE(h.sensor_anomaly_cnt, 0) AS anomaly_count,
          m.quality_flag,
          CASE
            WHEN COALESCE(h.fhi_status, 'good') = 'bad' THEN 'critical'
            WHEN COALESCE(h.fhi_status, 'good') = 'warn' THEN 'warning'
            ELSE 'healthy'
          END AS status,
          CAST(m.updated_ts AS STRING) AS updated_at
        FROM lakehouse_gold.map_plot_index_daily m
        LEFT JOIN lakehouse_gold.forest_health_daily h
          ON h.plot_id = m.plot_id AND h.date = m.date
        LEFT JOIN lakehouse_gold.plot_daily_drilldown d
          ON d.plot_id = m.plot_id AND d.date = m.date
        """,
    )

    summary_df = run_query(
        cur,
        """
        SELECT
          CAST(s.snapshot_date AS STRING) AS summary_date,
          'Quang Nam 1ha AOI' AS forest_name,
          AVG(s.health_score) AS overall_health_score,
          SUM(CASE WHEN s.status = 'critical' THEN 1 ELSE 0 END) AS critical_zone_count,
          SUM(CASE WHEN s.status = 'warning' THEN 1 ELSE 0 END) AS warning_zone_count,
          SUM(CASE WHEN s.status = 'healthy' THEN 1 ELSE 0 END) AS healthy_zone_count,
          75 AS active_sensor_count,
          0 AS stale_sensor_count,
          AVG(s.soil_moisture_pct) AS avg_soil_moisture_pct,
          AVG(s.air_temp_c) AS avg_air_temp_c,
          AVG(s.humidity_pct) AS avg_humidity_pct,
          AVG(s.ndvi_mean) AS avg_ndvi,
          AVG(s.fire_risk_score) AS avg_fire_risk_score,
          AVG(s.rainfall_mm) AS avg_rainfall_mm,
          SUM(CASE WHEN s.fire_risk_score >= 70 THEN 1 ELSE 0 END) AS fire_alert_zone_count,
          MAX(s.updated_at) AS updated_at
        FROM (
          SELECT
            CAST(m.date AS STRING) AS snapshot_date,
            m.plot_id,
            COALESCE(h.fhi_score, 70.0) AS health_score,
            COALESCE(h.fire_risk_score, 40.0) AS fire_risk_score,
            COALESCE(d.rainfall_sum_mm, 0.0) AS soil_moisture_pct,
            COALESCE(d.temp_avg_c, 28.0) AS air_temp_c,
            COALESCE(d.humidity_avg_pct, 70.0) AS humidity_pct,
            COALESCE(d.rainfall_sum_mm, 0.0) AS rainfall_mm,
            m.ndvi_mean,
            CASE
              WHEN COALESCE(h.fhi_status, 'good') = 'bad' THEN 'critical'
              WHEN COALESCE(h.fhi_status, 'good') = 'warn' THEN 'warning'
              ELSE 'healthy'
            END AS status,
            CAST(m.updated_ts AS STRING) AS updated_at
          FROM lakehouse_gold.map_plot_index_daily m
          LEFT JOIN lakehouse_gold.forest_health_daily h
            ON h.plot_id = m.plot_id AND h.date = m.date
          LEFT JOIN lakehouse_gold.plot_daily_drilldown d
            ON d.plot_id = m.plot_id AND d.date = m.date
        ) s
        GROUP BY s.snapshot_date
        """,
    )

    sensor_df = run_query(
        cur,
        """
        SELECT
          CAST(sr.event_ts AS STRING) AS recorded_at,
          sr.device_id AS sensor_id,
          sr.plot_id AS zone_id,
          MAX(CASE WHEN sr.sensor_type = 'soil_moisture_pct' THEN sr.value END) AS soil_moisture_pct,
          MAX(CASE WHEN sr.sensor_type = 'temperature_c' THEN sr.value END) AS air_temp_c,
          MAX(CASE WHEN sr.sensor_type = 'humidity_pct' THEN sr.value END) AS humidity_pct,
          MAX(CASE WHEN sr.sensor_type = 'temperature_c' THEN sr.value + 1.5 END) AS canopy_temp_c,
          0.0 AS rainfall_mm,
          0.6 AS ndvi,
          90.0 AS battery_pct,
          80.0 AS signal_strength,
          MAX(CASE WHEN sr.sensor_type = 'temperature_c' THEN sr.value END) AS fire_risk_score,
          0 AS anomaly_flag,
          5 AS freshness_minutes
        FROM lakehouse_silver.sensor_readings sr
        GROUP BY sr.event_ts, sr.device_id, sr.plot_id
        """,
    )

    events_df = run_query(
        cur,
        """
        SELECT
          me.source_id AS event_id,
          CAST(me.event_date AS STRING) AS event_date,
          CAST(me.event_ts AS STRING) AS event_ts,
          me.plot_id AS zone_id,
          me.event_type,
          me.severity,
          me.title,
          me.detail,
          me.source_type,
          me.source_id,
          me.lat,
          me.lon
        FROM lakehouse_gold.map_events me
        """,
    )

    features_df = run_query(
        cur,
        """
        SELECT
          f.plot_id AS zone_id,
          CAST(f.date AS STRING) AS date,
          f.ndvi_mean,
          f.ndvi_slope_7d,
          f.ndvi_slope_30d,
          f.rainfall_sum_7d,
          f.rainfall_sum_30d,
          f.temp_avg_7d,
          f.temp_avg_30d,
          f.anomaly_count_7d,
          f.report_count_7d,
          f.keyword_disease_7d,
          f.keyword_drought_7d,
          f.keyword_pest_7d,
          f.keyword_fire_7d,
          f.fire_alert_label,
          CAST(f.updated_ts AS STRING) AS updated_at
        FROM lakehouse_gold.features_plot_daily f
        """,
    )

    runtime_df = run_query(
        cur,
        """
        SELECT
          CAST(status_ts AS STRING) AS status_ts,
          component,
          state,
          throughput_per_min,
          lag_seconds,
          CAST(last_event_ts AS STRING) AS last_event_ts,
          error_count,
          details_json
        FROM lakehouse_gold.ingestion_runtime_status
        """,
    )

    try:
        cur.close()
    except Exception:
        pass

    try:
        conn.close()
    except Exception as exc:
        print(f"Warning: failed to close Thrift session cleanly: {exc}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as sqlite_conn:
        sqlite_conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

        if not zones_df.empty:
            zones_df.to_sql("zones", sqlite_conn, if_exists="append", index=False)
        if not snapshots_df.empty:
            snapshots_df.to_sql("zone_daily_snapshots", sqlite_conn, if_exists="append", index=False)
        if not summary_df.empty:
            summary_df.to_sql("forest_daily_summary", sqlite_conn, if_exists="append", index=False)
        if not sensor_df.empty:
            sensor_df.to_sql("sensor_readings", sqlite_conn, if_exists="append", index=False)
        if not events_df.empty:
            events_df.to_sql("zone_events", sqlite_conn, if_exists="append", index=False)
        if not features_df.empty:
            features_df.to_sql("feature_values", sqlite_conn, if_exists="append", index=False)
        if not runtime_df.empty:
            runtime_df.to_sql("ingestion_runtime_status", sqlite_conn, if_exists="append", index=False)

        pd.DataFrame(FEATURE_CATALOG_ROWS).to_sql("feature_catalog", sqlite_conn, if_exists="append", index=False)
        sqlite_conn.commit()

    print(f"Synced lakehouse gold into SQLite at {db_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bridge lakehouse gold tables to local SQLite serving cache")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=9110)
    parser.add_argument("--username", default="spark")
    parser.add_argument("--database", default="default")
    parser.add_argument("--auth", default="NONE")
    args = parser.parse_args()

    sync(args.db, args.host, args.port, args.username, args.database, args.auth)


if __name__ == "__main__":
    main()
