-- ==========================================
-- SILVER: cleaned/standardized, ready to join
-- ==========================================

-- CREATE DATABASE IF NOT EXISTS lakehouse_silver;

-- Dimension: plots/compartments (geometry stored as WKT for demo)
CREATE TABLE IF NOT EXISTS lakehouse_silver.dim_plots (
  plot_id         STRING,
  compartment_id  STRING,
  plot_name       STRING,
  area_ha         DOUBLE,
  geom_wkt        STRING,
  centroid_lat    DOUBLE,
  centroid_lon    DOUBLE,
  updated_ts      TIMESTAMP
)
USING DELTA;

-- Sensor readings cleaned
CREATE TABLE IF NOT EXISTS lakehouse_silver.sensor_readings (
  event_ts        TIMESTAMP,
  event_date      DATE,
  device_id       STRING,
  plot_id         STRING,
  sensor_type     STRING,
  value           DOUBLE,
  unit            STRING,
  quality_flag    STRING,
  ingest_ts       TIMESTAMP
)
USING DELTA
PARTITIONED BY (event_date, sensor_type);

-- Sensor anomalies (rule-based/outlier detection output)
CREATE TABLE IF NOT EXISTS lakehouse_silver.sensor_anomalies (
  anomaly_id      STRING,
  plot_id         STRING,
  sensor_type     STRING,
  event_ts        TIMESTAMP,
  event_date      DATE,
  anomaly_score   DOUBLE,
  rule_name       STRING,
  details         STRING,
  ingest_ts       TIMESTAMP
)
USING DELTA
PARTITIONED BY (event_date, sensor_type);

-- Plot vegetation indices daily (NDVI/EVI)
CREATE TABLE IF NOT EXISTS lakehouse_silver.plot_veg_index_daily (
  plot_id         STRING,
  date            DATE,
  scene_id        STRING,
  provider        STRING,
  ndvi_mean       DOUBLE,
  ndvi_p50        DOUBLE,
  ndvi_p10        DOUBLE,
  ndvi_p90        DOUBLE,
  evi_mean        DOUBLE,
  cloud_cover     DOUBLE,
  quality_flag    STRING,
  updated_ts      TIMESTAMP
)
USING DELTA
PARTITIONED BY (date);

-- Staff notes cleaned + keyword flags
CREATE TABLE IF NOT EXISTS lakehouse_silver.staff_notes_clean (
  note_id         STRING,
  staff_id        STRING,
  plot_id         STRING,
  note_ts         TIMESTAMP,
  note_date       DATE,
  text_clean      STRING,
  keyword_disease BOOLEAN,
  keyword_drought BOOLEAN,
  keyword_pest    BOOLEAN,
  keyword_fire    BOOLEAN,
  severity_guess  STRING,
  ingest_ts       TIMESTAMP
)
USING DELTA
PARTITIONED BY (note_date);

-- Field photos cleaned + tags (rule-based, no AI yet)
CREATE TABLE IF NOT EXISTS lakehouse_silver.field_photos_clean (
  photo_id        STRING,
  staff_id        STRING,
  plot_id         STRING,
  taken_ts        TIMESTAMP,
  taken_date      DATE,
  gps_lat         DOUBLE,
  gps_lon         DOUBLE,
  image_uri       STRING,
  tag_disease     BOOLEAN,
  tag_drought     BOOLEAN,
  tag_pest        BOOLEAN,
  tag_other       BOOLEAN,
  ingest_ts       TIMESTAMP
)
USING DELTA
PARTITIONED BY (taken_date);

-- Unified events for map overlay (from notes/photos/sensor anomalies)
CREATE TABLE IF NOT EXISTS lakehouse_silver.plot_events (
  event_id        STRING,
  plot_id         STRING,
  event_date      DATE,
  event_ts        TIMESTAMP,
  event_type      STRING,     -- disease/drought/pest/fire/anomaly/report
  source_type     STRING,     -- note/photo/sensor
  source_id       STRING,     -- note_id/photo_id/anomaly_id
  severity        STRING,     -- low/med/high
  title           STRING,
  detail          STRING,
  lat             DOUBLE,
  lon             DOUBLE,
  ingest_ts       TIMESTAMP
)
USING DELTA
PARTITIONED BY (event_date, event_type);