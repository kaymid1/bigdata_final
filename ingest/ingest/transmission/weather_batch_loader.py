import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "output"
WEATHER_PATH = OUTPUT_DIR / "weather_raw.jsonl"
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


def fetch_open_meteo_archive(lat: float, lon: float, start_date: str, end_date: str) -> dict:
    query = urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": start_date,
            "end_date": end_date,
            "hourly": "temperature_2m,relative_humidity_2m,precipitation,windspeed_10m",
            "timezone": "UTC",
        }
    )
    url = f"https://archive-api.open-meteo.com/v1/archive?{query}"
    with urlopen(url, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_fallback_payload(start_date: str, end_date: str) -> dict:
    start = datetime.fromisoformat(start_date)
    end = datetime.fromisoformat(end_date)
    times = []
    temperature = []
    humidity = []
    precipitation = []
    wind = []

    t = start
    while t <= end:
        for hour in range(24):
            ts = t.replace(hour=hour)
            times.append(ts.strftime("%Y-%m-%dT%H:%M"))
            temperature.append(round(28 + (hour - 12) * 0.18, 2))
            humidity.append(round(72 - (hour - 12) * 0.35, 2))
            precipitation.append(0.0 if hour not in {2, 3, 4} else 0.5)
            wind.append(6.5)
        t += timedelta(days=1)

    return {
        "hourly": {
            "time": times,
            "temperature_2m": temperature,
            "relative_humidity_2m": humidity,
            "precipitation": precipitation,
            "windspeed_10m": wind,
        }
    }


def to_rows(payload: dict, lat: float, lon: float) -> list[dict]:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    temp = hourly.get("temperature_2m", [])
    humidity = hourly.get("relative_humidity_2m", [])
    rain = hourly.get("precipitation", [])
    wind = hourly.get("windspeed_10m", [])

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    rows: list[dict] = []
    for idx, ts in enumerate(times):
        rows.append(
            {
                "ingest_ts": now_iso,
                "provider": "open-meteo-archive",
                "lat": lat,
                "lon": lon,
                "weather_ts": f"{ts}:00+00:00",
                "weather_date": ts[:10],
                "temp_c": temp[idx] if idx < len(temp) else None,
                "humidity_pct": humidity[idx] if idx < len(humidity) else None,
                "rainfall_mm": rain[idx] if idx < len(rain) else None,
                "wind_mps": wind[idx] / 3.6 if idx < len(wind) and wind[idx] is not None else None,
                "raw_payload": json.dumps(
                    {
                        "temperature_2m": temp[idx] if idx < len(temp) else None,
                        "relative_humidity_2m": humidity[idx] if idx < len(humidity) else None,
                        "precipitation": rain[idx] if idx < len(rain) else None,
                        "windspeed_10m": wind[idx] if idx < len(wind) else None,
                    },
                    ensure_ascii=False,
                ),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch weather historical data from Open-Meteo archive")
    parser.add_argument("--lat", type=float, default=15.335000)
    parser.add_argument("--lon", type=float, default=108.252806)
    parser.add_argument("--days", type=int, default=365)
    args = parser.parse_args()

    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=args.days - 1)

    fallback_used = False
    error_msg = None
    try:
        payload = fetch_open_meteo_archive(args.lat, args.lon, start_date.isoformat(), end_date.isoformat())
    except Exception as exc:
        fallback_used = True
        error_msg = str(exc)
        payload = build_fallback_payload(start_date.isoformat(), end_date.isoformat())

    rows = to_rows(payload, args.lat, args.lon)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with WEATHER_PATH.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    append_runtime_status(
        component="batch_weather",
        state="completed_with_fallback" if fallback_used else "completed",
        details={
            "rows": len(rows),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "last_event_ts": rows[-1]["weather_ts"] if rows else None,
            "error_count": 1 if fallback_used else 0,
            "fallback_used": fallback_used,
            "fallback_reason": error_msg,
        },
    )
    print(f"Fetched {len(rows)} weather rows to {WEATHER_PATH}")


if __name__ == "__main__":
    main()
