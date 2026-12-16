"""
quality_checks.py  (DATA QUALITY)
---------------------------------
Simple tests that prove the gold data can be trusted. Each check is a SQL
query that must return 0 problems. The pipeline stops if a check fails.

Run on its own:  python src/quality_checks.py
"""
import duckdb

import config

# (description, SQL that counts the problems -> must be 0)
CHECKS = [
    ("Every hour appears only once in the fact table",
     "SELECT count(*) - count(DISTINCT ts_utc) FROM gold.fact_hourly_energy"),

    ("Year is (almost) complete: at least 8,700 of ~8,760 hours",
     "SELECT CASE WHEN count(*) >= 8700 THEN 0 ELSE 1 END FROM gold.fact_hourly_energy"),

    ("No missing prices",
     "SELECT count(*) FROM gold.fact_hourly_energy WHERE price_eur_mwh IS NULL"),

    ("Prices inside the legal market limits (-500 ... 4,000 EUR/MWh)",
     "SELECT count(*) FROM gold.fact_hourly_energy WHERE price_eur_mwh NOT BETWEEN -500 AND 4000"),

    ("Generation and load are never negative",
     """SELECT count(*) FROM gold.fact_hourly_energy
        WHERE wind_onshore_mwh < 0 OR wind_offshore_mwh < 0 OR solar_mwh < 0 OR load_mwh <= 0"""),

    ("Weather joined for at least 99 % of hours",
     """SELECT CASE WHEN avg(CASE WHEN temperature_c IS NULL THEN 0 ELSE 1 END) >= 0.99
                THEN 0 ELSE 1 END FROM gold.fact_hourly_energy"""),

    ("Every fact row has a matching dim_date row (foreign key)",
     """SELECT count(*) FROM gold.fact_hourly_energy f
        LEFT JOIN gold.dim_date d USING (date_key) WHERE d.date_key IS NULL"""),

    ("Every fact row has a matching dim_hour row (foreign key)",
     """SELECT count(*) FROM gold.fact_hourly_energy f
        LEFT JOIN gold.dim_hour h USING (hour_key) WHERE h.hour_key IS NULL"""),
]


def main(raise_on_fail: bool = True) -> bool:
    con = duckdb.connect(str(config.WAREHOUSE_DB), read_only=True)
    all_ok = True
    print("Quality checks:")
    for description, sql in CHECKS:
        problems = con.execute(sql).fetchone()[0]
        status = "PASS" if problems == 0 else f"FAIL ({problems})"
        all_ok &= problems == 0
        print(f" [{status}] {description}")
    con.close()
    if not all_ok and raise_on_fail:
        raise SystemExit("Quality checks failed - fix the data before using the dashboard.")
    return all_ok


if __name__ == "__main__":
    main()
