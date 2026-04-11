-- ==========================================
-- VALIDATION QUERIES
-- ==========================================

-- 1) Plot and sensor cardinality checks
SELECT COUNT(*) AS plot_count FROM lakehouse_silver.dim_plots;
SELECT COUNT(DISTINCT device_id) AS sensor_count FROM lakehouse_silver.sensor_readings;

-- 2) Date coverage checks
SELECT MIN(date) AS min_date, MAX(date) AS max_date, COUNT(*) AS rows_cnt
FROM lakehouse_gold.map_plot_index_daily;

SELECT MIN(date) AS min_feature_date, MAX(date) AS max_feature_date, COUNT(*) AS feature_rows
FROM lakehouse_gold.features_plot_daily;

-- 3) Runtime status checks
SELECT component, state, throughput_per_min, lag_seconds, status_ts
FROM lakehouse_gold.ingestion_runtime_status
ORDER BY status_ts DESC;

-- 4) Event availability
SELECT event_type, COUNT(*) AS cnt
FROM lakehouse_gold.map_events
GROUP BY event_type
ORDER BY cnt DESC;

-- 5) Data quality runs summary
SELECT dataset_name, status, run_ts
FROM lakehouse_gold.data_quality_runs
ORDER BY run_ts DESC;
