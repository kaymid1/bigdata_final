PRAGMA foreign_keys = ON;

CREATE TABLE zones (
  zone_id TEXT PRIMARY KEY,
  zone_name TEXT NOT NULL,
  compartment_id TEXT NOT NULL,
  zone_type TEXT NOT NULL,
  area_ha REAL NOT NULL,
  grid_row INTEGER NOT NULL,
  grid_col INTEGER NOT NULL,
  centroid_lat REAL NOT NULL,
  centroid_lng REAL NOT NULL,
  elevation_m REAL,
  slope_deg REAL,
  dominant_species TEXT,
  risk_level TEXT NOT NULL,
  sensor_id TEXT NOT NULL,
  geom_wkt TEXT NOT NULL,
  polygon_json TEXT NOT NULL
);

CREATE TABLE sensor_readings (
  reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
  recorded_at TEXT NOT NULL,
  sensor_id TEXT NOT NULL,
  zone_id TEXT NOT NULL,
  soil_moisture_pct REAL NOT NULL,
  air_temp_c REAL NOT NULL,
  humidity_pct REAL NOT NULL,
  canopy_temp_c REAL NOT NULL,
  rainfall_mm REAL NOT NULL,
  ndvi REAL NOT NULL,
  battery_pct REAL NOT NULL,
  signal_strength REAL NOT NULL,
  fire_risk_score REAL NOT NULL,
  anomaly_flag INTEGER NOT NULL,
  freshness_minutes INTEGER NOT NULL,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE zone_daily_snapshots (
  snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
  snapshot_date TEXT NOT NULL,
  zone_id TEXT NOT NULL,
  health_score REAL NOT NULL,
  fire_risk_score REAL NOT NULL,
  water_stress_score REAL NOT NULL,
  vegetation_density_score REAL NOT NULL,
  soil_moisture_pct REAL NOT NULL,
  air_temp_c REAL NOT NULL,
  humidity_pct REAL NOT NULL,
  rainfall_mm REAL NOT NULL,
  ndvi_mean REAL NOT NULL,
  evi_mean REAL NOT NULL,
  anomaly_count INTEGER NOT NULL,
  quality_flag TEXT NOT NULL,
  status TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE forest_daily_summary (
  summary_id INTEGER PRIMARY KEY AUTOINCREMENT,
  summary_date TEXT NOT NULL,
  forest_name TEXT NOT NULL,
  overall_health_score REAL NOT NULL,
  critical_zone_count INTEGER NOT NULL,
  warning_zone_count INTEGER NOT NULL,
  healthy_zone_count INTEGER NOT NULL,
  active_sensor_count INTEGER NOT NULL,
  stale_sensor_count INTEGER NOT NULL,
  avg_soil_moisture_pct REAL NOT NULL,
  avg_air_temp_c REAL NOT NULL,
  avg_humidity_pct REAL NOT NULL,
  avg_ndvi REAL NOT NULL,
  avg_fire_risk_score REAL NOT NULL,
  avg_rainfall_mm REAL NOT NULL,
  fire_alert_zone_count INTEGER NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE zone_events (
  event_id TEXT PRIMARY KEY,
  event_date TEXT NOT NULL,
  event_ts TEXT NOT NULL,
  zone_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  title TEXT NOT NULL,
  detail TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_id TEXT NOT NULL,
  lat REAL NOT NULL,
  lon REAL NOT NULL,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE feature_catalog (
  feature_name TEXT PRIMARY KEY,
  feature_group TEXT NOT NULL,
  dtype TEXT NOT NULL,
  grain TEXT NOT NULL,
  freshness TEXT NOT NULL,
  source_table TEXT NOT NULL,
  source_column TEXT NOT NULL,
  description TEXT NOT NULL,
  sample_value TEXT NOT NULL,
  serving_ready INTEGER NOT NULL,
  downstream_use TEXT NOT NULL
);

CREATE TABLE feature_values (
  feature_value_id INTEGER PRIMARY KEY AUTOINCREMENT,
  zone_id TEXT NOT NULL,
  date TEXT NOT NULL,
  ndvi_mean REAL NOT NULL,
  ndvi_slope_7d REAL NOT NULL,
  ndvi_slope_30d REAL NOT NULL,
  rainfall_sum_7d REAL NOT NULL,
  rainfall_sum_30d REAL NOT NULL,
  temp_avg_7d REAL NOT NULL,
  temp_avg_30d REAL NOT NULL,
  anomaly_count_7d REAL NOT NULL,
  report_count_7d REAL NOT NULL,
  keyword_disease_7d REAL NOT NULL,
  keyword_drought_7d REAL NOT NULL,
  keyword_pest_7d REAL NOT NULL,
  keyword_fire_7d REAL NOT NULL,
  fire_alert_label INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id)
);

CREATE TABLE data_quality_runs (
  run_id TEXT PRIMARY KEY,
  dataset_name TEXT NOT NULL,
  run_ts TEXT NOT NULL,
  status TEXT NOT NULL,
  summary_json TEXT NOT NULL
);

CREATE TABLE ingestion_runtime_status (
  status_ts TEXT NOT NULL,
  component TEXT NOT NULL,
  state TEXT NOT NULL,
  throughput_per_min REAL NOT NULL,
  lag_seconds INTEGER NOT NULL,
  last_event_ts TEXT,
  error_count INTEGER NOT NULL,
  details_json TEXT NOT NULL
);

CREATE INDEX idx_snapshots_date_zone ON zone_daily_snapshots(snapshot_date, zone_id);
CREATE INDEX idx_sensor_zone_time ON sensor_readings(zone_id, recorded_at);
CREATE INDEX idx_events_zone_date ON zone_events(zone_id, event_date);
CREATE INDEX idx_features_zone_date ON feature_values(zone_id, date);
CREATE INDEX idx_ingest_runtime_component_ts ON ingestion_runtime_status(component, status_ts);
