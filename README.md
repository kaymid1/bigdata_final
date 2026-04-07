# Quang Nam Forest Monitoring Demo

This repository now includes a runnable local UI demo for a simulated **1 ha acacia forest block in Bac Tra My, Quang Nam**. The frontend is built with `Streamlit`, the demo gold layer is stored in **SQLite**, and the existing lakehouse stack remains available for Spark/MinIO experimentation.

## Current Project And Local Infra

### Existing services in `docker-compose.yaml`

- `minio` and `mc`: S3-compatible object storage plus bucket bootstrap.
- `kafka`: event backbone in KRaft mode.
- `metastore-db`: MySQL backing the Hive metastore.
- `hive-metastore`: metadata layer for Spark.
- `spark-master` and `spark-worker`: Spark cluster runtime.
- `spark-thrift`: SQL serving endpoint over Spark Thrift Server.
- `forest-ui`: new Streamlit dashboard service added in this implementation.

### Important files

- [`docker-compose.yaml`](/d:/Code/final2/final2/docker-compose.yaml): infra topology and exposed ports.
- [`pre_compose.sh`](/d:/Code/final2/final2/pre_compose.sh): downloads Spark/Hive dependency jars.
- [`post_compose.sh`](/d:/Code/final2/final2/post_compose.sh): applies SQL scripts inside `spark-master`.
- [`spark/sql/03_gold.sql`](/d:/Code/final2/final2/spark/sql/03_gold.sql): reference gold-layer design used to shape the SQLite demo tables.

### SQLite design choice

There is no standalone SQLite server in this repo. The demo uses a **file-backed SQLite database** at `app/data/forest_demo.db`, mounted into the UI container.

Why:

- simplest local setup
- no extra daemon to manage
- Python ships with `sqlite3`
- easy to reseed and inspect
- ideal for a local demo gold layer

## Demo Architecture

### Screens

1. `Forest Map by Time`
   - pydeck polygon map with a date slider
   - 12 management cells rendered as a 3x4 grid
   - event markers and per-zone drill-down
2. `Forest Health Score Realtime`
   - overall health KPIs
   - sensor freshness monitoring
   - hourly telemetry drill-down by zone
3. `Feature Store`
   - searchable feature registry
   - feature metadata, sample values, and schema explorer

### Data flow

1. [`app/seed_demo_db.py`](/d:/Code/final2/final2/app/seed_demo_db.py) creates and seeds `forest_demo.db`.
2. [`app/data_access.py`](/d:/Code/final2/final2/app/data_access.py) exposes a single repository wrapper for all SQL reads.
3. [`app/dashboard.py`](/d:/Code/final2/final2/app/dashboard.py) renders the UI from repository methods only.

## SQLite Schema

Schema file: [`app/sql/demo_schema.sql`](/d:/Code/final2/final2/app/sql/demo_schema.sql)

### Tables

- `zones`: 12 grid cells, geometry, centroid, WKT, risk profile, sensor ownership
- `sensor_readings`: hourly telemetry for soil moisture, air temp, canopy temp, humidity, rainfall, NDVI, battery, signal, fire risk
- `zone_daily_snapshots`: daily serving layer for map coloring and zone health
- `forest_daily_summary`: daily whole-forest KPIs
- `zone_events`: alert overlay similar to `map_events`
- `feature_catalog`: lightweight data catalog / feature registry metadata
- `feature_values`: per-zone daily derived features inspired by `features_plot_daily`
- `data_quality_runs`: optional demo data-quality output

### Logical model

- one zone owns one primary demo sensor
- one zone has many sensor readings
- one zone has many daily snapshots
- one zone has many events
- one zone has many feature-value rows
- forest summary aggregates all zones per day

## Mock Data Plan

### Forest model

- area: `1 ha`
- layout: `3 x 4 = 12 zones`
- each zone represents one management cell in the acacia plantation
- one primary sensor per zone for demo clarity

### Approximate row counts

