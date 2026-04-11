---
name: forest-monitoring-frontend
description: Build and refine the Streamlit frontend for the Quang Nam forest monitoring demo in this repository. Use when Codex needs to design or implement dashboard screens, pydeck map views, SQLite-backed demo data flows, KPI cards, realtime forest health indicators, feature-store exploration, or a reusable SQL client wrapper for the app.
---

# Forest Monitoring Frontend

Build a focused frontend for the existing `Streamlit` app in this repo. Favor practical screens, fake-but-plausible demo data, and clear separation between data access, transformation, and presentation.

## Workflow

1. Inspect the current app before changing the UI.
2. Read [`references/project-brief.md`](./references/project-brief.md) for the intended product scope.
3. Read [`references/data-shape.md`](./references/data-shape.md) when planning SQLite tables, dummy records, or chart inputs.
4. Keep the stack aligned with the repo unless the user explicitly asks to replace it. The current app uses `streamlit`, `pandas`, `pydeck`, and SQL access from Python.
5. Extract database access into one wrapper module when more than one screen queries data. Avoid scattering raw connection logic across multiple files.

## Implementation Rules

- Preserve `Streamlit` as the default UI runtime.
- Prefer a multi-section dashboard in one app first; split into pages only when the file becomes hard to maintain.
- Model the UI around three demo views:
  1. forest map over time
  2. realtime forest health score and regional metrics
  3. feature store explorer
- Use `pydeck` for the map view when geospatial data is needed.
- If there is no precise GIS source yet, use a bounded demo geometry and clearly label it as simulated.
- Use SQLite for local demo data and seed enough records to make charts, filters, and drill-downs credible.
- Keep dummy data internally consistent across sensors, zones, timestamps, and aggregate scores.
- Prefer small data-access functions that return `pandas.DataFrame` objects ready for rendering.
- Add comments only where the data transformation is not obvious.

## Screen Guidance

### 1. Forest Map Timeline

- Center the map on Quang Nam and emphasize the Bac Tra My / acacia forest scenario.
- Show time progression with a date slider or playback control.
- Render management cells or zones as polygons when possible; fall back to point markers if geometry is unavailable.
- Encode health state with color, and make deterioration visually obvious.
- Include a compact side panel with selected-zone summary, latest sensor readings, and trend deltas.

### 2. Realtime Health Dashboard

- Start with one top-line health score for the forest area.
- Break the score down into a few interpretable indicators such as soil moisture, canopy temperature, rainfall, fire risk, and connectivity or sensor freshness.
- Show current status, short trend, and alert severity together.
- Prefer a layout that lets an operator scan anomalies in a few seconds.

### 3. Feature Store Explorer

- Show the feature list as a searchable table with data type, grain, freshness, source, and description.
- Provide one detail panel for the selected feature with sample values and downstream usage.
- Make it easy to distinguish raw sensor features, derived features, and aggregate labels.

## Data and Architecture Guidance

- When the user asks for DB design, create a simple local gold-layer schema first, then backfill dummy data.
- Represent the 1 hectare area as a manageable number of cells for demo purposes. Favor a small grid that reads well on screen over a physically exact simulation.
- Keep one table for sensor events, one for zone snapshots, one for health summaries, and one for feature catalog metadata unless the user asks for a different shape.
- Expose SQL reads through a dedicated client or repository class so the connection settings live in one place.
- If the current query path targets Spark Thrift, keep that path intact and add a SQLite path behind the same wrapper only when needed for demo mode.

## Output Expectations

- Deliver runnable code, not only mock descriptions.
- Keep the visual language operational and data-dense rather than marketing-oriented.
- When exact requirements are missing, make a concrete assumption, implement it, and label the assumption in code comments or a brief note to the user.
