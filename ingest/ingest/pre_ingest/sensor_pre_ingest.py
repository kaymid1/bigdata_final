import argparse
import csv
import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from runtime_status import append_runtime_status


BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = BASE_DIR / "config"
OUTPUT_DIR = BASE_DIR / "output"

CATALOG_PATH = CONFIG_DIR / "sensor_catalog.csv"
PRE_INGEST_PATH = OUTPUT_DIR / "sensor_pre_ingest.jsonl"


def load_sensor_catalog(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def seasonality_factor(day_of_year: int) -> float:
    return math.sin((2 * math.pi * day_of_year) / 365.0)


def normalize_value(sensor_role: str, base: float) -> tuple[float, str, str]:
    if sensor_role == "temperature":
        value = max(15.0, min(45.0, base))
        return round(value, 2), "temperature_c", "C"
    if sensor_role == "humidity":
        value = max(20.0, min(98.0, base))
        return round(value, 2), "humidity_pct", "%"
    value = max(5.0, min(85.0, base))
    return round(value, 2), "soil_moisture_pct", "%"


def build_events(start_dt: datetime, hours: int, catalog: list[dict]) -> list[dict]:
    events: list[dict] = []
    dry_plots = {"P04", "P08", "P12", "P20", "P24"}
    disease_plots = {"P07", "P13", "P18"}

    for h in range(hours):
        event_ts = start_dt + timedelta(hours=h)
        day_factor = seasonality_factor(event_ts.timetuple().tm_yday)

        for sensor in catalog:
            plot_id = sensor["plot_id"]
            sensor_id = sensor["sensor_id"]
            role = sensor["sensor_role"]

            seed = random.Random(f"{plot_id}-{sensor_id}-{event_ts.isoformat()}")
            base_temp = 28.0 + 6.5 * day_factor + seed.uniform(-2.0, 2.2)
            base_hum = 72.0 - 8.0 * day_factor + seed.uniform(-3.0, 3.0)
            base_soil = 44.0 - 7.0 * day_factor + seed.uniform(-4.0, 3.5)

            if plot_id in dry_plots:
                base_soil -= 10.0
                base_temp += 2.3
            if plot_id in disease_plots:
                base_hum += 5.0

            anomaly_boost = 0.0
            if event_ts.day % 29 == 0 and role == "temperature":
                anomaly_boost = 7.5
            if event_ts.day % 31 == 0 and role == "soil_moisture":
                anomaly_boost = -12.0

            if role == "temperature":
                raw_value = base_temp + anomaly_boost
            elif role == "humidity":
                raw_value = base_hum + anomaly_boost
            else:
                raw_value = base_soil + anomaly_boost

            value, sensor_type, unit = normalize_value(role, raw_value)
            source_event_id = f"{sensor_id}-{int(event_ts.timestamp())}"

            quality_gate_status = "accepted"
            quality_gate_reason = "within_expected_range"
            if sensor_type == "temperature_c" and (value < 16 or value > 42):
                quality_gate_status = "watch"
                quality_gate_reason = "temperature_outlier"
            if sensor_type == "soil_moisture_pct" and value < 10:
                quality_gate_status = "watch"
                quality_gate_reason = "soil_moisture_low"

            payload = {
                "source_event_id": source_event_id,
                "event_ts": event_ts.replace(microsecond=0).isoformat(),
                "plot_id": plot_id,
                "sensor_id": sensor_id,
                "sensor_type": sensor_type,
                "value": value,
                "unit": unit,
            }

            envelope = {
                "pre_ingest_id": str(uuid4()),
                "source_type": "sensor_pre_ingest",
                "source_event_id": source_event_id,
                "event_ts": payload["event_ts"],
                "event_date": event_ts.date().isoformat(),
                "plot_id": plot_id,
                "sensor_id": sensor_id,
                "sensor_type": sensor_type,
                "payload_json": json.dumps(payload, ensure_ascii=False),
                "quality_gate_status": quality_gate_status,
                "quality_gate_reason": quality_gate_reason,
                "lineage_json": json.dumps(
                    {
                        "generator": "sensor_pre_ingest.py",
                        "schema_version": 1,
                        "catalog": "sensor_catalog.csv",
                    },
                    ensure_ascii=False,
                ),
                "created_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            }
            events.append(envelope)
    return events


def write_events(events: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in events:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate pre-ingest sensor envelope data")
    parser.add_argument("--hours", type=int, default=24 * 30, help="History horizon in hours")
    parser.add_argument(
        "--start-days-ago",
        type=int,
        default=365,
        help="How many days ago the generated timeline starts",
    )
    args = parser.parse_args()

    catalog = load_sensor_catalog(CATALOG_PATH)
    start_dt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(days=args.start_days_ago)
    events = build_events(start_dt, args.hours, catalog)
    write_events(events, PRE_INGEST_PATH)

    latest_event_ts = events[-1]["event_ts"] if events else None
    throughput_per_min = (len(events) / max(args.hours * 60, 1))
    append_runtime_status(
        component="pre_ingest_sensor",
        state="running",
        throughput_per_min=throughput_per_min,
        lag_seconds=0,
        last_event_ts=latest_event_ts,
        error_count=0,
        details={"events_generated": len(events), "hours": args.hours},
    )

    print(f"Wrote {len(events)} pre-ingest events to {PRE_INGEST_PATH}")


if __name__ == "__main__":
    main()
