#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$ROOT_DIR/logs"
mkdir -p "$LOG_DIR"

# Work around WSL credential-helper exec issues by using an isolated Docker config
DOCKER_CONFIG="$ROOT_DIR/.docker-cli"
mkdir -p "$DOCKER_CONFIG"
if [ ! -f "$DOCKER_CONFIG/config.json" ]; then
  printf '{}\n' > "$DOCKER_CONFIG/config.json"
fi
export DOCKER_CONFIG

if command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
else
  echo "python/python3 not found in PATH" >&2
  exit 1
fi

VENV_DIR="$ROOT_DIR/.venv-lakehouse-demo"
PIP_CMD=()

setup_python_env() {
  if [ ! -x "$VENV_DIR/bin/python" ]; then
    echo "creating virtual environment at $VENV_DIR"
    if ! "$PYTHON_BIN" -m venv "$VENV_DIR"; then
      echo "failed to create venv. Install venv module first (WSL/Ubuntu: sudo apt update && sudo apt install -y python3-venv)" >&2
      return 1
    fi
  fi

  PYTHON_BIN="$VENV_DIR/bin/python"
  if [ -x "$VENV_DIR/bin/pip" ]; then
    PIP_CMD=("$VENV_DIR/bin/pip")
  else
    if ! "$PYTHON_BIN" -m ensurepip --upgrade >/dev/null 2>&1; then
      echo "pip is unavailable inside virtualenv at $VENV_DIR" >&2
      return 1
    fi
    PIP_CMD=("$PYTHON_BIN" -m pip)
  fi
}

ensure_python_deps() {
  if ! setup_python_env; then
    return 1
  fi

  if "$PYTHON_BIN" -c "import kafka, pandas, pyhive, thrift, thrift_sasl, sqlalchemy, streamlit, folium, pydeck, pyarrow, impyla" >/dev/null 2>&1; then
    echo "python dependencies already satisfied"
    return 0
  fi

  echo "python dependencies missing; installing into virtualenv"
  "${PIP_CMD[@]}" install -r "$ROOT_DIR/app/requirements.txt"
  "${PIP_CMD[@]}" install -r "$ROOT_DIR/ingest/ingest/transmission/requirements.txt"
}

retry() {
  local attempts="$1"
  shift
  local n=1
  until "$@"; do
    if [ "$n" -ge "$attempts" ]; then
      echo "Command failed after $attempts attempts: $*" >&2
      return 1
    fi
    echo "Retry $n/$attempts for: $*"
    n=$((n + 1))
    sleep 4
  done
}

