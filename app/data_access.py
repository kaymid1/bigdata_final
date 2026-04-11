import json
import sqlite3
from pathlib import Path

import pandas as pd


ALLOWED_FEATURE_SOURCES = {
    "sensor_readings": {
        "soil_moisture_pct",
        "air_temp_c",
        "humidity_pct",
        "canopy_temp_c",
        "rainfall_mm",
        "ndvi",
        "fire_risk_score",
    },
    "zone_daily_snapshots": {
        "health_score",
        "fire_risk_score",
        "water_stress_score",
        "vegetation_density_score",
        "ndvi_mean",
        "evi_mean",
    },
    "feature_values": {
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
    },
}


class ForestDemoRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = str(Path(db_path))

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _query(self, sql: str, params: tuple | list | None = None) -> pd.DataFrame:
        with self._connect() as conn:
            return pd.read_sql_query(sql, conn, params=params or ())

    def get_available_dates(self) -> list[str]:
        df = self._query(
            """
            SELECT DISTINCT snapshot_date
            FROM zone_daily_snapshots
            ORDER BY snapshot_date
            """
        )
        return df["snapshot_date"].tolist()

    def get_zones(self) -> pd.DataFrame:
        return self._query(
            """
            SELECT zone_id, zone_name, risk_level
            FROM zones
            ORDER BY zone_id
            """
        )

    def get_latest_overview(self) -> pd.DataFrame:
        return self._query(
            """
            SELECT *
            FROM forest_daily_summary
            ORDER BY summary_date DESC
            LIMIT 1
            """
        )

    def get_forest_daily_trend(self, days: int = 14) -> pd.DataFrame:
        return self._query(
            """
            SELECT *
            FROM forest_daily_summary
            ORDER BY summary_date DESC
            LIMIT ?
            """,
            (days,),
        ).sort_values("summary_date")

    def get_map_snapshot(self, snapshot_date: str) -> pd.DataFrame:
        df = self._query(
            """
            WITH latest_events AS (
                SELECT
                    zone_id,
                    title AS latest_event_title,
                    ROW_NUMBER() OVER (
                        PARTITION BY zone_id
                        ORDER BY event_ts DESC
                    ) AS rn
                FROM zone_events
                WHERE event_date <= ?
            )
            SELECT
                z.zone_id,
                z.zone_name,
                z.centroid_lat,
                z.centroid_lng,
                z.sensor_id,
                z.polygon_json,
                s.health_score,
                s.status,
                s.ndvi_mean,
                s.evi_mean,
                s.soil_moisture_pct,
                s.fire_risk_score,
                COALESCE(le.latest_event_title, 'No active alert') AS latest_event_title
            FROM zones z
            JOIN zone_daily_snapshots s
                ON s.zone_id = z.zone_id
            LEFT JOIN latest_events le
                ON le.zone_id = z.zone_id
               AND le.rn = 1
            WHERE s.snapshot_date = ?
            ORDER BY z.zone_id
            """,
            (snapshot_date, snapshot_date),
        )
        if df.empty:
            return df
        df["polygon"] = df["polygon_json"].apply(json.loads)
        df["status_label"] = df["status"].map(
            {
                "healthy": "Healthy",
                "warning": "Watch",
                "critical": "Critical",
            }
        )
        df["fill_color"] = df["status"].map(
            {
                "healthy": [70, 159, 87, 170],
                "warning": [241, 179, 63, 185],
                "critical": [216, 78, 64, 205],
            }
        )
        return df

    def get_zone_snapshot(self, zone_id: str, snapshot_date: str) -> pd.DataFrame:
        return self._query(
            """
            SELECT
                z.zone_id,
                z.zone_name,
                z.sensor_id,
                s.snapshot_date,
                s.health_score,
                s.fire_risk_score,
                s.water_stress_score,
                s.vegetation_density_score,
                s.soil_moisture_pct,
                s.air_temp_c,
                s.humidity_pct,
                s.rainfall_mm,
                s.ndvi_mean,
                s.evi_mean,
                s.anomaly_count,
                s.status
            FROM zone_daily_snapshots s
            JOIN zones z
                ON z.zone_id = s.zone_id
            WHERE s.zone_id = ?
              AND s.snapshot_date = ?
            """,
            (zone_id, snapshot_date),
        )

    def get_zone_daily_trend(self, zone_id: str, days: int = 14) -> pd.DataFrame:
        return self._query(
            """
            SELECT
                snapshot_date,
                health_score,
                fire_risk_score,
                water_stress_score,
                soil_moisture_pct,
                ndvi_mean
            FROM zone_daily_snapshots
            WHERE zone_id = ?
            ORDER BY snapshot_date DESC
            LIMIT ?
            """,
            (zone_id, days),
        ).sort_values("snapshot_date")

    def get_map_events(
        self,
        snapshot_date: str,
        zone_id: str | None = None,
    ) -> pd.DataFrame:
        params: list = [snapshot_date]
        sql = """
            SELECT
                e.event_id,
                e.zone_id,
                z.zone_name,
                e.event_date,
                e.event_ts,
                e.event_type,
                e.severity,
                e.title,
                e.detail,
                e.lat,
                e.lon
            FROM zone_events e
            JOIN zones z
                ON z.zone_id = e.zone_id
            WHERE e.event_date = ?
        """
        if zone_id:
            sql += " AND e.zone_id = ?"
            params.append(zone_id)
        sql += " ORDER BY e.event_ts DESC"
        df = self._query(sql, tuple(params))
        if df.empty:
            return df
        df["event_color"] = df["severity"].map(
            {
                "high": [242, 92, 84, 235],
                "medium": [243, 172, 61, 220],
                "low": [91, 194, 140, 215],
            }
        )
        return df

    def get_zone_latest_sensor(self, zone_id: str) -> pd.DataFrame:
        return self._query(
            """
            SELECT
                zone_id,
                sensor_id,
                recorded_at,
                freshness_minutes,
                battery_pct,
                signal_strength
            FROM sensor_readings
            WHERE zone_id = ?
            ORDER BY recorded_at DESC
            LIMIT 1
            """,
            (zone_id,),
        )

    def get_zone_realtime(self, zone_id: str, hours: int = 48) -> pd.DataFrame:
        return self._query(
            """
            SELECT
                recorded_at,
                soil_moisture_pct,
                air_temp_c,
                humidity_pct,
                fire_risk_score,
                battery_pct,
                signal_strength
            FROM sensor_readings
            WHERE zone_id = ?
            ORDER BY recorded_at DESC
            LIMIT ?
            """,
            (zone_id, hours),
        ).sort_values("recorded_at")

    def get_sensor_freshness(self) -> pd.DataFrame:
        return self._query(
            """
            WITH latest_readings AS (
                SELECT
                    sr.zone_id,
                    sr.sensor_id,
                    sr.recorded_at AS latest_recorded_at,
                    sr.freshness_minutes,
                    sr.battery_pct,
                    sr.signal_strength,
                    ROW_NUMBER() OVER (
                        PARTITION BY sr.zone_id
                        ORDER BY sr.recorded_at DESC
                    ) AS rn
                FROM sensor_readings sr
            )
            SELECT
                z.zone_id,
                z.zone_name,
                lr.sensor_id,
                lr.latest_recorded_at,
                lr.freshness_minutes,
                ROUND(lr.battery_pct, 1) AS battery_pct,
                ROUND(lr.signal_strength, 1) AS signal_strength,
                CASE
                    WHEN lr.freshness_minutes <= 90 THEN 'fresh'
                    WHEN lr.freshness_minutes <= 180 THEN 'watch'
                    ELSE 'stale'
                END AS state
            FROM latest_readings lr
            JOIN zones z
                ON z.zone_id = lr.zone_id
            WHERE lr.rn = 1
            ORDER BY lr.freshness_minutes DESC
            """
        )

    def get_zone_ranking(self) -> pd.DataFrame:
        latest_date = self.get_available_dates()[-1]
        df = self._query(
            """
            SELECT
                z.zone_name,
                s.health_score,
                s.fire_risk_score,
                s.status
            FROM zone_daily_snapshots s
            JOIN zones z
                ON z.zone_id = s.zone_id
            WHERE s.snapshot_date = ?
            ORDER BY s.health_score ASC
            """,
            (latest_date,),
        )
        df["status_label"] = df["status"].map(
            {
                "healthy": "Healthy",
                "warning": "Watch",
                "critical": "Critical",
            }
        )
        return df

    def get_recent_alerts(self, days: int = 4) -> pd.DataFrame:
        return self._query(
            """
            WITH latest_snapshot AS (
                SELECT MAX(summary_date) AS latest_date
                FROM forest_daily_summary
            )
            SELECT
                e.event_ts,
                z.zone_name,
                e.event_type,
                e.severity,
                e.title
            FROM zone_events e
            JOIN zones z
                ON z.zone_id = e.zone_id
            CROSS JOIN latest_snapshot ls
            WHERE e.event_date >= date(ls.latest_date, ?)
            ORDER BY e.event_ts DESC
            """,
            (f"-{days} day",),
        )

    def get_feature_catalog(
        self,
        search_term: str = "",
        feature_group: str = "All",
        serving_ready_only: bool = False,
    ) -> pd.DataFrame:
        sql = """
            SELECT
                feature_name,
                feature_group,
                dtype,
                grain,
                freshness,
                source_table,
                source_column,
                description,
                sample_value,
                CASE WHEN serving_ready = 1 THEN 'Yes' ELSE 'No' END AS serving_ready,
                downstream_use
            FROM feature_catalog
            WHERE 1 = 1
        """
        params: list = []
        if search_term:
            sql += """
                AND (
                    lower(feature_name) LIKE ?
                    OR lower(description) LIKE ?
                    OR lower(source_table) LIKE ?
                )
            """
            pattern = f"%{search_term.lower()}%"
            params.extend([pattern, pattern, pattern])
        if feature_group != "All":
            sql += " AND feature_group = ?"
            params.append(feature_group)
        if serving_ready_only:
            sql += " AND serving_ready = 1"
        sql += " ORDER BY feature_group, feature_name"
        return self._query(sql, tuple(params))

    def get_feature_detail(self, feature_name: str) -> pd.DataFrame:
        return self._query(
            """
            SELECT
                feature_name,
                feature_group,
                dtype,
                grain,
                freshness,
                source_table,
                source_column,
                description,
                sample_value,
                CASE WHEN serving_ready = 1 THEN 'Yes' ELSE 'No' END AS serving_ready,
                downstream_use
            FROM feature_catalog
            WHERE feature_name = ?
            """,
            (feature_name,),
        )

    def get_feature_samples(self, feature_name: str, zone_id: str, limit: int = 12) -> pd.DataFrame:
        meta = self.get_feature_detail(feature_name)
        if meta.empty:
            return pd.DataFrame()
        detail = meta.iloc[0]
        source_table = detail["source_table"]
        source_column = detail["source_column"]
        if source_table not in ALLOWED_FEATURE_SOURCES:
            return pd.DataFrame()
        if source_column not in ALLOWED_FEATURE_SOURCES[source_table]:
            return pd.DataFrame()
        if source_table == "sensor_readings":
            sql = f"""
                SELECT
                    recorded_at AS captured_at,
                    ROUND({source_column}, 3) AS value
                FROM sensor_readings
                WHERE zone_id = ?
                ORDER BY recorded_at DESC
                LIMIT ?
            """
        elif source_table == "zone_daily_snapshots":
            sql = f"""
                SELECT
                    snapshot_date AS captured_at,
                    ROUND({source_column}, 3) AS value
                FROM zone_daily_snapshots
                WHERE zone_id = ?
                ORDER BY snapshot_date DESC
                LIMIT ?
            """
        else:
            sql = f"""
                SELECT
                    date AS captured_at,
                    ROUND({source_column}, 3) AS value
                FROM {source_table}
                WHERE zone_id = ?
                ORDER BY date DESC
                LIMIT ?
            """
        return self._query(sql, (zone_id, limit)).sort_values("captured_at")

    def get_schema_tables(self) -> list[str]:
        df = self._query(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
        return df["name"].tolist()

    def get_table_schema(self, table_name: str) -> pd.DataFrame:
        if table_name not in set(self.get_schema_tables()):
            return pd.DataFrame()
        return self._query(
            f"PRAGMA table_info({table_name})"
        ).rename(
            columns={
                "name": "column_name",
                "type": "data_type",
                "notnull": "not_null",
                "dflt_value": "default_value",
                "pk": "primary_key",
            }
        )

    def get_data_counts(self) -> pd.DataFrame:
        try:
            return self._query(
                """
                SELECT
                  (SELECT COUNT(*) FROM zones) AS zone_count,
                  (SELECT COUNT(*) FROM zone_daily_snapshots) AS snapshot_count,
                  (SELECT COUNT(*) FROM sensor_readings) AS sensor_count,
                  (SELECT COUNT(*) FROM zone_events) AS event_count,
                  (SELECT COUNT(*) FROM feature_values) AS feature_count
                """
            )
        except Exception:
            return pd.DataFrame(
                [
                    {
                        "zone_count": 0,
                        "snapshot_count": 0,
                        "sensor_count": 0,
                        "event_count": 0,
                        "feature_count": 0,
                    }
                ]
            )

    def get_ingestion_runtime_status(self) -> pd.DataFrame:
        try:
            return self._query(
                """
                SELECT
                  status_ts,
                  component,
                  state,
                  throughput_per_min,
                  lag_seconds,
                  last_event_ts,
                  error_count,
                  details_json
                FROM ingestion_runtime_status
                ORDER BY status_ts DESC
                LIMIT 50
                """
            )
        except Exception:
            return pd.DataFrame()
