# Quang Nam Forest Monitoring Lakehouse Demo

This repository is for a local-first lakehouse demo to **monitor forest health over time** around an acacia forest area in **Bac Tra My, Quang Nam**.

This README merges two things into one source of truth:

- the **updated target context** for the final demo
- the **current state of the repo** that already exists today

That distinction matters because the repo already contains a working Streamlit + SQLite prototype, while the final direction is a broader **local Lakehouse** using Kafka, Spark, Delta, MinIO, and Medallion modeling.

## Goal

Build a local lakehouse system from scratch to track forest health over time.

The system must:

- combine **real data** and **realistic synthetic data**
- cover **1 year of historical data**
- support both **real-time streaming** and **batch processing**

The main focus areas are:

- data ingestion
- medallion data modeling: `Bronze / Silver / Gold`
- visualization and monitoring
- feature engineering for AI-ready outputs, without training a model

## Forest Scope

### Forest geometry

- area: `1 hectare`
- grid layout: `5 x 5 = 25 plots`
- center coordinate: `15d20'06.0"N 108d15'10.1"E`
- decimal approximation: `15.335000, 108.252806`

### Sensor layout

- each plot has `3 sensors`
- total sensors: `25 plots x 3 sensors = 75 sensors`
- the sensor set should represent:
  - temperature
  - humidity
  - soil moisture or rainfall

`plot_id` is the core unit that should stay consistent across ingestion, transforms, map rendering, health scoring, and feature generation.

## Data Sources

### 1. Sensor Data

Sensor data is real-time streaming data.

- source: simulated but realistic sensor events
- transport: `Kafka`
- ingestion: `Spark Structured Streaming`
- event cadence: every few seconds per sensor, with time-based realism
- core measurements:
  - temperature
  - humidity
  - soil moisture / rainfall

### 2. Weather Data

Weather data must come from a **real API**.

- location: forest center coordinate
- required coverage:
  - `1 year` of historical data
  - ongoing batch refreshes
- ingestion schedule: every `1 hour`
- storage requirement:
  - persist locally after ingestion
  - support replay
  - avoid API dependency during demo sessions

### 3. Satellite Data

Satellite data must come from a **real satellite source** such as Sentinel-2, Landsat, or an equivalent provider.

- imagery must be centered on the forest coordinate
- image extent must focus on the `1 hectare` area
- required data:
  - `NDVI`
  - `EVI`
  - scene metadata
- required coverage:
  - historical data
  - scheduled batch updates
- ingestion schedule: every `5 days`

### 4. Employee Notes

Employee field reports are ingested as OCR output that is already converted to text.

- examples:
  - disease
  - drought
  - pest
  - damage
- ingestion mode: batch

### 5. Field Images

Field images capture abnormal conditions from the forest.

- required metadata:
  - `plot_id`
  - `timestamp`
  - `description`
- ingestion mode: batch

## Demo Data Requirements

The demo dataset must cover a full `1 year` history and include:

- sensor data: synthetic but realistic
- weather data: real API + historical backfill
- satellite data: real source + historical coverage
- OCR notes and field images: event-driven batch data

The generated history must look believable and include:

- seasonality across rainy and dry periods
- drought events
- disease outbreaks
- sensor spikes and anomalies

The project should support replayable demos, so once data is ingested it should not require repeated live dependency on upstream sources.

## Target Lakehouse Architecture

The architecture follows a Medallion model:

- `Bronze`: raw, append-only
- `Silver`: cleaned, standardized, aligned by `plot_id` and `timestamp`
- `Gold`: serving layer for SQL, dashboard, and feature outputs

### End-to-end flow

```text
Kafka sensor stream
Weather API batch + historical
Satellite batch + historical
OCR notes + field images
  -> Spark ingestion
  -> Bronze Delta tables on MinIO
  -> Silver clean / join / geospatial
  -> Gold aggregates and feature tables
  -> Dashboard / SQL serving
```

### Core platform

- compute and SQL: `Apache Spark`
- stream ingestion: `Spark Structured Streaming`
- table format: `Delta Lake`
- object storage: `MinIO`
- metastore: `Hive Metastore`
- SQL serving: `Spark Thrift Server`
- geospatial processing: `Apache Sedona`
- UI: `Streamlit`

## Lakehouse Layers

### Bronze

Bronze is raw and append-only. At minimum it should contain:

- `sensor_stream` or `sensor_events`
- `weather_raw`
- `satellite_raw`
- `ocr_text`
- `image_metadata`

The current repo already has SQL definitions for some Bronze tables in `spark/sql/01_bronze.sql`, including:

- `lakehouse_bronze.sensor_events`
- `lakehouse_bronze.satellite_scenes`
- `lakehouse_bronze.staff_notes_ocr`
- `lakehouse_bronze.field_photos`

