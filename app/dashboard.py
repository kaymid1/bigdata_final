import os
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium

from data_access import ForestDemoRepository
from seed_demo_db import DEFAULT_DB_PATH, ensure_demo_database


st.set_page_config(
    page_title="Quang Nam Forest Command Center",
    page_icon="🌲",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(137, 178, 122, 0.18), transparent 30%),
                radial-gradient(circle at top right, rgba(74, 111, 61, 0.16), transparent 26%),
                linear-gradient(180deg, #07140d 0%, #0c1d15 38%, #11281d 100%);
            color: #edf5ee;
        }
        [data-testid="stHeader"] {
            background: rgba(7, 20, 13, 0.68);
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(12, 29, 21, 0.96), rgba(9, 23, 16, 0.98));
            border-right: 1px solid rgba(155, 196, 137, 0.14);
        }
        .hero {
            padding: 1.35rem 1.5rem;
            border-radius: 22px;
            border: 1px solid rgba(164, 199, 143, 0.16);
            background: linear-gradient(135deg, rgba(27, 64, 42, 0.92), rgba(19, 39, 28, 0.88));
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.22);
            margin-bottom: 1rem;
        }
        .hero h1 {
            margin: 0;
            font-size: 2.2rem;
            color: #f4fbf0;
        }
        .hero p {
            margin: 0.45rem 0 0 0;
            color: #c8dbc8;
            line-height: 1.5;
        }
        .context-pill {
            display: inline-block;
            margin-right: 0.45rem;
            margin-top: 0.65rem;
            padding: 0.32rem 0.7rem;
            border-radius: 999px;
            background: rgba(184, 215, 160, 0.14);
            border: 1px solid rgba(184, 215, 160, 0.16);
            color: #dfeede;
            font-size: 0.84rem;
        }
        .mini-card {
            padding: 0.9rem 1rem;
            border-radius: 18px;
            border: 1px solid rgba(174, 209, 150, 0.14);
            background: rgba(16, 39, 28, 0.82);
            min-height: 132px;
        }
        .mini-card .label {
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #9cc08c;
        }
        .mini-card .value {
            font-size: 1.9rem;
            font-weight: 700;
            margin-top: 0.25rem;
            color: #f0f9ec;
        }
        .mini-card .note {
            margin-top: 0.5rem;
            color: #c2d4c0;
            font-size: 0.9rem;
        }
        .legend {
            display: flex;
            gap: 0.8rem;
            flex-wrap: wrap;
            margin-top: 0.25rem;
            margin-bottom: 0.5rem;
        }
        .legend-item {
            display: flex;
            align-items: center;
            gap: 0.45rem;
            color: #d6e6d6;
            font-size: 0.87rem;
        }
        .legend-swatch {
            width: 12px;
            height: 12px;
            border-radius: 3px;
            display: inline-block;
        }
        div[data-testid="stMetric"] {
            background: rgba(17, 40, 29, 0.78);
            border: 1px solid rgba(174, 209, 150, 0.12);
            padding: 1rem;
            border-radius: 18px;
        }
        div[data-testid="stMetric"] label {
            color: #a7c698;
        }
        .section-note {
            color: #cad9c7;
            font-size: 0.92rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def get_repository(db_path: str) -> ForestDemoRepository:
    return ForestDemoRepository(db_path)


def format_status(status: str) -> str:
    return {
        "healthy": "Healthy",
        "warning": "Watch",
        "critical": "Critical",
    }.get(status, status.title())


def render_mini_card(label: str, value: str, note: str) -> None:
    st.markdown(
        f"""
        <div class="mini-card">
            <div class="label">{label}</div>
            <div class="value">{value}</div>
            <div class="note">{note}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def rgb_to_hex(color: list[int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(color[0], color[1], color[2])


def build_folium_map(map_df, events_df, zone_focus, map_mode: str) -> folium.Map:
    location = [float(zone_focus["centroid_lat"]), float(zone_focus["centroid_lng"])]
    tile_layer = "CartoDB positron"
    map_kwargs = {"zoom_start": 18, "control_scale": True, "prefer_canvas": True}
    if map_mode == "Satellite":
        forest_map = folium.Map(location=location, tiles=None, **map_kwargs)
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri WorldImagery",
            name="Satellite",
            overlay=False,
            control=False,
        ).add_to(forest_map)
    else:
        forest_map = folium.Map(location=location, tiles=tile_layer, **map_kwargs)

    for row in map_df.itertuples():
        polygon = [[point[1], point[0]] for point in row.polygon]
        tooltip = (
            f"{row.zone_name}<br>"
            f"Health: {row.health_score:.1f}<br>"
            f"Status: {row.status_label}<br>"
            f"NDVI: {row.ndvi_mean:.3f}<br>"
            f"Soil: {row.soil_moisture_pct:.1f}%"
        )
        folium.Polygon(
            locations=polygon,
            color="#f1f5ee",
            weight=2,
            fill=True,
            fill_color=rgb_to_hex(row.fill_color),
            fill_opacity=0.58 if map_mode == "Satellite" else 0.68,
            tooltip=tooltip,
        ).add_to(forest_map)

    for event in events_df.itertuples():
        color = "#f25c54" if event.severity == "high" else "#f3ac3d" if event.severity == "medium" else "#5bc28c"
        folium.CircleMarker(
            location=[event.lat, event.lon],
            radius=6,
            color="#fff7ef",
            weight=1.5,
            fill=True,
            fill_color=color,
            fill_opacity=0.95,
            tooltip=f"{event.zone_name}<br>{event.title}<br>{event.severity.title()}",
        ).add_to(forest_map)

    return forest_map


def render_map_tab(
    repo: ForestDemoRepository,
    selected_date: str,
    selected_zone: str,
    zone_options: dict[str, str],
    map_mode: str,
) -> None:
    map_df = repo.get_map_snapshot(selected_date)
    events_df = repo.get_map_events(selected_date)
    zone_detail = repo.get_zone_snapshot(selected_zone, selected_date)
    zone_trend = repo.get_zone_daily_trend(selected_zone, days=14)
    latest_sensor = repo.get_zone_latest_sensor(selected_zone)

    if map_df.empty or zone_detail.empty:
        st.info("No map data available for the selected date.")
        return

    selected_zone_name = zone_options[selected_zone]
    zone_focus = map_df.loc[map_df["zone_id"] == selected_zone].iloc[0]

    left_col, right_col = st.columns([2.15, 1.0], gap="large")
    with left_col:
        st.markdown("#### Forest Map by Time")
        st.markdown(
            '<div class="section-note">5x5 plot overlay for the 1 ha Bac Tra My AOI. Colors and alerts are served from lakehouse Gold outputs through the local serving cache.</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="legend">
                <div class="legend-item"><span class="legend-swatch" style="background:#469f57"></span>Healthy</div>
                <div class="legend-item"><span class="legend-swatch" style="background:#f1b33f"></span>Watch</div>
                <div class="legend-item"><span class="legend-swatch" style="background:#d84e40"></span>Critical</div>
                <div class="legend-item"><span class="legend-swatch" style="background:#f25c54"></span>Alert Event</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st_folium(
            build_folium_map(map_df, events_df, zone_focus, map_mode),
            use_container_width=True,
            height=500,
            returned_objects=[],
        )

        table_df = map_df[
            [
                "zone_name",
                "status_label",
                "health_score",
                "ndvi_mean",
                "soil_moisture_pct",
                "fire_risk_score",
                "latest_event_title",
            ]
        ].rename(
            columns={
                "zone_name": "Zone",
                "status_label": "Status",
                "health_score": "Health",
                "ndvi_mean": "NDVI",
                "soil_moisture_pct": "Soil %",
                "fire_risk_score": "Fire Risk",
                "latest_event_title": "Latest Alert",
            }
        )
        st.dataframe(table_df, use_container_width=True, hide_index=True)

    with right_col:
        st.markdown(f"#### {selected_zone_name}")
        detail = zone_detail.iloc[0]
        previous_health = None
        if len(zone_trend) > 1:
            previous_health = zone_trend.iloc[-2]["health_score"]
        health_delta = (
            f"{detail['health_score'] - previous_health:+.1f} pts"
            if previous_health is not None
            else "Baseline window"
        )
        st.metric("Zone Health", f"{detail['health_score']:.1f}", delta=health_delta)
        stat_cols = st.columns(2)
        with stat_cols[0]:
            render_mini_card(
                "Soil moisture",
                f"{detail['soil_moisture_pct']:.1f}%",
                f"Water stress {detail['water_stress_score']:.0f}/100",
            )
        with stat_cols[1]:
            render_mini_card(
                "Vegetation",
                f"{detail['ndvi_mean']:.2f}",
                f"EVI {detail['evi_mean']:.2f} | {format_status(detail['status'])}",
            )
        st.markdown("")
        stat_cols = st.columns(2)
        with stat_cols[0]:
            render_mini_card(
                "Fire risk",
                f"{detail['fire_risk_score']:.0f}",
                f"Air {detail['air_temp_c']:.1f}°C | Humidity {detail['humidity_pct']:.0f}%",
            )
        with stat_cols[1]:
            freshness = "stale" if latest_sensor.empty else f"{int(latest_sensor.iloc[0]['freshness_minutes'])} min old"
            render_mini_card("Sensor freshness", freshness, f"Primary node {detail['sensor_id']}")

        if not zone_trend.empty:
            trend_df = zone_trend.set_index("snapshot_date")[["health_score", "fire_risk_score", "water_stress_score"]]
            st.markdown("##### 14-Day Trend")
            st.line_chart(trend_df, height=220, use_container_width=True)

        recent_events = repo.get_map_events(selected_date, zone_id=selected_zone)
        st.markdown("##### Zone Alerts")
        if recent_events.empty:
            st.success("No alert events on the selected date for this zone.")
        else:
            st.dataframe(
                recent_events[["event_ts", "event_type", "severity", "title"]].rename(
                    columns={
                        "event_ts": "Timestamp",
                        "event_type": "Type",
                        "severity": "Severity",
                        "title": "Title",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )


def render_realtime_tab(
    repo: ForestDemoRepository,
    selected_zone: str,
    zone_options: dict[str, str],
) -> None:
    latest_summary = repo.get_latest_overview().iloc[0]
    forest_trend = repo.get_forest_daily_trend(days=14)
    realtime_zone = repo.get_zone_realtime(selected_zone, hours=48)
    freshness_df = repo.get_sensor_freshness()
    ranking_df = repo.get_zone_ranking()
    alert_df = repo.get_recent_alerts(days=4)

    st.markdown("#### Forest Health Score Realtime")
    st.markdown(
        '<div class="section-note">Near-realtime sensor flow is simulated from hourly telemetry. Two sensors are intentionally stale so operator workflows and freshness monitoring are visible.</div>',
        unsafe_allow_html=True,
    )

    metric_cols = st.columns(5)
    metric_cols[0].metric(
        "Overall Forest Health",
        f"{latest_summary['overall_health_score']:.1f}",
        delta=f"{latest_summary['overall_health_score'] - forest_trend.iloc[-2]['overall_health_score']:+.1f} vs yesterday",
    )
    metric_cols[1].metric(
        "Active Sensors",
        f"{int(latest_summary['active_sensor_count'])}",
        delta=f"-{int(latest_summary['stale_sensor_count'])} stale",
    )
    metric_cols[2].metric(
        "Critical Zones",
        f"{int(latest_summary['critical_zone_count'])}",
        delta=f"{int(latest_summary['warning_zone_count'])} watch zones",
    )
    metric_cols[3].metric(
        "Avg Soil Moisture",
        f"{latest_summary['avg_soil_moisture_pct']:.1f}%",
        delta=f"{latest_summary['avg_rainfall_mm']:.1f} mm rain",
    )
    metric_cols[4].metric(
        "Avg Fire Risk",
        f"{latest_summary['avg_fire_risk_score']:.0f}",
        delta=f"{int(latest_summary['fire_alert_zone_count'])} zones above threshold",
    )

    top_col, side_col = st.columns([1.45, 0.95], gap="large")
    with top_col:
        forest_plot = forest_trend.set_index("summary_date")[["overall_health_score", "avg_ndvi", "avg_fire_risk_score"]]
        st.markdown("##### Forest Trend Window")
        st.line_chart(forest_plot, height=260, use_container_width=True)

        st.markdown(f"##### Hourly Telemetry: {zone_options[selected_zone]}")
        if realtime_zone.empty:
            st.warning("No realtime sensor data available for the selected zone.")
        else:
            signal_plot = realtime_zone.set_index("recorded_at")[["soil_moisture_pct", "air_temp_c", "humidity_pct", "fire_risk_score"]]
            st.line_chart(signal_plot, height=260, use_container_width=True)

    with side_col:
        st.markdown("##### Zone Health Ranking")
        st.dataframe(
            ranking_df[["zone_name", "status_label", "health_score", "fire_risk_score"]].rename(
                columns={
                    "zone_name": "Zone",
                    "status_label": "Status",
                    "health_score": "Health",
                    "fire_risk_score": "Fire Risk",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("##### Active Alerts")
        if alert_df.empty:
            st.success("No alerts in the last 4 days.")
        else:
            st.dataframe(
                alert_df[["event_ts", "zone_name", "event_type", "severity", "title"]].rename(
                    columns={
                        "event_ts": "Timestamp",
                        "zone_name": "Zone",
                        "event_type": "Type",
                        "severity": "Severity",
                        "title": "Title",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    freshness_col, drill_col = st.columns([0.9, 1.1], gap="large")
    with freshness_col:
        st.markdown("##### Sensor Freshness")
        st.dataframe(
            freshness_df[["zone_name", "sensor_id", "latest_recorded_at", "freshness_minutes", "battery_pct", "signal_strength", "state"]].rename(
                columns={
                    "zone_name": "Zone",
                    "sensor_id": "Sensor",
                    "latest_recorded_at": "Latest Record",
                    "freshness_minutes": "Freshness (min)",
                    "battery_pct": "Battery %",
                    "signal_strength": "Signal",
                    "state": "State",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
    with drill_col:
        st.markdown(f"##### 7-Day Daily Rollup: {zone_options[selected_zone]}")
        daily_drilldown = repo.get_zone_daily_trend(selected_zone, days=7)
        if daily_drilldown.empty:
            st.info("No daily rollup available.")
        else:
            drill_plot = daily_drilldown.set_index("snapshot_date")[["health_score", "ndvi_mean", "soil_moisture_pct"]]
            st.line_chart(drill_plot, height=280, use_container_width=True)


def render_feature_store_tab(
    repo: ForestDemoRepository,
    selected_zone: str,
    zone_options: dict[str, str],
) -> None:
    feature_catalog = repo.get_feature_catalog()
    group_options = ["All"] + feature_catalog["feature_group"].drop_duplicates().tolist()

    filter_col, feature_col = st.columns([0.62, 0.38], gap="large")
    with filter_col:
        st.markdown("#### Feature Store")
        st.markdown(
            '<div class="section-note">This catalog is designed like a lightweight feature registry: each feature declares grain, freshness, source table, sample value, and downstream usage for ML/analytics.</div>',
            unsafe_allow_html=True,
        )
        search_term = st.text_input("Search feature", placeholder="ndvi, fire, moisture, anomaly...")
        feature_group = st.selectbox("Feature group", group_options)
        only_serving_ready = st.toggle("Serving-ready only", value=False)
        filtered_catalog = repo.get_feature_catalog(
            search_term=search_term,
            feature_group=feature_group,
            serving_ready_only=only_serving_ready,
        )

        st.dataframe(
            filtered_catalog[["feature_name", "feature_group", "dtype", "grain", "freshness", "source_table", "serving_ready"]].rename(
                columns={
                    "feature_name": "Feature",
                    "feature_group": "Group",
                    "dtype": "Type",
                    "grain": "Grain",
                    "freshness": "Freshness",
                    "source_table": "Source",
                    "serving_ready": "Serving Ready",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

        group_counts = filtered_catalog.groupby("feature_group")["feature_name"].count().rename("count")
        if not group_counts.empty:
            st.markdown("##### Feature Group Mix")
            st.bar_chart(group_counts, height=180, use_container_width=True)

    with feature_col:
        if filtered_catalog.empty:
            st.info("No feature matches the current filters.")
            return

        selected_feature = st.selectbox("Feature detail", filtered_catalog["feature_name"].tolist())
        feature_detail = repo.get_feature_detail(selected_feature)
        if feature_detail.empty:
            st.warning("Feature metadata is unavailable.")
            return

        detail = feature_detail.iloc[0]
        st.metric("Serving Status", detail["serving_ready"])
        render_mini_card("Grain", detail["grain"], f"Freshness {detail['freshness']}")
        render_mini_card("Source", detail["source_table"], f"Column {detail['source_column']}")
        render_mini_card("Usage", detail["downstream_use"], detail["description"])
        st.markdown(f"**Latest sample**: `{detail['sample_value']}`")

        sample_df = repo.get_feature_samples(selected_feature, selected_zone)
        if not sample_df.empty:
            st.markdown(f"##### Recent Samples: {zone_options[selected_zone]}")
            st.line_chart(sample_df.set_index("captured_at")[["value"]], height=180, use_container_width=True)
            st.dataframe(sample_df, use_container_width=True, hide_index=True)

        schema_tables = repo.get_schema_tables()
        selected_table = st.selectbox("SQLite schema explorer", schema_tables)
        st.markdown(f"##### Table Schema: `{selected_table}`")
        st.dataframe(repo.get_table_schema(selected_table), use_container_width=True, hide_index=True)


def main() -> None:
    inject_styles()

    db_path = Path(os.getenv("DEMO_DB_PATH", DEFAULT_DB_PATH))
    demo_mode = os.getenv("DEMO_MODE", "lakehouse")
    if demo_mode == "seed":
        ensure_demo_database(db_path, force=False)
    repo = get_repository(str(db_path))

    try:
        dates = repo.get_available_dates()
        zones = repo.get_zones()
    except Exception:
        if demo_mode == "lakehouse":
            st.error("Serving cache is not ready. Run run_lakehouse_demo.sh (or app/bridge/gold_to_sqlite.py) before opening the dashboard.")
        else:
            st.error("Demo database is unavailable. Re-run seed_demo_db.py.")
        return

    zone_options = dict(zip(zones["zone_id"], zones["zone_name"]))

    if not dates or zones.empty:
        st.error("Database is ready but no records were found.")
        return

    latest_overview_df = repo.get_latest_overview()
    if latest_overview_df.empty:
        st.error("No forest summary data found in serving cache.")
        return
    latest_overview = latest_overview_df.iloc[0]

    counts = repo.get_data_counts().iloc[0]

    st.markdown(
        f"""
        <div class="hero">
            <h1>Quang Nam Forest Command Center</h1>
            <p>Operational demo for a 1 ha acacia-forest block in Bac Tra My, Quang Nam. The UI reads from a SQLite serving cache synchronized from Delta Lakehouse Gold tables.</p>
            <span class="context-pill">{int(counts['zone_count'])} plots / zones</span>
            <span class="context-pill">{int(counts['snapshot_count'])} daily snapshots</span>
            <span class="context-pill">{int(counts['sensor_count'])} sensor rows</span>
            <span class="context-pill">Latest overall health {latest_overview['overall_health_score']:.1f}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.markdown("### Demo Controls")
        selected_date = st.select_slider("Snapshot date", options=dates, value=dates[-1])
        map_mode = st.segmented_control(
            "Map mode",
            options=["2D", "Satellite"],
            default="Satellite",
            help="Chon nen ban do sang 2D hoac anh ve tinh.",
        )
        selected_zone = st.selectbox(
            "Zone drill-down",
            zones["zone_id"].tolist(),
            format_func=lambda zone_id: zone_options[zone_id],
            index=7 if len(zones) > 7 else 0,
        )
        if st.button("Refresh simulated feed", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

        st.markdown("---")
        st.markdown("### Local Environment")
        st.caption(
            "Current infra ships MinIO, Kafka, Hive Metastore, Spark Master/Worker, and Spark Thrift. This UI adds a file-backed SQLite demo layer mounted into the Streamlit app."
        )
        st.markdown("### Grid Model")
        st.caption(
            "The 1 ha forest is modeled as a 5x5 grid (25 plots) with 3 sensors per plot (75 total). Runtime ingestion status is synchronized from the lakehouse pipeline."
        )

    runtime_df = repo.get_ingestion_runtime_status()

    overview_col, mock_col, db_col = st.columns([0.9, 1.1, 1.0], gap="large")
    with overview_col:
        render_mini_card(
            "Latest snapshot",
            selected_date,
            f"Healthy {int(latest_overview['healthy_zone_count'])} | Watch {int(latest_overview['warning_zone_count'])} | Critical {int(latest_overview['critical_zone_count'])}",
        )
    with mock_col:
        render_mini_card(
            "Lakehouse serving cache",
            f"{int(counts['event_count'])} event rows",
            f"Feature rows {int(counts['feature_count'])} with synchronized Gold outputs and runtime ingestion status.",
        )
    with db_col:
        render_mini_card(
            "Serving bridge",
            "Delta -> SQLite",
            "All UI reads use the repository wrapper while data is synchronized from Spark Thrift Gold tables.",
        )

    st.markdown("#### Ingestion Runtime Status")
    if runtime_df.empty:
        st.info("No ingestion runtime records available yet.")
    else:
        st.dataframe(
            runtime_df[["status_ts", "component", "state", "throughput_per_min", "lag_seconds", "error_count"]].rename(
                columns={
                    "status_ts": "Status TS",
                    "component": "Component",
                    "state": "State",
                    "throughput_per_min": "Throughput/min",
                    "lag_seconds": "Lag (s)",
                    "error_count": "Errors",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    tabs = st.tabs(["Forest Map by Time", "Forest Health Score Realtime", "Feature Store"])
    with tabs[0]:
        render_map_tab(repo, selected_date, selected_zone, zone_options, map_mode)
    with tabs[1]:
        render_realtime_tab(repo, selected_zone, zone_options)
    with tabs[2]:
        render_feature_store_tab(repo, selected_zone, zone_options)


if __name__ == "__main__":
    main()
