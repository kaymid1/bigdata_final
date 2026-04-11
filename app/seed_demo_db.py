import argparse
import json
import math
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd


APP_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = APP_DIR / "data" / "forest_demo.db"
SCHEMA_PATH = APP_DIR / "sql" / "demo_schema.sql"
FOREST_NAME = "Quang Nam Acacia Block / Bac Tra My"
GRID_ROWS = 3
GRID_COLS = 4
TOTAL_AREA_HA = 1.0


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def make_polygon(row: int, col: int, center_lat: float, center_lng: float) -> tuple[list[list[float]], str]:
    lat_span = 0.0009
    lng_span = 0.00106
    lat_step = lat_span / GRID_ROWS
    lng_step = lng_span / GRID_COLS
    north_edge = center_lat + (lat_span / 2)
    west_edge = center_lng - (lng_span / 2)

    north = north_edge - row * lat_step
    south = north_edge - (row + 1) * lat_step
    west = west_edge + col * lng_step
    east = west_edge + (col + 1) * lng_step

    polygon = [
        [west, north],
        [east, north],
        [east, south],
        [west, south],
        [west, north],
    ]
    wkt = (
        "POLYGON(("
        + ", ".join(f"{point[0]:.7f} {point[1]:.7f}" for point in polygon)
        + "))"
    )
    return polygon, wkt


def build_zones() -> pd.DataFrame:
    center_lat = 15.1876
    center_lng = 108.1189
    zone_rows = []
    zone_names = [
        "Canopy North-West",
        "Creek North",
        "Dry Ridge North",
        "East Firebreak",
        "Shade West",
        "Core Plantation",
        "Mid-Slope Dry Belt",
        "Watchtower East",
        "Runoff Hollow",
        "Nursery Buffer",
        "South Moist Patch",
        "South Access Edge",
    ]
    risk_by_zone = {
        "Z03": "watch",
        "Z04": "critical",
        "Z07": "watch",
        "Z08": "critical",
        "Z12": "critical",
    }

    zone_index = 0
    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            zone_index += 1
            zone_id = f"Z{zone_index:02d}"
            polygon, geom_wkt = make_polygon(row, col, center_lat, center_lng)
            centroid_lng = sum(point[0] for point in polygon[:-1]) / 4
            centroid_lat = sum(point[1] for point in polygon[:-1]) / 4
            zone_rows.append(
                {
                    "zone_id": zone_id,
                    "zone_name": zone_names[zone_index - 1],
                    "compartment_id": f"QNM-BTM-C{row + 1}",
                    "zone_type": "acacia_plot",
                    "area_ha": round(TOTAL_AREA_HA / (GRID_ROWS * GRID_COLS), 4),
                    "grid_row": row + 1,
                    "grid_col": col + 1,
                    "centroid_lat": round(centroid_lat, 7),
                    "centroid_lng": round(centroid_lng, 7),
                    "elevation_m": 122 + row * 5 + col * 8,
                    "slope_deg": 6 + col * 2 + row,
                    "dominant_species": "Acacia mangium",
                    "risk_level": risk_by_zone.get(zone_id, "healthy"),
                    "sensor_id": f"S-{zone_index:02d}",
                    "geom_wkt": geom_wkt,
                    "polygon_json": json.dumps(polygon),
                }
            )

    return pd.DataFrame(zone_rows)