The updated context adds `weather_raw` as a required Bronze dataset.

### Silver

Silver standardizes schemas and prepares multi-source joins.

Silver responsibilities:

- normalize schemas
- align records by `plot_id` and `timestamp`
- join across sensor, weather, satellite, notes, and photos
- extract keyword flags from OCR text
- detect anomalies
- perform geospatial logic with `Apache Sedona`

The current repo already has baseline Silver tables in `spark/sql/02_silver.sql`, including:

- `lakehouse_silver.dim_plots`
- `lakehouse_silver.sensor_readings`
- `lakehouse_silver.sensor_anomalies`
- `lakehouse_silver.plot_veg_index_daily`
- `lakehouse_silver.staff_notes_clean`
- `lakehouse_silver.field_photos_clean`
- `lakehouse_silver.plot_events`

The updated context implies additional weather-standardized Silver outputs should be added.

### Gold

Gold is the serving layer for the dashboard and the AI-ready feature store.

The current repo already defines the main Gold tables in `spark/sql/03_gold.sql`:

- `lakehouse_gold.map_plot_index_daily`
- `lakehouse_gold.map_events`
- `lakehouse_gold.forest_health_daily`
- `lakehouse_gold.plot_daily_drilldown`
- `lakehouse_gold.features_plot_daily`
- `lakehouse_gold.data_quality_runs`

### Forest Health Index

`Forest Health Index (FHI)` should be derived from:

- NDVI trend
- sensor anomalies
- employee report counts

### Feature Store

The feature store is an offline AI-ready table keyed by `(plot_id, date)`.

Required feature ideas:

- `NDVI`
- `NDVI slope 7d`
- `NDVI slope 30d`
- `rainfall sum`
- `temperature avg`
- `anomaly_count`
- keyword flags from OCR

The current Gold SQL already contains this pattern in `lakehouse_gold.features_plot_daily`.

## Demo Surfaces

### 1. Forest Map

The map should support:

- NDVI / EVI by plot
- time slider
- overlays for:
  - disease
  - drought
  - anomaly events

### 2. Forest Health Dashboard

The health dashboard should support:

- FHI by plot
- drill-down into:
  - sensor time series
  - satellite data
  - field images
  - OCR notes

### 3. Feature Store Viewer

The feature viewer should support:

- browsing the feature table
- query and inspection workflows
- export for ML or analytics usage

## Implementation Requirements

### Streaming pipeline

- `Kafka -> Spark Structured Streaming -> Bronze`

### Batch pipelines

- weather batch every `1 hour`
- satellite batch every `5 days`
- OCR and image ingestion in batch mode

### Storage

- all lakehouse data should live in `MinIO`
- storage format should be `Delta`

### Automation

The final system must be able to:

- set up the environment
- run the full pipeline
- validate data

### Logging and Debugging

The system must provide clear health checks and logs for:

- Kafka
- Spark jobs
- Hive Metastore

### Cleanup

The workflow should clean up:

- unnecessary files
- failed containers
- redundant artifacts

### Single Bash Entry Point

The final setup should expose **one bash script** that can run the system end-to-end with minimal manual steps.

That script should handle:

- setup
- `docker compose` startup
- service health checks
- ingestion jobs
- Bronze -> Silver -> Gold transforms
- batch triggers
- log inspection
- full validation

It should also include:

- retry behavior
- clear logging

## Current Repo Status

This repo already contains a meaningful prototype, but it does **not** fully implement the updated target context yet.

### What already exists

- `docker-compose.yaml` already brings up:
  - `minio`
  - `mc`
  - `kafka`
  - `metastore-db`
  - `hive-metastore`
  - `spark-master`
  - `spark-worker`
  - `spark-thrift`
  - `forest-ui`
- `spark/sql/00_lake.sql` initializes `Bronze`, `Silver`, and `Gold` databases on `MinIO`
- `spark/sql/01_bronze.sql`, `02_silver.sql`, and `03_gold.sql` define the Delta table skeleton
- `app/` contains a working `Streamlit` prototype backed by `SQLite`

### What is still prototype-level

The `app/` implementation is still based on the earlier local demo design:

- file-backed SQLite database at `app/data/forest_demo.db`
- Streamlit UI reading from the SQLite serving layer
- earlier mock geometry and seeded demo data

### Main gaps between current repo and updated target

- current prototype uses a smaller local demo model, not the final `25 plots / 75 sensors` layout
- current prototype uses SQLite as the immediate serving source, while the target source of truth is Delta on MinIO
- weather API ingestion and local replay storage are not yet fully represented in the SQL model
- real satellite ingestion workflow is not yet fully documented or automated
- `Apache Sedona` geospatial processing is part of the target architecture but is not yet wired through the repo
- the single end-to-end bash orchestration script is still a requirement, not an implemented artifact

