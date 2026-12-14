"""
extract_weather.py  (EXTRACT, source 2)
---------------------------------------
Downloads historical hourly weather for five German cities from the
Open-Meteo archive API (free, no key) and saves each answer UNCHANGED.

Why weather? Wind and sunshine drive wind/solar generation, and those
push electricity prices down. Weather lets us explain the price.

Times are requested in UTC so they line up with the SMARD data.

Output: data/raw/weather/<city>.json
  content: {"latitude":..., "hourly": {"time": [...], "temperature_2m": [...], ...}}
"""
import json

import requests

import config


def main():
    out_dir = config.RAW_DIR / "weather"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Weather: downloading {config.YEAR} ...")
    for city, (lat, lon) in config.CITIES.items():
        params = {
            "latitude": lat,
            "longitude": lon,
            # one day margin on both sides, same idea as in extract_smard.py
            "start_date": f"{config.YEAR - 1}-12-31",
            "end_date": f"{config.YEAR + 1}-01-01",
            "hourly": ",".join(config.WEATHER_VARIABLES),
            "timezone": "UTC",
        }
        response = requests.get(config.WEATHER_URL, params=params, timeout=60)
        response.raise_for_status()
        data = response.json()
        (out_dir / f"{city}.json").write_text(json.dumps(data), encoding="utf-8")
        print(f" - {city:<10} {len(data['hourly']['time'])} hours")
    print("Weather: done")


if __name__ == "__main__":
    main()
