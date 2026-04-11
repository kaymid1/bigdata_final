import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "output"
SATELLITE_PATH = OUTPUT_DIR / "satellite_scenes.jsonl"
RUNTIME_STATUS_PATH = OUTPUT_DIR / "ingestion_runtime_status.jsonl"


def append_runtime_status(component: str, state: str, details: dict) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "status_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "component": component,
        "state": state,
        "throughput_per_min": 0.0,
        "lag_seconds": 0,
        "last_event_ts": details.get("last_event_ts"),
        "error_count": int(details.get("error_count", 0)),
        "details_json": json.dumps(details, ensure_ascii=False),
    }
    with RUNTIME_STATUS_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


def build_rows(days: int) -> list[dict]:
    now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = now - timedelta(days=days)
    rows: list[dict] = []

    t = start
    idx = 1
    while t <= now:
        if (t - start).days % 5 == 0:
            seed = random.Random(f"sat-{t.isoformat()}")
            scene_id = f"S2A_QNM_{t.strftime('%Y%m%d')}_{idx:04d}"
            cloud_cover = round(max(0.0, min(92.0, seed.uniform(2.0, 45.0))), 2)
            ndvi_mean = round(max(0.25, min(0.92, 0.68 + seed.uniform(-0.18, 0.14))), 3)
            evi_mean = round(max(0.2, min(0.85, ndvi_mean * 0.78 + seed.uniform(-0.05, 0.04))), 3)

            metadata = {
                "provider": "sentinel-2-derived",
                "aoi_center": {"lat": 15.335000, "lon": 108.252806},
                "derived_indices": {"ndvi_mean": ndvi_mean, "evi_mean": evi_mean},
                "provenance_hint": "Sentinel-2 style scene metadata for local demo",
            }
            rows.append(
                {
                    "ingest_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                    "scene_id": scene_id,
                    "provider": "sentinel-2-derived",
                    "acquisition_ts": t.isoformat(),
                    "acquisition_date": t.date().isoformat(),
                    "cloud_cover": cloud_cover,
                    "aoi_id": "qnm_1ha_aoi",
                    "bands_uri": {
                        "B04": f"s3a://lakehouse/raw/satellite/{scene_id}/B04.tif",
                        "B08": f"s3a://lakehouse/raw/satellite/{scene_id}/B08.tif",
                    },
                    "product_uri": f"s3a://lakehouse/raw/satellite/{scene_id}/metadata.json",
                    "raw_metadata": json.dumps(metadata, ensure_ascii=False),
                }
            )
            idx += 1
        t += timedelta(days=1)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Build satellite scene metadata snapshots (5-day refresh)")
    parser.add_argument("--days", type=int, default=365)
    args = parser.parse_args()

    rows = build_rows(args.days)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with SATELLITE_PATH.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    append_runtime_status(
        component="batch_satellite",
        state="completed",
        details={
            "rows": len(rows),
            "refresh_days": 5,
            "last_event_ts": rows[-1]["acquisition_ts"] if rows else None,
            "error_count": 0,
        },
    )

    print(f"Wrote {len(rows)} satellite rows to {SATELLITE_PATH}")


if __name__ == "__main__":
    main()
