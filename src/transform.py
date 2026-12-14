"""
transform.py  (TRANSFORM: bronze -> silver -> gold)
---------------------------------------------------
Opens the DuckDB warehouse file and runs the three SQL files in order:

  sql/01_silver.sql            clean + join raw data
  sql/02_gold_star_schema.sql  build dim_date, dim_hour, fact_hourly_energy
  sql/03_kpis.sql              KPI views for the dashboard

The SQL lives in .sql files (not hidden in Python strings) so it can be
read, reviewed and explained on its own. Python only fills in a few
placeholders and runs it.
"""
import duckdb

import config


def connect() -> duckdb.DuckDBPyConnection:
    config.WAREHOUSE_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.WAREHOUSE_DB))

    if config.USE_S3:
        # Let DuckDB read s3:// paths directly (httpfs extension).
        con.execute("INSTALL httpfs; LOAD httpfs;")
        # The secret only lives in memory for this session; keys come from .env
        con.execute(f"""
            CREATE OR REPLACE TEMPORARY SECRET s3_bronze (
                TYPE s3,
                KEY_ID '{config.AWS_ACCESS_KEY_ID}',
                SECRET '{config.AWS_SECRET_ACCESS_KEY}',
                REGION '{config.AWS_REGION}'
            )
        """)
    return con


def run_sql_file(con, filename: str):
    sql = (config.SQL_DIR / filename).read_text(encoding="utf-8")
    sql = (
        sql.replace("{{BRONZE}}", config.bronze_path())
        .replace("{{YEAR}}", str(config.YEAR))
        .replace("{{NEXT_YEAR}}", str(config.YEAR + 1))
    )
    con.execute(sql)
    print(f" - ran {filename}")


def main():
    print(f"Transform: reading bronze from {config.bronze_path()}")
    con = connect()
    run_sql_file(con, "01_silver.sql")
    run_sql_file(con, "02_gold_star_schema.sql")
    run_sql_file(con, "03_kpis.sql")
    rows = con.execute("SELECT count(*) FROM gold.fact_hourly_energy").fetchone()[0]
    print(f"Transform: done, fact_hourly_energy has {rows} rows -> {config.WAREHOUSE_DB}")
    con.close()


if __name__ == "__main__":
    main()
