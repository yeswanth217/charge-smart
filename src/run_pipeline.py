"""
run_pipeline.py  (ORCHESTRATION)
--------------------------------
Runs the whole pipeline in the right order with one command:

    python src/run_pipeline.py              # everything
    python src/run_pipeline.py --skip-extract   # data already downloaded

  1. extract_smard    SMARD API      -> data/raw/smard/
  2. extract_weather  Open-Meteo API -> data/raw/weather/
  3. load_to_s3       data/raw       -> s3://<bucket>/bronze/   (BRONZE)
  4. transform        bronze         -> silver -> gold (DuckDB)
  5. quality_checks   tests on gold
"""
import sys
import time

import extract_smard
import extract_weather
import export_for_powerbi
import load_to_s3
import quality_checks
import transform


def step(title, function):
    print(f"\n=== {title} ===")
    start = time.time()
    function()
    print(f"({time.time() - start:.1f} s)")


def main():
    if "--skip-extract" not in sys.argv:
        step("1/6 Extract SMARD", extract_smard.main)
        step("2/6 Extract weather", extract_weather.main)
    step("3/6 Load raw files to bronze", load_to_s3.main)
    step("4/6 Transform to silver and gold", transform.main)
    step("5/6 Data quality checks", quality_checks.main)
    step("6/6 Export gold tables for Power BI", export_for_powerbi.main)


if __name__ == "__main__":
    main()
