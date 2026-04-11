-- ==========================
-- GOLD: serving / demo layer
-- ==========================

-- CREATE DATABASE IF NOT EXISTS lakehouse_gold;

-- 1) Map slider serving table (denormalized indices + plot geometry)
CREATE TABLE IF NOT EXISTS lakehouse_gold.map_plot_index_daily (
  date            DATE,
  plot_id         STRING,
  plot_name       STRING,
  compartment_id  STRING,
  area_ha         DOUBLE,
  geom_wkt        STRING,
  centroid_lat    DOUBLE,
  centroid_lon    DOUBLE,
  ndvi_mean       DOUBLE,
  evi_mean        DOUBLE,
  ndvi_p10        DOUBLE,
  ndvi_p90        DOUBLE,
  cloud_cover     DOUBLE,
  quality_flag    STRING,
  updated_ts      TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 2) Map events overlay (fast query by date/type)
CREATE TABLE IF NOT EXISTS lakehouse_gold.map_events (
  event_date      DATE,
  event_ts        TIMESTAMP,
  plot_id         STRING,
  event_type      STRING,
  severity        STRING,
  title           STRING,
  detail          STRING,
  lat             DOUBLE,
  lon             DOUBLE,
  source_type     STRING,
  source_id       STRING
)
USING DELTA
PARTITIONED BY (event_date, event_type);

-- 3) Forest Health Index daily
CREATE TABLE IF NOT EXISTS lakehouse_gold.forest_health_daily (
  date                DATE,
  plot_id             STRING,
  ndvi_mean           DOUBLE,
  ndvi_slope_7d       DOUBLE,
  ndvi_slope_30d      DOUBLE,
  sensor_anomaly_cnt  BIGINT,
  staff_report_cnt    BIGINT,
  fire_risk_score     DOUBLE,
  water_stress_score  DOUBLE,
  vegetation_density_score DOUBLE,
  fhi_score           DOUBLE,
  fhi_status          STRING,
  updated_ts          TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 4) Drill-down snapshot
CREATE TABLE IF NOT EXISTS lakehouse_gold.plot_daily_drilldown (
  date            DATE,
  plot_id         STRING,
  ndvi_mean       DOUBLE,
  evi_mean        DOUBLE,
  temp_avg_c      DOUBLE,
  humidity_avg_pct DOUBLE,
  rainfall_sum_mm DOUBLE,
  sensor_summary  STRING,
  anomalies       STRING,
  notes           STRING,
  photos          STRING,
  updated_ts      TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 5) Offline feature store table (ready-for-AI)
CREATE TABLE IF NOT EXISTS lakehouse_gold.features_plot_daily (
  plot_id             STRING,
  date                DATE,
  ndvi_mean           DOUBLE,
  ndvi_slope_7d       DOUBLE,
  ndvi_slope_30d      DOUBLE,
  rainfall_sum_7d     DOUBLE,
  rainfall_sum_30d    DOUBLE,
  temp_avg_7d         DOUBLE,
  temp_avg_30d        DOUBLE,
  anomaly_count_7d    BIGINT,
  report_count_7d     BIGINT,
  keyword_disease_7d  BIGINT,
  keyword_drought_7d  BIGINT,
  keyword_pest_7d     BIGINT,
  keyword_fire_7d     BIGINT,
  fire_alert_label    BIGINT,
  updated_ts          TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 6) Data quality runs
CREATE TABLE IF NOT EXISTS lakehouse_gold.data_quality_runs (
  run_id         STRING,
  dataset_name   STRING,
  run_ts         TIMESTAMP,
  status         STRING,
  summary_json   STRING
)
USING DELTA;

-- 7) Serving view for frontend ingest runtime simulation
CREATE TABLE IF NOT EXISTS lakehouse_gold.ingestion_runtime_status (
  component            STRING,
  status_ts            TIMESTAMP,
  state                STRING,
  throughput_per_min   DOUBLE,
  lag_seconds          BIGINT,
  last_event_ts        TIMESTAMP,
  error_count          BIGINT,
  details_json         STRING
)
USING DELTA;
