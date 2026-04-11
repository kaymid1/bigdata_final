-- ==========================================
-- TRANSFORM SKELETON: BRONZE -> SILVER -> GOLD
-- ==========================================
-- This file is safe to execute repeatedly. Heavy lifting is handled by
-- spark/jobs/transforms/run_transforms.py, while this SQL keeps key serving
-- contracts in one place for operators.

-- Keep latest runtime status in Silver
INSERT OVERWRITE lakehouse_silver.ingestion_runtime_status_latest
SELECT
  component,
  status_ts,
  state,
  throughput_per_min,
  lag_seconds,
  last_event_ts,
  error_count,
  details_json
FROM (
  SELECT
    component,
    status_ts,
    state,
    throughput_per_min,
    lag_seconds,
    last_event_ts,
    error_count,
    details_json,
    ROW_NUMBER() OVER (PARTITION BY component ORDER BY status_ts DESC) AS rn
  FROM lakehouse_bronze.ingestion_runtime_status
) x
WHERE rn = 1;

-- Publish runtime status to Gold serving table
INSERT OVERWRITE lakehouse_gold.ingestion_runtime_status
SELECT *
FROM lakehouse_silver.ingestion_runtime_status_latest;
