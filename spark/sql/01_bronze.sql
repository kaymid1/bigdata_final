-- =========================
-- BRONZE: raw, append-only
-- =========================

-- CREATE DATABASE IF NOT EXISTS lakehouse_bronze;

-- 0) Pre-ingest envelope (before transmission)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.pre_ingest_events (
  pre_ingest_id        STRING,
  source_type          STRING,
  source_event_id      STRING,
  event_ts             TIMESTAMP,
  event_date           DATE,
  plot_id              STRING,
  sensor_id            STRING,
  sensor_type          STRING,
  payload_json         STRING,
  quality_gate_status  STRING,
  quality_gate_reason  STRING,
  lineage_json         STRING,
  created_ts           TIMESTAMP
)
USING DELTA
PARTITIONED BY (event_date, source_type);

-- 1) Sensor events (Kafka -> Bronze)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.sensor_events (
  ingest_ts       TIMESTAMP,
  source          STRING,
  message_key     STRING,
  message_ts      TIMESTAMP,
  source_event_id STRING,
  pre_ingest_id   STRING,
  device_id       STRING,
  plot_id         STRING,
  sensor_type     STRING,
  value           DOUBLE,
  unit            STRING,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (sensor_type);

-- 2) Weather API raw cache (hourly + historical)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.weather_raw (
  ingest_ts       TIMESTAMP,
  provider        STRING,
  lat             DOUBLE,
  lon             DOUBLE,
  weather_ts      TIMESTAMP,
  weather_date    DATE,
  temp_c          DOUBLE,
  humidity_pct    DOUBLE,
  rainfall_mm     DOUBLE,
  wind_mps        DOUBLE,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (weather_date);

-- 3) Satellite scenes metadata (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.satellite_scenes (
  ingest_ts       TIMESTAMP,
  scene_id        STRING,
  provider        STRING,
  acquisition_ts  TIMESTAMP,
  acquisition_date DATE,
  cloud_cover     DOUBLE,
  aoi_id          STRING,
  bands_uri       MAP<STRING,STRING>,
  product_uri     STRING,
  raw_metadata    STRING
)
USING DELTA
PARTITIONED BY (provider, acquisition_date);

-- 4) Staff notes OCR (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.staff_notes_ocr (
  ingest_ts       TIMESTAMP,
  note_id         STRING,
  staff_id        STRING,
  plot_id         STRING,
  note_ts         TIMESTAMP,
  note_date       DATE,
  language        STRING,
  ocr_text        STRING,
  ocr_confidence  DOUBLE,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (note_date, language);

-- 5) Field photos metadata (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.field_photos (
  ingest_ts       TIMESTAMP,
  photo_id        STRING,
  staff_id        STRING,
  plot_id         STRING,
  taken_ts        TIMESTAMP,
  taken_date      DATE,
  gps_lat         DOUBLE,
  gps_lon         DOUBLE,
  image_uri       STRING,
  description     STRING,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (taken_date);

-- 6) Ingestion runtime status for UI live simulation
CREATE TABLE IF NOT EXISTS lakehouse_bronze.ingestion_runtime_status (
  status_ts             TIMESTAMP,
  component             STRING,
  state                 STRING,
  throughput_per_min    DOUBLE,
  lag_seconds           BIGINT,
  last_event_ts         TIMESTAMP,
  error_count           BIGINT,
  details_json          STRING
)
USING DELTA
PARTITIONED BY (component);