def build_daily_snapshots(zones_df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    start_date = now.date() - timedelta(days=29)
    records = []
    stressed_zones = {"Z03", "Z04", "Z07", "Z08", "Z12"}

    for day_index in range(30):
        current_date = start_date + timedelta(days=day_index)
        seasonal_wave = math.sin(day_index / 3.2)
        recovery_burst = 1.0 if day_index in {10, 11, 12} else 0.0
        late_heat = max(day_index - 23, 0)
        dry_spell = 1.0 if 16 <= day_index <= 22 else 0.0

        for zone in zones_df.itertuples():
            zone_rng = random.Random(f"{zone.zone_id}-{current_date.isoformat()}")
            row_factor = zone.grid_row - 1
            col_factor = zone.grid_col - 1
            dryness = col_factor * 3.8 + (2 - row_factor) * 0.7
            moisture_bonus = (2 - col_factor) * 1.8 + row_factor * 1.3
            stress_multiplier = 1.0 + (0.42 if zone.zone_id in stressed_zones else 0.0)

            soil_moisture = 54 - dryness - dry_spell * 6.0 * stress_multiplier + recovery_burst * 6.2
            soil_moisture += seasonal_wave * 1.4 + zone_rng.uniform(-1.8, 1.8) + moisture_bonus
            soil_moisture = clamp(soil_moisture, 21, 66)

            air_temp = 28.2 + col_factor * 0.95 + late_heat * 0.55 * stress_multiplier
            air_temp += seasonal_wave * 0.8 + zone_rng.uniform(-0.8, 1.0) - row_factor * 0.3
            air_temp = clamp(air_temp, 24.0, 41.5)

            humidity = 83 - col_factor * 2.4 - late_heat * 0.8 * stress_multiplier + recovery_burst * 4.0
            humidity += zone_rng.uniform(-2.2, 1.8) + row_factor * 1.6
            humidity = clamp(humidity, 53, 96)

            rainfall_mm = max(
                0.0,
                round(
                    recovery_burst * (5.5 + zone_rng.uniform(0.0, 3.5))
                    + (0.0 if dry_spell else zone_rng.uniform(0.0, 1.5)),
                    2,
                ),
            )

            ndvi_mean = 0.79 - col_factor * 0.03 - late_heat * 0.003 * stress_multiplier
            ndvi_mean -= dry_spell * 0.035 * stress_multiplier
            ndvi_mean += recovery_burst * 0.018 + zone_rng.uniform(-0.015, 0.012)
            ndvi_mean += (2 - row_factor) * 0.008
            ndvi_mean = clamp(ndvi_mean, 0.42, 0.89)

            evi_mean = clamp(0.18 + ndvi_mean * 0.68 + zone_rng.uniform(-0.01, 0.01), 0.32, 0.78)
            water_stress_score = clamp(
                100 - soil_moisture * 1.38 + late_heat * 2.4 + dry_spell * 7.5 * stress_multiplier,
                8,
                96,
            )
            vegetation_density_score = clamp(
                ndvi_mean * 116 - late_heat * 0.9 - dry_spell * 6.0 * stress_multiplier + recovery_burst * 4.5,
                30,
                97,
            )
            fire_risk_score = clamp(
                air_temp * 2.25
                + (100 - soil_moisture) * 0.92
                - humidity * 0.38
                + col_factor * 4.5
                + dry_spell * 9.0 * stress_multiplier
                - recovery_burst * 6.5,
                10,
                98,
            )
            anomaly_count = 0
            if fire_risk_score >= 68:
                anomaly_count += 1
            if soil_moisture <= 32:
                anomaly_count += 1
            if ndvi_mean <= 0.56:
                anomaly_count += 1

            health_score = clamp(
                vegetation_density_score * 0.36
                + (100 - water_stress_score) * 0.28
                + (100 - fire_risk_score) * 0.18
                + humidity * 0.12
                + soil_moisture * 0.06,
                28,
                96,
            )
            health_score = clamp(health_score + 8.0, 36, 96)
            status = "healthy"
            if health_score < 58:
                status = "critical"
            elif health_score < 72:
                status = "warning"

            records.append(
                {
                    "snapshot_date": current_date.isoformat(),
                    "zone_id": zone.zone_id,
                    "health_score": round(health_score, 2),
                    "fire_risk_score": round(fire_risk_score, 2),
                    "water_stress_score": round(water_stress_score, 2),
                    "vegetation_density_score": round(vegetation_density_score, 2),
                    "soil_moisture_pct": round(soil_moisture, 2),
                    "air_temp_c": round(air_temp, 2),
                    "humidity_pct": round(humidity, 2),
                    "rainfall_mm": round(rainfall_mm, 2),
                    "ndvi_mean": round(ndvi_mean, 3),
                    "evi_mean": round(evi_mean, 3),
                    "anomaly_count": anomaly_count,
                    "quality_flag": "suspect" if anomaly_count >= 2 else "good",
                    "status": status,
                    "updated_at": f"{current_date.isoformat()} 18:00:00",
                }
            )

    return pd.DataFrame(records)


def build_sensor_readings(zones_df: pd.DataFrame, snapshots_df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    lookup = {
        (row.zone_id, row.snapshot_date): row
        for row in snapshots_df.itertuples()
    }
    stale_zones = {"Z04", "Z11"}
    start_time = now - timedelta(hours=95)
    readings = []

    for zone in zones_df.itertuples():
        last_ts = now if zone.zone_id not in stale_zones else now - timedelta(hours=5)
        current_ts = start_time
        while current_ts <= last_ts:
            snapshot = lookup[(zone.zone_id, current_ts.date().isoformat())]
            seed = random.Random(f"{zone.zone_id}-{current_ts.isoformat()}")
            hour_phase = math.sin((current_ts.hour / 24) * math.tau - math.pi / 2)

            soil_moisture = clamp(snapshot.soil_moisture_pct + hour_phase * 0.7 + seed.uniform(-1.4, 1.1), 18, 72)
            air_temp_c = clamp(snapshot.air_temp_c + hour_phase * 2.6 + seed.uniform(-0.8, 0.8), 21, 44)
            humidity_pct = clamp(snapshot.humidity_pct - hour_phase * 4.2 + seed.uniform(-2.5, 2.1), 45, 98)
            canopy_temp_c = clamp(air_temp_c + 1.4 + seed.uniform(0.2, 1.3), 22, 48)
            rainfall_mm = 0.0
            if current_ts.hour in {2, 3, 4} and current_ts.day % 5 == 0:
                rainfall_mm = round(seed.uniform(0.6, 3.4), 2)
            ndvi = clamp(snapshot.ndvi_mean + seed.uniform(-0.01, 0.012), 0.38, 0.91)
            fire_risk = clamp(snapshot.fire_risk_score + hour_phase * 3.0 + seed.uniform(-2.2, 2.4), 8, 99)
            battery_pct = clamp(
                97
                - ((current_ts - start_time).total_seconds() / 3600) * 0.16
                - int(zone.zone_id[1:]) * 0.32
                + seed.uniform(-1.8, 1.1),
                24,
                99,
            )
            signal_strength = clamp(79 - zone.grid_col * 2.4 + seed.uniform(-7.0, 6.0), 52, 97)
            anomaly_flag = int(fire_risk >= 76 or soil_moisture <= 29 or battery_pct <= 26)

            readings.append(
                {
                    "recorded_at": current_ts.isoformat(sep=" "),
                    "sensor_id": zone.sensor_id,
                    "zone_id": zone.zone_id,
                    "soil_moisture_pct": round(soil_moisture, 2),
                    "air_temp_c": round(air_temp_c, 2),
                    "humidity_pct": round(humidity_pct, 2),
                    "canopy_temp_c": round(canopy_temp_c, 2),
                    "rainfall_mm": rainfall_mm,
                    "ndvi": round(ndvi, 3),
                    "battery_pct": round(battery_pct, 2),
                    "signal_strength": round(signal_strength, 2),
                    "fire_risk_score": round(fire_risk, 2),
                    "anomaly_flag": anomaly_flag,
                    "freshness_minutes": int((now - current_ts).total_seconds() // 60),
                }
            )
            current_ts += timedelta(hours=1)

    return pd.DataFrame(readings)


def build_events(zones_df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    zone_lookup = zones_df.set_index("zone_id")
    templates = [
        (-8, "Z07", "pest_report", "medium", "Leaf chewing pattern detected", "Field scout note indicates localized pest activity near the mid-slope dry belt.", "note"),
        (-7, "Z03", "drought_alert", "medium", "Soil moisture dropped below target band", "Dry ridge north fell under the recommended soil moisture threshold for acacia growth.", "sensor"),
        (-6, "Z04", "fire_watch", "high", "Canopy temperature spike on east firebreak", "Persistent heat and low humidity pushed fire-risk scoring into the high band.", "sensor"),
        (-5, "Z12", "maintenance", "low", "Access edge sensor battery inspection", "Battery voltage dipped after repeated transmission retries on the southern access edge.", "maintenance"),
        (-4, "Z08", "fire_watch", "high", "Watchtower east entered elevated fire watch", "Multiple heat pulses were observed during the afternoon peak window.", "sensor"),
        (-3, "Z11", "drought_alert", "medium", "Moist patch trending drier than expected", "The south moist patch is losing recovery faster than neighboring zones after the rain burst.", "sensor"),
        (-2, "Z04", "smoke_check", "high", "Ranger requested smoke verification", "Visual confirmation requested after consecutive thermal anomalies in the east firebreak strip.", "photo"),
        (-2, "Z08", "fire_watch", "high", "Firebreak patrol extended", "Operator kept east watchtower on extended patrol due to dry wind exposure.", "note"),
        (-1, "Z12", "fire_watch", "high", "South access edge heat pocket", "A late-day heat pocket formed near the southern trail entrance.", "sensor"),
        (-1, "Z03", "inspection", "low", "Irrigation check scheduled", "Crew scheduled manual inspection for the driest northern ridge segment.", "maintenance"),
    ]

    events = []
    for index, (offset_days, zone_id, event_type, severity, title, detail, source_type) in enumerate(templates, start=1):
        event_date = now.date() + timedelta(days=offset_days)
        zone = zone_lookup.loc[zone_id]
        event_ts = datetime.combine(event_date, datetime.min.time()) + timedelta(hours=8 + (index % 5) * 2)
        events.append(
            {
                "event_id": f"EVT-{index:03d}",
                "event_date": event_date.isoformat(),
                "event_ts": event_ts.isoformat(sep=" "),
                "zone_id": zone_id,
                "event_type": event_type,
                "severity": severity,
                "title": title,
                "detail": detail,
                "source_type": source_type,
                "source_id": f"{source_type.upper()}-{index:03d}",
                "lat": round(zone["centroid_lat"] + ((index % 3) - 1) * 0.00003, 7),
                "lon": round(zone["centroid_lng"] + ((index % 2) - 0.5) * 0.00005, 7),
            }
        )
    return pd.DataFrame(events)


def build_forest_summary(zones_df: pd.DataFrame, snapshots_df: pd.DataFrame, sensor_df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    latest_sensor = sensor_df.sort_values("recorded_at").groupby("zone_id").tail(1).set_index("zone_id")
    rows = []
    for snapshot_date, group in snapshots_df.groupby("snapshot_date"):
        healthy_count = int((group["status"] == "healthy").sum())
        warning_count = int((group["status"] == "warning").sum())
        critical_count = int((group["status"] == "critical").sum())
        active_sensors = len(zones_df)
        stale_sensors = 0
        if snapshot_date == now.date().isoformat():
            stale_sensors = int((latest_sensor["freshness_minutes"] > 180).sum())
            active_sensors = len(zones_df) - stale_sensors

        rows.append(
            {
                "summary_date": snapshot_date,
                "forest_name": FOREST_NAME,
                "overall_health_score": round(group["health_score"].mean(), 2),
                "critical_zone_count": critical_count,
                "warning_zone_count": warning_count,
                "healthy_zone_count": healthy_count,
                "active_sensor_count": active_sensors,
                "stale_sensor_count": stale_sensors,
                "avg_soil_moisture_pct": round(group["soil_moisture_pct"].mean(), 2),
                "avg_air_temp_c": round(group["air_temp_c"].mean(), 2),
                "avg_humidity_pct": round(group["humidity_pct"].mean(), 2),
                "avg_ndvi": round(group["ndvi_mean"].mean(), 3),
                "avg_fire_risk_score": round(group["fire_risk_score"].mean(), 2),
                "avg_rainfall_mm": round(group["rainfall_mm"].mean(), 2),
                "fire_alert_zone_count": int((group["fire_risk_score"] >= 70).sum()),
                "updated_at": f"{snapshot_date} 18:30:00",
            }
        )

    return pd.DataFrame(rows)


def build_feature_values(snapshots_df: pd.DataFrame, events_df: pd.DataFrame) -> pd.DataFrame:
    features_df = snapshots_df.copy().sort_values(["zone_id", "snapshot_date"])
    features_df["date"] = features_df["snapshot_date"]
    events_daily = (
        events_df.assign(
            keyword_disease=lambda df: df["event_type"].str.contains("disease", case=False, na=False).astype(int),
            keyword_drought=lambda df: df["event_type"].str.contains("drought", case=False, na=False).astype(int),
            keyword_pest=lambda df: df["event_type"].str.contains("pest", case=False, na=False).astype(int),
            keyword_fire=lambda df: df["event_type"].str.contains("fire|smoke", case=False, na=False).astype(int),
            report_count=1,
        )
        .groupby(["zone_id", "event_date"], as_index=False)
        .agg(
            report_count=("report_count", "sum"),
            keyword_disease=("keyword_disease", "sum"),
            keyword_drought=("keyword_drought", "sum"),
            keyword_pest=("keyword_pest", "sum"),
            keyword_fire=("keyword_fire", "sum"),
        )
        .rename(columns={"event_date": "snapshot_date"})
    )

    features_df = features_df.merge(events_daily, on=["zone_id", "snapshot_date"], how="left").fillna(
        {
            "report_count": 0,
            "keyword_disease": 0,
            "keyword_drought": 0,
            "keyword_pest": 0,
            "keyword_fire": 0,
        }
    )
    grouped = features_df.groupby("zone_id", group_keys=False)
    features_df["ndvi_slope_7d"] = grouped["ndvi_mean"].transform(lambda s: s.diff(7).fillna(0))
    features_df["ndvi_slope_30d"] = grouped["ndvi_mean"].transform(lambda s: s - s.iloc[0])
    features_df["rainfall_sum_7d"] = grouped["rainfall_mm"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["rainfall_sum_30d"] = grouped["rainfall_mm"].transform(lambda s: s.rolling(30, min_periods=1).sum())
    features_df["temp_avg_7d"] = grouped["air_temp_c"].transform(lambda s: s.rolling(7, min_periods=1).mean())
    features_df["temp_avg_30d"] = grouped["air_temp_c"].transform(lambda s: s.rolling(30, min_periods=1).mean())
    features_df["anomaly_count_7d"] = grouped["anomaly_count"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["report_count_7d"] = grouped["report_count"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["keyword_disease_7d"] = grouped["keyword_disease"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["keyword_drought_7d"] = grouped["keyword_drought"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["keyword_pest_7d"] = grouped["keyword_pest"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["keyword_fire_7d"] = grouped["keyword_fire"].transform(lambda s: s.rolling(7, min_periods=1).sum())
    features_df["fire_alert_label"] = (features_df["fire_risk_score"] >= 72).astype(int)
    features_df["updated_at"] = features_df["date"] + " 18:45:00"

    output_columns = [
        "zone_id",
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
        "updated_at",
    ]
    for column in output_columns:
        if column not in {"zone_id", "date", "updated_at"}:
            features_df[column] = features_df[column].round(3)

    return features_df[output_columns]


def build_feature_catalog(feature_values_df: pd.DataFrame, sensor_df: pd.DataFrame, snapshots_df: pd.DataFrame) -> pd.DataFrame:
    latest_sensor = sensor_df.sort_values("recorded_at").iloc[-1]
    latest_snapshot = snapshots_df.sort_values("snapshot_date").iloc[-1]
    latest_feature = feature_values_df.sort_values("date").iloc[-1]

    rows = [
        {
            "feature_name": "soil_moisture_pct",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "soil_moisture_pct",
            "description": "Latest soil moisture percentage from the primary sensor node in each zone.",
            "sample_value": f"{latest_sensor['soil_moisture_pct']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Realtime hydration monitoring",
        },
        {
            "feature_name": "air_temp_c",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "air_temp_c",
            "description": "Ambient air temperature for heat-stress and fire-risk correlation.",
            "sample_value": f"{latest_sensor['air_temp_c']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Fire-risk scoring",
        },
        {
            "feature_name": "humidity_pct",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "humidity_pct",
            "description": "Relative humidity captured with each telemetry message.",
            "sample_value": f"{latest_sensor['humidity_pct']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Microclimate trend analysis",
        },
        {
            "feature_name": "canopy_temp_c",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "canopy_temp_c",
            "description": "Estimated canopy temperature used to spot thermal anomalies.",
            "sample_value": f"{latest_sensor['canopy_temp_c']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Thermal anomaly detection",
        },
        {
            "feature_name": "rainfall_mm",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "rainfall_mm",
            "description": "Short-window rainfall estimate from the local telemetry burst.",
            "sample_value": f"{latest_sensor['rainfall_mm']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Water-balance updates",
        },
        {
            "feature_name": "ndvi",
            "feature_group": "raw_sensor",
            "dtype": "REAL",
            "grain": "zone-hour",
            "freshness": "15 min",
            "source_table": "sensor_readings",
            "source_column": "ndvi",
            "description": "Simulated near-realtime vegetation index for telemetry overlays.",
            "sample_value": f"{latest_sensor['ndvi']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Live vegetation watch",
        },
        {
            "feature_name": "fire_risk_score",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "fire_risk_score",
            "description": "Composite fire-risk score combining heat, dryness, humidity and exposure.",
            "sample_value": f"{latest_snapshot['fire_risk_score']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Alert routing",
        },
        {
            "feature_name": "health_score",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "health_score",
            "description": "Operational forest health score used by the dashboard map and operator ranking.",
            "sample_value": f"{latest_snapshot['health_score']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Executive KPI and zone prioritization",
        },
        {
            "feature_name": "water_stress_score",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "water_stress_score",
            "description": "Drought pressure estimate normalized to a 0-100 scale.",
            "sample_value": f"{latest_snapshot['water_stress_score']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Irrigation and patrol planning",
        },
        {
            "feature_name": "vegetation_density_score",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "vegetation_density_score",
            "description": "Density proxy converted from the seeded NDVI trajectory.",
            "sample_value": f"{latest_snapshot['vegetation_density_score']:.2f}",
            "serving_ready": 1,
            "downstream_use": "Canopy condition ranking",
        },
        {
            "feature_name": "ndvi_mean",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "ndvi_mean",
            "description": "Daily satellite-style vegetation index in the gold serving layer.",
            "sample_value": f"{latest_snapshot['ndvi_mean']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Vegetation trend analytics",
        },
        {
            "feature_name": "evi_mean",
            "feature_group": "derived",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "zone_daily_snapshots",
            "source_column": "evi_mean",
            "description": "Daily EVI companion metric for a richer canopy signal.",
            "sample_value": f"{latest_snapshot['evi_mean']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Model feature parity with remote sensing feeds",
        },
        {
            "feature_name": "ndvi_slope_7d",
            "feature_group": "feature_store",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "ndvi_slope_7d",
            "description": "Seven-day NDVI delta used to flag rapid deterioration or recovery.",
            "sample_value": f"{latest_feature['ndvi_slope_7d']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Early-warning model input",
        },
        {
            "feature_name": "rainfall_sum_7d",
            "feature_group": "feature_store",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "rainfall_sum_7d",
            "description": "Seven-day rainfall accumulation for local water-balance modeling.",
            "sample_value": f"{latest_feature['rainfall_sum_7d']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Water-stress feature engineering",
        },
        {
            "feature_name": "temp_avg_7d",
            "feature_group": "feature_store",
            "dtype": "REAL",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "temp_avg_7d",
            "description": "Seven-day air-temperature average smoothed for downstream models.",
            "sample_value": f"{latest_feature['temp_avg_7d']:.3f}",
            "serving_ready": 1,
            "downstream_use": "Heat-stress feature engineering",
        },
        {
            "feature_name": "anomaly_count_7d",
            "feature_group": "feature_store",
            "dtype": "INTEGER",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "anomaly_count_7d",
            "description": "Rolling 7-day count of anomaly flags across the zone.",
            "sample_value": f"{latest_feature['anomaly_count_7d']:.0f}",
            "serving_ready": 1,
            "downstream_use": "Operational risk ranking",
        },
        {
            "feature_name": "report_count_7d",
            "feature_group": "feature_store",
            "dtype": "INTEGER",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "report_count_7d",
            "description": "Rolling 7-day total of operator notes, patrol findings, and manual alerts.",
            "sample_value": f"{latest_feature['report_count_7d']:.0f}",
            "serving_ready": 1,
            "downstream_use": "Human-in-the-loop monitoring",
        },
        {
            "feature_name": "keyword_fire_7d",
            "feature_group": "feature_store",
            "dtype": "INTEGER",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "keyword_fire_7d",
            "description": "Rolling 7-day fire-related event count derived from notes and smoke checks.",
            "sample_value": f"{latest_feature['keyword_fire_7d']:.0f}",
            "serving_ready": 1,
            "downstream_use": "Alert escalation feature",
        },
        {
            "feature_name": "fire_alert_label",
            "feature_group": "label",
            "dtype": "INTEGER",
            "grain": "zone-day",
            "freshness": "daily",
            "source_table": "feature_values",
            "source_column": "fire_alert_label",
            "description": "Binary label set to 1 when daily fire-risk score enters the alert band.",
            "sample_value": f"{latest_feature['fire_alert_label']:.0f}",
            "serving_ready": 1,
            "downstream_use": "Training label for classification experiments",
        },
    ]

    return pd.DataFrame(rows)


def build_data_quality_runs(now: datetime) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "run_id": "dq-zones-001",
                "dataset_name": "zones",
                "run_ts": (now - timedelta(hours=3)).isoformat(sep=" "),
                "status": "pass",
                "summary_json": json.dumps({"duplicate_zone_id": 0, "null_geometry": 0}),
            },
            {
                "run_id": "dq-snapshots-001",
                "dataset_name": "zone_daily_snapshots",
                "run_ts": (now - timedelta(hours=2)).isoformat(sep=" "),
                "status": "pass",
                "summary_json": json.dumps({"status_out_of_domain": 0, "negative_ndvi": 0}),
            },
            {
                "run_id": "dq-sensors-001",
                "dataset_name": "sensor_readings",
                "run_ts": (now - timedelta(hours=1)).isoformat(sep=" "),
                "status": "warn",
                "summary_json": json.dumps({"stale_sensors": 2, "battery_below_25": 0}),
            },
        ]
    )


def seed_demo_database(db_path: Path) -> Path:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    zones_df = build_zones()
    snapshots_df = build_daily_snapshots(zones_df, now)
    sensor_df = build_sensor_readings(zones_df, snapshots_df, now)
    events_df = build_events(zones_df, now)
    summary_df = build_forest_summary(zones_df, snapshots_df, sensor_df, now)
    feature_values_df = build_feature_values(snapshots_df, events_df)
    feature_catalog_df = build_feature_catalog(feature_values_df, sensor_df, snapshots_df)
    dq_runs_df = build_data_quality_runs(now)

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        zones_df.to_sql("zones", conn, if_exists="append", index=False)
        snapshots_df.to_sql("zone_daily_snapshots", conn, if_exists="append", index=False)
        sensor_df.to_sql("sensor_readings", conn, if_exists="append", index=False)
        summary_df.to_sql("forest_daily_summary", conn, if_exists="append", index=False)
        events_df.to_sql("zone_events", conn, if_exists="append", index=False)
        feature_catalog_df.to_sql("feature_catalog", conn, if_exists="append", index=False)
        feature_values_df.to_sql("feature_values", conn, if_exists="append", index=False)
        dq_runs_df.to_sql("data_quality_runs", conn, if_exists="append", index=False)
        conn.commit()

    return db_path


def ensure_demo_database(db_path: Path | str = DEFAULT_DB_PATH, force: bool = False) -> Path:
    resolved = Path(db_path)
    if force or not resolved.exists():
        return seed_demo_database(resolved)
    return resolved


def sync_from_lakehouse_bridge(db_path: Path | str = DEFAULT_DB_PATH) -> Path:
    """Placeholder entrypoint so orchestration can call a single module intent.

    Real bridge sync logic lives in app/bridge/gold_to_sqlite.py.
    """
    return Path(db_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the forest monitoring SQLite demo database.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Output path for the SQLite database file.")
    parser.add_argument("--force", action="store_true", help="Recreate the database even if it already exists.")
    args = parser.parse_args()
    output_path = ensure_demo_database(args.db, force=args.force)
    print(f"Seeded demo database at {output_path}")


if __name__ == "__main__":
    main()
