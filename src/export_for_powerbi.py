"""
export_for_powerbi.py  (SERVE: gold -> Power BI)
------------------------------------------------
Power BI cannot open a DuckDB file directly, so we export the three
gold tables of the star schema as Parquet files:

  powerbi/data/fact_hourly_energy.parquet
  powerbi/data/dim_date.parquet
  powerbi/data/dim_hour.parquet

Why Parquet and not CSV? Parquet keeps the column types (numbers, dates,
true/false). With CSV, Power BI on a German Windows can read "8.93" as
893 because Germany uses a comma as the decimal sign.
"""
import duckdb

import config

TABLES = ["fact_hourly_energy", "dim_date", "dim_hour"]
EXPORT_DIR = config.ROOT / "powerbi" / "data"


def main():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WAREHOUSE_DB), read_only=True)
    print("Export for Power BI:")
    for table in TABLES:
        target = (EXPORT_DIR / f"{table}.parquet").as_posix()
        con.execute(f"COPY gold.{table} TO '{target}' (FORMAT parquet)")
        rows = con.execute(f"SELECT count(*) FROM gold.{table}").fetchone()[0]
        print(f" - {table:<20} {rows:>5} rows -> {target}")
    con.close()


if __name__ == "__main__":
    main()