## Current File Map

Important files and folders:

- `docker-compose.yaml`: main local infrastructure definition
- `pre_compose.sh`: downloads required JDBC / Delta / S3 jars
- `post_compose.sh`: applies the Spark SQL lakehouse setup scripts
- `spark/sql/00_lake.sql`: creates the lakehouse databases
- `spark/sql/01_bronze.sql`: Bronze table definitions
- `spark/sql/02_silver.sql`: Silver table definitions
- `spark/sql/03_gold.sql`: Gold serving and feature tables
- `app/app.py`: Streamlit entry point
- `app/dashboard.py`: dashboard rendering
- `app/data_access.py`: SQLite access wrapper
- `app/seed_demo_db.py`: seeds the current prototype database
- `app/sql/demo_schema.sql`: current SQLite prototype schema

## Current Run Guide

### Option 1. Run the current prototype UI

From `app/`:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed_demo_db.py --force
streamlit run app.py
```

Open `http://localhost:8501`.

### Option 2. Run the current local lakehouse containers

From the repo root:

```powershell
bash pre_compose.sh
docker compose up -d --build
```

Then bootstrap the SQL objects:

```powershell
bash post_compose.sh
```

Useful endpoints:

- Streamlit UI: `http://localhost:8501`
- Spark master UI: `http://localhost:8080`
- Spark worker UI: `http://localhost:8081`
- Spark Thrift: `localhost:9110`
- MinIO console: `http://localhost:9101`
- Hive Metastore thrift: `localhost:9083`
- Kafka broker: `localhost:9092`

### Current reality

Today, the repo now demonstrates:

- local infrastructure bring-up
- Delta Medallion table setup with extended Bronze/Silver/Gold contracts
- a pre-ingest layer in `ingest/ingest` (before transmission)
- non-MQTT transmission scripts for sensor/weather/satellite/notes/images
- Spark transform + quality-check job entrypoints
- Streamlit dashboard wired for lakehouse-synced SQLite serving cache

The implementation keeps **Delta on MinIO** as source of truth and uses SQLite only as a serving bridge for the existing frontend.

## New Ingest Layer (before transmission)

A dedicated pre-ingest layer is available under `ingest/ingest/`:

- `ingest/ingest/pre_ingest/sensor_pre_ingest.py`
  - generates realistic envelope records for 25 plots / 75 sensors
  - writes `sensor_pre_ingest.jsonl`
- `ingest/ingest/transmission/sensor_kafka_transmitter.py`
  - reads pre-ingest envelopes and transmits to Kafka topic `forest_sensor_events`
  - if `kafka-python` is missing, it logs simulated runtime status instead of crashing
- `ingest/ingest/transmission/weather_batch_loader.py`
  - pulls real weather history from Open-Meteo archive
  - includes fallback synthetic payload when API is unavailable (for stable demo)
- `ingest/ingest/transmission/satellite_batch_loader.py`
  - writes satellite metadata + derived vegetation hints with 5-day cadence
- `ingest/ingest/transmission/notes_images_batch_loader.py`
  - writes OCR note and field image metadata batches

Runtime status for UI simulation is tracked in:

- `ingest/ingest/output/ingestion_runtime_status.jsonl`
- Bronze table `lakehouse_bronze.ingestion_runtime_status`
- Gold table `lakehouse_gold.ingestion_runtime_status`

## One-command end-to-end run

From repo root:

```bash
bash run_lakehouse_demo.sh
```

This script performs:

1. dependency jars setup
2. `docker compose` startup
3. health checks
4. Kafka topic creation
5. SQL bootstrap
6. pre-ingest generation
7. transmission jobs (no MQTT)
8. Bronze file load + transforms
9. quality checks
10. Gold -> SQLite serving sync
11. validation queries + log summary

Logs are written to `logs/`.

## If you want to run services manually first

If you prefer running infrastructure yourself before the script:

```bash
docker compose up -d --build
```

Then you can run the pipeline script afterward:

```bash
bash run_lakehouse_demo.sh
```

The script is idempotent enough for demo use (it reapplies SQL and refreshes generated ingest outputs).

## Frontend run mode notes

- Default dashboard mode: `DEMO_MODE=lakehouse`
  - no auto-seeding
  - expects serving cache synced from lakehouse
- Seed fallback mode: `DEMO_MODE=seed`
  - uses synthetic SQLite seeding (`app/seed_demo_db.py`)

To run Streamlit directly:

```bash
cd app
streamlit run app.py
```

If running in lakehouse mode without synced cache yet, dashboard will prompt to run bridge sync first.