- `zones`: 12
- `zone_daily_snapshots`: 360
- `sensor_readings`: about 1,100
- `zone_events`: 10
- `forest_daily_summary`: 30
- `feature_catalog`: 19
- `feature_values`: 360
- `data_quality_runs`: 3

### Seeding logic

- east and south-east cells are drier and hotter
- a late dry spell pushes several cells into warning or critical states
- two sensors are intentionally stale so freshness monitoring is visible
- a mid-window rain burst creates temporary recovery
- feature-store records are derived from the same snapshots and events, so the screens stay consistent

## Map Display Choice

Chosen option: **custom zone polygons over a satellite basemap**.

Reason:

- much cheaper than real GIS integration
- still reads as geo-spatial
- easy to explain in demo sessions
- easy to keep consistent with telemetry and health scoring

## Local Run Guide

### Run locally without Docker

From [`app`](/d:/Code/final2/final2/app):

```powershell
pip install -r requirements.txt
python seed_demo_db.py --force
streamlit run app.py
```

Open `http://localhost:8501`.

### Run with Docker Compose

From [`final2`](/d:/Code/final2/final2):

```powershell
bash pre_compose.sh
docker compose up -d --build
```

Then open:

- Streamlit UI: `http://localhost:8501`
- Spark master UI: `http://localhost:8080`
- Spark thrift: `localhost:9110`
- MinIO console: `http://localhost:9101`

## Member Setup Notes

For new team members, there are two supported ways to run this project locally.

### Option 1: Run only the Streamlit app locally

Use this when you only need the UI demo and SQLite data.

```powershell
cd app
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed_demo_db.py --force
streamlit run app.py
```

Open `http://localhost:8501`.

### Option 2: Start the full stack with Docker

Use this when you want the demo UI together with Spark, Hive, MinIO, and the rest of the local data stack.

```powershell
bash pre_compose.sh
docker compose up -d --build
```

Optional bootstrap after containers are healthy:

```powershell
bash post_compose.sh
```

To stop the stack:

```powershell
docker compose down
```

### Optional Spark lakehouse SQL bootstrap

```powershell
bash post_compose.sh
```

### Reseed SQLite demo data

```powershell
python app/seed_demo_db.py --force
```

### Quick checks

If the SQLite CLI is available:

```powershell
sqlite3 app/data/forest_demo.db "SELECT COUNT(*) FROM zone_daily_snapshots;"
sqlite3 app/data/forest_demo.db "SELECT zone_id, health_score, status FROM zone_daily_snapshots WHERE snapshot_date = date('now') ORDER BY health_score ASC;"
```

## Old Ops Notes
$ docker inspect -f '{{json .Config.Healthcheck.Test}}' hive-metastore

$ docker inspect -f '{{range .State.Health.Log}}{{printf "%s | exit=%d | %s\n" .Start .ExitCode .Output}}{{end}}' hive-metastore | tail -n 20

$ docker inspect -f '{{range .State.Health.Log}}{{printf "%s | exit=%d | %s\n" .Start .ExitCode .Output}}{{end}}' hive-metastore | tail -n 10

$ docker compose restart spark-master

docker compose up -d --force-recreate spark-master


docker compose exec spark-master /opt/spark/bin/spark-sql -e "SHOW DATABASES;"
docker compose exec spark-master /opt/spark/bin/spark-sql -e "SHOW TABLES IN lakehouse_bronze;"
docker compose exec spark-master /opt/spark/bin/spark-sql -e "DESCRIBE EXTENDED lakehouse_bronze.sensor_events;"

docker compose exec spark-master /opt/spark/bin/spark-sql -e "SET spark.sql.extensions;"
docker compose exec spark-master /opt/spark/bin/spark-sql -e "SET spark.sql.catalog.spark_catalog;"
docker compose exec spark-master /opt/spark/bin/spark-sql -e "DESCRIBE EXTENDED lakehouse_bronze.sensor_events;"
