#!/bin/bash
set -euo pipefail

BROKER="${1:-kafka:29092}"
TOPICS=(
  "forest_sensor_events"
)

for topic in "${TOPICS[@]}"; do
  docker exec kafka /opt/kafka/bin/kafka-topics.sh \
    --bootstrap-server "$BROKER" \
    --create \
    --if-not-exists \
    --topic "$topic" \
    --partitions 3 \
    --replication-factor 1
  echo "Topic ready: $topic"
done
