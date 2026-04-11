import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "output"
NOTES_PATH = OUTPUT_DIR / "staff_notes_ocr.jsonl"
PHOTOS_PATH = OUTPUT_DIR / "field_photos.jsonl"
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


def generate_plot_id(seed_index: int) -> str:
    return f"P{((seed_index - 1) % 25) + 1:02d}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate OCR notes and field image metadata batch files")
    parser.add_argument("--days", type=int, default=365)
    parser.add_argument("--notes-per-day", type=int, default=2)
    parser.add_argument("--photos-per-day", type=int, default=2)
    args = parser.parse_args()

    now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = now - timedelta(days=args.days - 1)

    notes: list[dict] = []
    photos: list[dict] = []

    note_idx = 1
    photo_idx = 1
    day = start
    while day <= now:
        for i in range(args.notes_per_day):
            seed = random.Random(f"note-{day.isoformat()}-{i}")
            plot_id = generate_plot_id(note_idx)
            note_ts = day + timedelta(hours=8 + i * 3)
            text_options = [
                "Mild drought signs near ridge.",
                "Possible pest activity in canopy leaves.",
                "Fungal disease spots observed on sample trees.",
                "Dry soil and heat stress in afternoon.",
                "No significant damage, monitor next cycle.",
            ]
            text = seed.choice(text_options)
            notes.append(
                {
                    "ingest_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                    "note_id": f"NOTE-{note_idx:06d}",
                    "staff_id": f"STAFF-{(note_idx % 6) + 1:02d}",
                    "plot_id": plot_id,
                    "note_ts": note_ts.isoformat(),
                    "note_date": note_ts.date().isoformat(),
                    "language": "vi",
                    "ocr_text": text,
                    "ocr_confidence": round(seed.uniform(0.84, 0.99), 3),
                    "raw_payload": json.dumps({"text": text}, ensure_ascii=False),
                }
            )
            note_idx += 1

        for i in range(args.photos_per_day):
            seed = random.Random(f"photo-{day.isoformat()}-{i}")
            plot_id = generate_plot_id(photo_idx)
            taken_ts = day + timedelta(hours=10 + i * 4)
            lat_offset = seed.uniform(-0.00032, 0.00032)
            lon_offset = seed.uniform(-0.00036, 0.00036)
            description_options = [
                "Leaf discoloration patch",
                "Dry ground crack pattern",
                "Pest trace on trunk",
                "Small storm damage branch",
                "Routine healthy growth photo",
            ]
            desc = seed.choice(description_options)
            photos.append(
                {
                    "ingest_ts": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                    "photo_id": f"PHOTO-{photo_idx:06d}",
                    "staff_id": f"STAFF-{(photo_idx % 6) + 1:02d}",
                    "plot_id": plot_id,
                    "taken_ts": taken_ts.isoformat(),
                    "taken_date": taken_ts.date().isoformat(),
                    "gps_lat": round(15.335000 + lat_offset, 7),
                    "gps_lon": round(108.252806 + lon_offset, 7),
                    "image_uri": f"s3a://lakehouse/raw/photos/{taken_ts.date().isoformat()}/PHOTO-{photo_idx:06d}.jpg",
                    "description": desc,
                    "raw_payload": json.dumps({"description": desc}, ensure_ascii=False),
                }
            )
            photo_idx += 1

        day += timedelta(days=1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with NOTES_PATH.open("w", encoding="utf-8") as f:
        for row in notes:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with PHOTOS_PATH.open("w", encoding="utf-8") as f:
        for row in photos:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    last_ts = photos[-1]["taken_ts"] if photos else (notes[-1]["note_ts"] if notes else None)
    append_runtime_status(
        component="batch_notes_images",
        state="completed",
        details={
            "notes_rows": len(notes),
            "photo_rows": len(photos),
            "last_event_ts": last_ts,
            "error_count": 0,
        },
    )

    print(f"Wrote {len(notes)} notes to {NOTES_PATH}")
    print(f"Wrote {len(photos)} photos to {PHOTOS_PATH}")


if __name__ == "__main__":
    main()
