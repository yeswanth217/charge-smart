"""
extract_smard.py  (EXTRACT, source 1)
-------------------------------------
Downloads hourly electricity data for one year from the SMARD API
(Bundesnetzagentur) and saves the responses UNCHANGED as JSON files.

How the SMARD API works (2 calls per series):
  1. index file  -> list of timestamps; each timestamp is the start of a
                    one-week "chunk" of data
     .../chart_data/{filter}/{region}/index_hour.json
  2. chunk file  -> the actual hourly values of that week
     .../chart_data/{filter}/{region}/{filter}_{region}_hour_{timestamp}.json
     content: {"meta_data": {...}, "series": [[timestamp_ms, value], ...]}

Output: data/raw/smard/<series_name>/<timestamp>.json
"""
import json
import time
from datetime import datetime, timedelta, timezone

import requests

import config

WEEK_MS = 7 * 24 * 3600 * 1000


def year_bounds_ms(year: int) -> tuple[int, int]:
    """Start and end of the year in milliseconds (UTC), with one day of
    margin on each side so no local-time hour gets lost at the edges."""
    start = datetime(year, 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
    end = datetime(year + 1, 1, 1, tzinfo=timezone.utc) + timedelta(days=1)
    return int(start.timestamp() * 1000), int(end.timestamp() * 1000)


def get_json(url: str, retries: int = 3) -> dict:
    """GET a URL and return the JSON body. Retries a few times on errors."""
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as error:
            if attempt == retries:
                raise
            print(f"   retry {attempt} after error: {error}")
            time.sleep(2 * attempt)


def extract_series(name: str, filter_id: int, region: str) -> int:
    base = f"{config.SMARD_BASE_URL}/{filter_id}/{region}"
    index = get_json(f"{base}/index_hour.json")

    start_ms, end_ms = year_bounds_ms(config.YEAR)
    # keep only the weekly chunks that overlap our year
    chunks = [ts for ts in index["timestamps"] if ts + WEEK_MS > start_ms and ts < end_ms]

    out_dir = config.RAW_DIR / "smard" / name
    out_dir.mkdir(parents=True, exist_ok=True)

    for ts in chunks:
        data = get_json(f"{base}/{filter_id}_{region}_hour_{ts}.json")
        # save exactly what the API returned (bronze = raw, unchanged)
        (out_dir / f"{ts}.json").write_text(json.dumps(data), encoding="utf-8")
        time.sleep(0.2)  # be polite to the public API
    return len(chunks)


def main():
    print(f"SMARD: downloading {config.YEAR} ...")
    for name, (filter_id, region) in config.SMARD_SERIES.items():
        n = extract_series(name, filter_id, region)
        print(f" - {name:<14} {n} weekly files")
    print("SMARD: done")


if __name__ == "__main__":
    main()
