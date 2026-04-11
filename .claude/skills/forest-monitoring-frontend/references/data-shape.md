# Suggested Data Shape

Use this reference when the task involves SQLite schema design, dummy-data generation, or chart input planning.

## Recommended Demo Tables

### `zones`

- `zone_id`
- `zone_name`
- `zone_type`
- `area_ha`
- `centroid_lat`
- `centroid_lng`
- `risk_level`

Use this for selectable cells or management areas on the map.

### `sensor_events`

- `event_id`
- `sensor_id`
- `zone_id`
- `recorded_at`
- `soil_moisture`
- `air_temp_c`
- `canopy_temp_c`
- `rainfall_mm`
- `humidity_pct`
- `battery_pct`
- `signal_strength`

Use this for raw time-series plots and latest-reading cards.

### `zone_health_snapshots`

- `snapshot_id`
- `zone_id`
- `snapshot_at`
- `health_score`
- `fire_risk_score`
- `water_stress_score`
- `vegetation_density_score`
- `anomaly_count`
- `status`

Use this for the map color scale and health trend charts.

### `forest_health_summary`

- `summary_at`
- `forest_name`
- `overall_health_score`
- `critical_zone_count`
- `warning_zone_count`
- `healthy_zone_count`
- `active_sensor_count`
- `stale_sensor_count`

Use this for top-line KPI cards.

### `feature_catalog`

- `feature_name`
- `feature_group`
- `dtype`
- `grain`
- `freshness`
- `source_table`
- `description`
- `sample_value`
- `serving_ready`

Use this for the feature-store explorer.

## Seeding Guidance

- Seed at least 7 to 30 days of timestamps so time filters are meaningful.
- Seed enough zones to make the map and tables feel like a real operational area.
- Keep aggregate scores consistent with the underlying sensor values.
- Make a few zones intentionally unhealthy so alerts, legends, and drill-down behavior are visible.
