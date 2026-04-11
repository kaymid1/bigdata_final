import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    from kafka import KafkaProducer
except Exception:
    KafkaProducer = None


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "output"
PRE_INGEST_PATH = OUTPUT_DIR / "sensor_pre_ingest.jsonl"
RUNTIME_STATUS_PATH = OUTPUT_DIR / "ingestion_runtime_status.jsonl"


def append_runtime_status(component: str, state: str, throughput_per_min: float, lag_seconds: int, last_event_ts: str | None, error_count: int, details: dict | None = None) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "component": component,
        "state": state,
        "throughput_per_min": float(throughput_per_min),
        "lag_seconds": int(lag_seconds),
        "last_event_ts": last_event_ts,
        "error_count": int(error_count),
        "details_json": json.dumps(details or {}, ensure_ascii=False),
    }
    with RUNTIME_STATUS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def read_pre_ingest(path: Path, max_events: int) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rows.append(json.loads(line))
            if max_events > 0 and len(rows) >= max_events:
                break
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Transmit pre-ingest sensor envelope data to Kafka")
    parser.add_argument("--input", type=Path, default=PRE_INGEST_PATH)
    parser.add_argument("--kafka-broker", default="localhost:9092")
    parser.add_argument("--topic", default="forest_sensor_events")
    parser.add_argument("--max-events", type=int, default=0, help="0 means send all events")
    parser.add_argument("--sleep-ms", type=int, default=0)
    args = parser.parse_args()

    print(
        f"Loading pre-ingest sensor data from {args.input} (max_events={args.max_events if args.max_events > 0 else 'all'})",
        flush=True,
    )
    rows = read_pre_ingest(args.input, args.max_events)
    print(f"Loaded {len(rows)} sensor events for transmission", flush=True)

    if not rows:
        append_runtime_status(
            component="transmission_sensor",
            state="idle",
            throughput_per_min=0.0,
            lag_seconds=0,
            last_event_ts=None,
            error_count=0,
            details={"message": "no rows found in pre-ingest input"},
        )
        print("No pre-ingest rows found")
        return

    if KafkaProducer is None:
        last_event_ts = rows[-1]["event_ts"] if rows else None
        append_runtime_status(
            component="transmission_sensor",
            state="simulated_no_kafka_client",
            throughput_per_min=0.0,
            lag_seconds=0,
            last_event_ts=last_event_ts,
            error_count=0,
            details={"message": "kafka-python is not installed; transmission simulated"},
        )
        print("kafka-python is not installed; simulated transmission status only")
        return

    print(f"Connecting Kafka producer to {args.kafka_broker} (topic={args.topic})", flush=True)
    producer = KafkaProducer(
        bootstrap_servers=args.kafka_broker,
        key_serializer=lambda v: v.encode("utf-8"),
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        request_timeout_ms=30000,
        max_block_ms=30000,
        retries=3,
    )
    print("Kafka producer connected", flush=True)

    start = time.time()
    error_count = 0
    last_event_ts = None
    progress_every = max(1, min(1000, max(1, len(rows) // 10)))

    for idx, row in enumerate(rows, start=1):
        try:
            payload = json.loads(row["payload_json"])
            message = {
                "source": "pre_ingest",
                "message_ts": row["event_ts"],
                "source_event_id": row["source_event_id"],
                "pre_ingest_id": row["pre_ingest_id"],
                "device_id": row["sensor_id"],
                "plot_id": row["plot_id"],
                "sensor_type": payload["sensor_type"],
                "value": payload["value"],
                "unit": payload["unit"],
                "raw_payload": row["payload_json"],
            }
            producer.send(args.topic, key=row["source_event_id"], value=message).get(timeout=10)
            last_event_ts = row["event_ts"]
        except Exception as exc:
            error_count += 1
            if error_count <= 5:
                print(f"Transmission error at idx={idx}: {exc}", flush=True)

        if args.sleep_ms > 0:
            time.sleep(args.sleep_ms / 1000)

        if idx % progress_every == 0 or idx == len(rows):
            elapsed_min = max((time.time() - start) / 60.0, 1e-6)
            throughput = idx / elapsed_min
            append_runtime_status(
                component="transmission_sensor",
                state="running",
                throughput_per_min=throughput,
                lag_seconds=0,
                last_event_ts=last_event_ts,
                error_count=error_count,
                details={"sent": idx, "topic": args.topic},
            )
            print(
                f"Transmission progress: sent={idx}/{len(rows)}, throughput_per_min={throughput:.1f}, errors={error_count}",
                flush=True,
            )

    print("Flushing Kafka producer", flush=True)
    producer.flush(timeout=30)
    producer.close()
    print("Kafka producer closed", flush=True)

    elapsed_min = max((time.time() - start) / 60.0, 1e-6)
    lag_seconds = 0
    if last_event_ts:
        lag_seconds = int((datetime.now(timezone.utc) - datetime.fromisoformat(last_event_ts)).total_seconds())

    append_runtime_status(
        component="transmission_sensor",
        state="completed",
        throughput_per_min=len(rows) / elapsed_min,
        lag_seconds=lag_seconds,
        last_event_ts=last_event_ts,
        error_count=error_count,
        details={"sent": len(rows), "topic": args.topic},
    )

    print(f"Sent {len(rows)} events to Kafka topic {args.topic}")


if __name__ == "__main__":
    main()