wait_for_health() {
  local service="$1"
  local tries=40
  local i=1
  while [ "$i" -le "$tries" ]; do
    local status
    status=$(docker inspect --format='{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$service" 2>/dev/null || true)
    if [ "$status" = "healthy" ] || [ "$status" = "none" ]; then
      echo "[$service] health: $status"
      return 0
    fi
    echo "[$service] waiting health... ($i/$tries)"
    i=$((i + 1))
    sleep 5
  done
  echo "[$service] health check timeout" >&2
  return 1
}

echo "[1/12] Setup dependency jars"
bash "$ROOT_DIR/pre_compose.sh" | tee "$LOG_DIR/pre_compose.log"

echo "[2/12] Ensure Python dependencies"
ensure_python_deps > >(tee "$LOG_DIR/python_deps.log") 2>&1

echo "[3/12] Start docker compose"
if docker compose -f "$ROOT_DIR/docker-compose.yaml" ps --format json >/dev/null 2>&1; then
  docker compose -f "$ROOT_DIR/docker-compose.yaml" up -d --build | tee "$LOG_DIR/compose_up.log"
else
  echo "docker compose is not available in this environment" >&2
  exit 1
fi

echo "[4/13] Wait for core service health"
for svc in minio kafka metastore-db hive-metastore spark-master spark-thrift forest-ui; do
  wait_for_health "$svc"
done

echo "[5/13] Create Kafka topics"
bash "$ROOT_DIR/kafka/create_topics.sh" "kafka:29092" | tee "$LOG_DIR/kafka_topics.log"

echo "[6/13] Apply SQL bootstrap"
retry 3 bash "$ROOT_DIR/post_compose.sh" | tee "$LOG_DIR/post_compose.log"

echo "[7/13] Run pre-ingest generation"
"$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/pre_ingest/sensor_pre_ingest.py" --hours $((24 * 365)) --start-days-ago 365 | tee "$LOG_DIR/pre_ingest_sensor.log"

echo "[8/13] Run transmission jobs (no MQTT)"
SENSOR_MAX_EVENTS="${SENSOR_MAX_EVENTS:-20000}"
SENSOR_TX_TIMEOUT_SEC="${SENSOR_TX_TIMEOUT_SEC:-900}"
PYTHONUNBUFFERED=1 "$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/transmission/weather_batch_loader.py" --days 365 | tee "$LOG_DIR/transmission_weather.log"
PYTHONUNBUFFERED=1 "$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/transmission/satellite_batch_loader.py" --days 365 | tee "$LOG_DIR/transmission_satellite.log"
PYTHONUNBUFFERED=1 "$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/transmission/notes_images_batch_loader.py" --days 365 | tee "$LOG_DIR/transmission_notes_images.log"
echo "Starting sensor Kafka transmission (max_events=$SENSOR_MAX_EVENTS, timeout=${SENSOR_TX_TIMEOUT_SEC}s)" | tee "$LOG_DIR/transmission_sensor.log"
if ! timeout "$SENSOR_TX_TIMEOUT_SEC" env PYTHONUNBUFFERED=1 "$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/transmission/sensor_kafka_transmitter.py" --kafka-broker localhost:9092 --topic forest_sensor_events --max-events "$SENSOR_MAX_EVENTS" | tee -a "$LOG_DIR/transmission_sensor.log"; then
  echo "Sensor transmission timed out or failed after ${SENSOR_TX_TIMEOUT_SEC}s. Check $LOG_DIR/transmission_sensor.log" | tee -a "$LOG_DIR/transmission_sensor.log"
  exit 1
fi

if grep -q "simulated_no_kafka_client" "$ROOT_DIR/ingest/ingest/output/ingestion_runtime_status.jsonl"; then
  echo "kafka-python missing; attempting install for real Kafka transmission" | tee -a "$LOG_DIR/transmission_sensor.log"

  if [ ${#PIP_CMD[@]} -gt 0 ]; then
    "${PIP_CMD[@]}" install -r "$ROOT_DIR/ingest/ingest/transmission/requirements.txt" | tee -a "$LOG_DIR/transmission_sensor.log"
    "$PYTHON_BIN" "$ROOT_DIR/ingest/ingest/transmission/sensor_kafka_transmitter.py" --kafka-broker localhost:9092 --topic forest_sensor_events --max-events "$SENSOR_MAX_EVENTS" | tee -a "$LOG_DIR/transmission_sensor.log"
  else
    echo "pip is unavailable for $PYTHON_BIN; keep simulated transmission mode" | tee -a "$LOG_DIR/transmission_sensor.log"
  fi
fi

echo "[9/13] Load ingest outputs to Bronze tables"
docker cp "$ROOT_DIR/spark/jobs/." spark-master:/opt/spark/jobs/
docker cp "$ROOT_DIR/ingest/ingest/output/." spark-master:/opt/spark/ingest-output/
docker exec spark-master /opt/spark/bin/spark-submit --master spark://spark-master:7077 /opt/spark/jobs/transforms/load_bronze_from_files.py --input-dir /opt/spark/ingest-output | tee "$LOG_DIR/load_bronze_submit.log"

echo "[10/13] Run Bronze -> Silver -> Gold transforms"
docker exec spark-master /opt/spark/bin/spark-submit --master spark://spark-master:7077 /opt/spark/jobs/transforms/run_transforms.py | tee "$LOG_DIR/run_transforms.log"

echo "[11/13] Run quality checks"
docker exec spark-master /opt/spark/bin/spark-submit --master spark://spark-master:7077 /opt/spark/jobs/quality/run_quality_checks.py | tee "$LOG_DIR/quality_checks.log"

echo "[12/13] Sync Gold -> SQLite serving cache"
"$PYTHON_BIN" -c "import pandas, pyhive" >/dev/null 2>&1 || {
  echo "bridge deps missing in active python: $PYTHON_BIN" | tee "$LOG_DIR/gold_to_sqlite.log"
  ensure_python_deps >> "$LOG_DIR/gold_to_sqlite.log" 2>&1
}
"$PYTHON_BIN" "$ROOT_DIR/app/bridge/gold_to_sqlite.py" --db "$ROOT_DIR/app/data/forest_demo.db" --host localhost --port 9110 --username spark --database default --auth NONE | tee -a "$LOG_DIR/gold_to_sqlite.log"

echo "[13/13] Validation queries and log summary"
docker exec spark-master /opt/spark/bin/spark-sql -f /sql/05_validation.sql | tee "$LOG_DIR/validation_sql.log"
docker compose -f "$ROOT_DIR/docker-compose.yaml" ps | tee "$LOG_DIR/compose_ps.log"

echo "Demo pipeline completed. Logs in $LOG_DIR"
