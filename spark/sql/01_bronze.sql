-- =========================
-- BRONZE: raw, append-only
-- =========================

-- CREATE DATABASE IF NOT EXISTS lakehouse_bronze;

-- 1) Sensor events (Kafka -> Bronze)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.sensor_events (
  ingest_ts       TIMESTAMP,
  source          STRING,
  message_key     STRING,
  message_ts      TIMESTAMP,
  device_id       STRING,
  plot_id         STRING,
  sensor_type     STRING,
  value           DOUBLE,
  unit            STRING,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (sensor_type);

-- 2) Satellite scenes metadata (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.satellite_scenes (
  ingest_ts       TIMESTAMP,
  scene_id        STRING,
  provider        STRING,
  acquisition_ts  TIMESTAMP,
  cloud_cover     DOUBLE,
  aoi_id          STRING,
  bands_uri       MAP<STRING,STRING>,
  product_uri     STRING,
  raw_metadata    STRING
)
USING DELTA
PARTITIONED BY (provider);

-- 3) Staff notes OCR (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.staff_notes_ocr (
  ingest_ts       TIMESTAMP,
  note_id         STRING,
  staff_id        STRING,
  plot_id         STRING,
  note_ts         TIMESTAMP,
  language        STRING,
  ocr_text        STRING,
  ocr_confidence  DOUBLE,
  raw_payload     STRING
)
USING DELTA
PARTITIONED BY (language);

-- 4) Field photos metadata (raw)
CREATE TABLE IF NOT EXISTS lakehouse_bronze.field_photos (
  ingest_ts       TIMESTAMP,
  photo_id        STRING,
  staff_id        STRING,
  plot_id         STRING,
  taken_ts        TIMESTAMP,
  gps_lat         DOUBLE,
  gps_lon         DOUBLE,
  image_uri       STRING,
  description     STRING,
  raw_payload     STRING
)
USING DELTA;