#!/bin/sh
set -e

# Wait for MinIO to be ready and set alias
until (/usr/bin/mc alias set local http://minio:9000 minio minio12345); do
  sleep 2
done

# Main bucket (use consistently in Spark as s3a://lakehouse/...)
/usr/bin/mc mb -p local/lakehouse || true

# Lakehouse layers (prefixes)
/usr/bin/mc mb -p local/lakehouse/bronze || true
/usr/bin/mc mb -p local/lakehouse/silver || true
/usr/bin/mc mb -p local/lakehouse/gold || true

# Streaming checkpoints
/usr/bin/mc mb -p local/lakehouse/checkpoints || true

# (Optional) raw objects (images, rasters, etc.)
/usr/bin/mc mb -p local/lakehouse/raw || true
/usr/bin/mc mb -p local/lakehouse/raw/field_images || true
/usr/bin/mc mb -p local/lakehouse/raw/satellite || true

# Marker files so MinIO UI shows folders even before data exists
/usr/bin/mc cp /dev/null local/lakehouse/bronze/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/silver/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/gold/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/checkpoints/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/raw/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/raw/field_images/.keep || true
/usr/bin/mc cp /dev/null local/lakehouse/raw/satellite/.keep || true

# Public download (demo only; do NOT enable in production)
/usr/bin/mc anonymous set download local/lakehouse || true

echo "MinIO bucket lakehouse ready (bronze/silver/gold/checkpoints/raw)"