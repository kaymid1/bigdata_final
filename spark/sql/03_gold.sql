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
  fhi_score           DOUBLE,    -- 0..100
  fhi_status          STRING,    -- good/warn/bad
  updated_ts          TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 4) Drill-down snapshot (optional, JSON strings for demo convenience)
CREATE TABLE IF NOT EXISTS lakehouse_gold.plot_daily_drilldown (
  date            DATE,
  plot_id         STRING,
  ndvi_mean       DOUBLE,
  evi_mean        DOUBLE,
  sensor_summary  STRING,   -- JSON string
  anomalies       STRING,   -- JSON string
  notes           STRING,   -- JSON string
  photos          STRING,   -- JSON string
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
  updated_ts          TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- 6) Data quality runs (optional)
CREATE TABLE IF NOT EXISTS lakehouse_gold.data_quality_runs (
  run_id         STRING,
  dataset_name   STRING,
  run_ts         TIMESTAMP,
  status         STRING,      -- pass/fail
  summary_json   STRING
)
USING DELTA;