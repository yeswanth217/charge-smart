# Design decisions

Every choice below is one the lecturer may ask about. Each has a short "why" and the alternative that was considered.

## 1. Why this topic?
Germany has hourly wholesale prices that swing strongly with wind and sun. Dynamic tariffs pass these prices on to households, so *when* you use electricity now affects your bill. EV charging is the biggest flexible load a household has, so the question is practical and the answer is concrete (a time window and euros saved).

## 2. Why two API sources plus a CSV?
- **SMARD** tells us the price and *what* was generated.
- **Open-Meteo** tells us *why* (wind speed, sunshine). Weather is the root cause of renewable output.
- **Holiday CSV** is reference data we maintain ourselves; demand (and price) is lower on holidays.

The sources differ in format and structure:
| | SMARD | Open-Meteo | Holidays |
|---|---|---|---|
| Format | JSON | JSON | CSV |
| Structure | list of `[time, value]` pairs, one file per week per series | one object with parallel arrays per variable | plain table |
| Time | milliseconds since 1970, UTC | text `2025-01-01T00:00`, UTC | date |

Integrating these different shapes into one model is the "polyglot" part of the project.

## 3. Why AWS S3 for bronze?
- Object storage is cheap, durable and the standard landing zone of a data lake.
- Raw files are kept **unchanged**, so silver and gold can always be rebuilt (reproducibility).
- DuckDB can read `s3://` paths directly, so no extra copy step is needed.
- *Alternative:* Azure Blob or Google Cloud Storage work the same way.

## 4. Why DuckDB as the warehouse?
- It is an **analytical, columnar** database: fast for `GROUP BY` and averages over many rows, which is exactly what KPI queries do.
- It runs as a single file, no server to install or pay for.
- It reads JSON, CSV and S3 natively, so the whole transformation is plain SQL.
- *Alternatives:* PostgreSQL (needs a server, row-based), Snowflake/BigQuery (paid, overkill for 8,760 rows).

## 5. Why no MongoDB?
The data is time-series and tabular after one `unnest`. A document database adds no value: we never query single documents, we aggregate across the whole year. DuckDB reads the JSON documents directly. (If MongoDB is required, the raw weather JSON could be stored there as the operational source and exported to S3; the rest of the pipeline stays the same.)

## 6. Why ELT (load raw first, transform later)?
Raw data goes to bronze before any change. If a cleaning rule turns out wrong, we fix the SQL and re-run; we never need to download again.

## 7. Why SQL in `.sql` files?
Transformations are readable on their own, can be reviewed line by line and are the same logic a tool like dbt would run. Python only orchestrates.

## 8. Why join on UTC and convert to Berlin time at the end?
At the daylight-saving switch Berlin time skips 02:00 in March and has 02:00 twice in October. In UTC every hour is unique, so joins are safe. The EV owner thinks in local time, so dimensions use Berlin time.

## 9. Why a star schema?
- Fact table = the measurements (price, generation, weather) at a clear grain (one hour).
- Dimensions = the ways the stakeholder slices them (hour of day, weekday, month, season, holiday).
- KPI queries become simple: join fact to a dimension and `GROUP BY`.
- `season`, `is_holiday` and `day_type` are attributes of `dim_date` instead of separate dimensions, because they are fully determined by the date (avoids unnecessary joins).

## 10. Why Power BI, and why Parquet as the hand-over?
- Power BI is a standard business intelligence tool: filters, cross-filtering and charts work without writing and maintaining dashboard code, and the star schema is visible in its Model view.
- Power BI cannot read a DuckDB file directly, so the gold tables are exported as **Parquet**. Parquet keeps the data types, which avoids decimal-separator problems that CSV causes on German Windows.
- *Alternatives:* Streamlit (a first version was built with it, but it meant several hundred lines of extra code to maintain and explain), Tableau (similar to Power BI, paid licence).

## 11. Why 2025?
It is the latest complete calendar year, so every month and season is covered equally.
