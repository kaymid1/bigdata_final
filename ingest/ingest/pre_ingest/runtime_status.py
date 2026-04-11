import json
from datetime import datetime, timezone
from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"
RUNTIME_STATUS_PATH = OUTPUT_DIR / "ingestion_runtime_status.jsonl"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def append_runtime_status(
    component: str,
    state: str,
    throughput_per_min: float,
    lag_seconds: int,
    last_event_ts: str | None,
    error_count: int,
    details: dict | None = None,
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status_ts": utc_now_iso(),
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
