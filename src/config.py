"""
config.py
---------
One central place for all settings of the pipeline.

Secrets (AWS keys) are NOT written here. They are read from a `.env` file
that stays on your laptop and is never uploaded to GitHub (see .gitignore).
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = the folder that contains src/, sql/, dashboard/ ...
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# ---------------------------------------------------------------- analysis period
YEAR = 2025                      # we analyse one full calendar year
LOCAL_TZ = "Europe/Berlin"       # the EV owner thinks in German local time

# ---------------------------------------------------------------- local folders
RAW_DIR = ROOT / "data" / "raw"            # files land here after extraction
REFERENCE_DIR = ROOT / "data" / "reference"  # small static CSV we maintain ourselves
WAREHOUSE_DIR = ROOT / "warehouse"
WAREHOUSE_DB = WAREHOUSE_DIR / "charge_smart.duckdb"
SQL_DIR = ROOT / "sql"

# ---------------------------------------------------------------- cloud storage (bronze)
USE_S3 = os.getenv("USE_S3", "true").lower() == "true"
S3_BUCKET = os.getenv("S3_BUCKET", "")
S3_PREFIX = "bronze"
AWS_REGION = os.getenv("AWS_REGION", "eu-north-1")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")


def bronze_path() -> str:
    """Where the silver step reads the raw files from.

    With S3 switched on, DuckDB reads straight from the bucket (s3://...).
    Without S3 (e.g. for a quick local test) it reads the local raw folder.
    """
    if USE_S3:
        return f"s3://{S3_BUCKET}/{S3_PREFIX}"
    return RAW_DIR.as_posix()


# ---------------------------------------------------------------- source 1: SMARD
# SMARD = official electricity market data of the Bundesnetzagentur (licence CC BY 4.0).
# Each series has a numeric "filter" id and a region.
SMARD_BASE_URL = "https://www.smard.de/app/chart_data"
SMARD_SERIES = {
    # name in our project : (filter id, region)
    "price":         (4169, "DE-LU"),  # day-ahead wholesale price, EUR/MWh
    "wind_onshore":  (4067, "DE"),     # generation, MWh per hour
    "wind_offshore": (1225, "DE"),     # generation, MWh per hour
    "solar":         (4068, "DE"),     # photovoltaics generation, MWh per hour
    "load":          (410,  "DE"),     # total electricity consumption, MWh per hour
}

# ---------------------------------------------------------------- source 2: Open-Meteo
# Historical weather (ERA5 reanalysis), free, no API key needed.
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_VARIABLES = ["temperature_2m", "wind_speed_100m", "shortwave_radiation", "cloud_cover"]
# Five cities spread over Germany: north (wind) to south (sun).
CITIES = {
    "hamburg":   (53.55, 9.99),
    "berlin":    (52.52, 13.40),
    "cologne":   (50.94, 6.96),
    "frankfurt": (50.11, 8.68),
    "munich":    (48.14, 11.58),
}
