# Project Brief

Use this skill for the Big Data UI demo described in `tasks.md`.

## Product Goal

Build a frontend demo for a forest-monitoring system focused on Quang Nam, especially the Bac Tra My acacia-forest scenario.

## Requested Screens

Create three primary views:

1. A map view that shows the forest state over time.
2. A realtime health-score view with indicators by area.
3. A feature-store view for the modeled data.

## Constraints and Expectations

- Estimate the amount and type of data needed to make the UI feel realistic before full backend integration exists.
- Design the screens first.
- Design a local SQLite database as the demo gold layer.
- Seed dummy data after the schema is clear.
- Treat the map as the hardest part and choose a display approach that still works well without final GIS assets.
- Create a dedicated SQL client wrapper so data access is centralized instead of spread across many functions.

## Practical Interpretation

When requirements are incomplete, optimize for a credible operational demo:

- believable metrics
- obvious status changes
- clean drill-downs from summary to zone detail
- enough sample data for filters, charts, and tables
