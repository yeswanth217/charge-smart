# Code walkthrough (read this before the presentation)

The lecturer will ask you to explain the code. This file goes through every file in the order the pipeline runs, then lists likely questions with short answers.

## The flow in one sentence
`run_pipeline.py` downloads raw JSON from two APIs, uploads them unchanged to S3 (bronze), lets DuckDB read them from S3 and turn them into clean hourly tables (silver) and a star schema (gold), checks the data quality, and exports the gold tables as Parquet; the Power BI report reads only those gold tables.

---

## src/config.py
- All settings live here: year, folders, S3 bucket, API URLs, which SMARD series and which cities.
- AWS keys are **not** in the code. `load_dotenv()` reads them from `.env`, which is in `.gitignore`.
- `bronze_path()` returns `s3://bucket/bronze` or the local folder. The SQL works the same for both.

## src/extract_smard.py
- SMARD works in two calls per series: an **index file** lists the start timestamps of weekly files, then each **weekly file** holds the hourly values.
- `year_bounds_ms()` gives the start and end of 2025 in milliseconds, with one day of margin so no local hour is lost at New Year.
- We keep only weekly files that overlap 2025 (`ts + one week > start` and `ts < end`).
- `get_json()` retries 3 times with a growing wait if the API fails.
- Files are saved **exactly** as received (`json.dumps(data)`), which is the bronze principle.
- `time.sleep(0.2)` is politeness to a free public API.

## src/extract_weather.py
- One request per city to the Open-Meteo archive API, asking for 4 hourly variables.
- `timezone=UTC` so the times match SMARD (which is also UTC).
- Again saved unchanged.

## src/load_to_s3.py
- `boto3` is the official AWS library for Python. `upload_file()` sends one file to the bucket.
- The S3 key keeps the folder structure: `bronze/smard/price/<timestamp>.json`.
- The holiday CSV goes to `bronze/reference/`.
- With `USE_S3=false` it only copies the CSV into `data/raw` for a local test.

## src/transform.py
- Opens (or creates) the DuckDB file `warehouse/charge_smart.duckdb`.
- Loads the `httpfs` extension and creates a **temporary secret** with the AWS keys, so DuckDB can read `s3://` paths.
- Reads each `.sql` file, replaces the placeholders `{{BRONZE}}`, `{{YEAR}}`, `{{NEXT_YEAR}}` and executes it.

## sql/01_silver.sql
1. `read_json(... filename = true)` reads all weekly SMARD files at once; `filename` tells us which series a row came from.
2. `regexp_extract(filename, 'smard[/\\]([a-z_]+)[/\\]', 1)` pulls the series name (e.g. `price`) out of the path. `[/\\]` accepts both `/` and Windows `\`.
3. `unnest(series)` turns the list of `[time, value]` pairs into one row per pair.
4. `to_timestamp(point[1] / 1000)` converts milliseconds to a timestamp. DuckDB lists start at index 1.
5. `WHERE point[2] IS NOT NULL` drops empty future hours at the end of a weekly file.
6. `DISTINCT` + `max(...) FILTER (WHERE series_name = 'price')` pivots long → wide: one row per hour, one column per series, duplicates removed.
7. Weather: `unnest()` on several lists in the same `SELECT` keeps them aligned by position (time[1] with temperature[1] …).
8. `avg()` over the 5 cities gives one weather value per hour.
9. Final join on `ts_utc`, then `timezone('Europe/Berlin', ...)` adds local time, and we keep only hours whose **local** date is in 2025.

## sql/02_gold_star_schema.sql
- `dim_date`: `range()` generates every day of the year; we derive weekday, month, season; `LEFT JOIN` to holidays fills `is_holiday`.
- `dim_hour`: 24 rows with a readable label and a time band.
- `fact_hourly_energy`: keys `date_key` and `hour_key` come from **local** time; adds `price_ct_kwh` (÷ 10), `is_negative_price` and `wind_solar_share_pct`.
- `nullif(load_mwh, 0)` prevents a division by zero.

## sql/03_kpis.sql
- Each view = fact joined to dimension(s) + `GROUP BY`. That is the main benefit of a star schema.
- `corr()` gives the Pearson correlation between price and wind+solar share (negative = more renewables, lower price).

## src/quality_checks.py
- Each check is a SQL query that counts problems and must return 0.
- Opens the warehouse `read_only=True` so checks can never change data.
- If one fails, `SystemExit` stops the pipeline.

## src/export_for_powerbi.py
- Power BI cannot open a DuckDB file, so the three gold tables are written to `powerbi/data/` with DuckDB's `COPY gold.<table> TO '<file>' (FORMAT parquet)`.
- Parquet keeps the column types (decimal, date, boolean). With CSV, Power BI on a German Windows can read `8.93` as `893` because German uses a comma as decimal sign.
- Opens the warehouse `read_only=True`.

## powerbi/charge_smart.pbix
- The three Parquet files are imported and linked in **Model view**: `fact_hourly_energy.date_key` → `dim_date.date_key` and `fact_hourly_energy.hour_key` → `dim_hour.hour_key`, both **many-to-one, single filter direction**: the same star schema as in DuckDB.
- `month_name` is sorted by `month_num`, `weekday_name` by `weekday_num`, `hour_label` by `hour_key` (**Sort by column**), so charts run Jan → Dec and 00:00 → 23:00.
- Price measures use the **Average** aggregation, not the default Sum.
- **Negative-price hours** card: counts rows with a visual filter `is_negative_price = True`. A filter `price_ct_kwh < 0` gives only 481, because prices like −0.01 €/MWh round to 0.00 ct/kWh; the flag is calculated from the unrounded €/MWh price and gives the correct 573.
- **Wind + solar bands**: a Power BI **group of type Bin** on `wind_solar_share_pct` with bin size 20 (0 = 0–20 %, 20 = 20–40 % …). No code needed.
- **Heatmap**: a Matrix (rows `month_name`, columns `hour_key`, values average `price_ct_kwh`) with **conditional formatting → background colour gradient**.
- **Season slicer** filters every visual on its page. Clicking a point on a chart also filters the other visuals (**cross-filtering**).

---

## Likely questions and short answers

**Why is it "big data" if it is only 8,760 rows?**
The pipeline pattern (object storage → layered warehouse → star schema) is the same one used at scale; DuckDB and S3 would handle years of data or 15-minute resolution without code changes. The point of the project is the architecture and the reasoning, kept small enough to verify every number.

**What is the difference between ETL and ELT? Which one is this?**
ETL transforms before loading; ELT loads raw first and transforms inside the warehouse. This is ELT: raw files go to S3 unchanged, all transformation is SQL in DuckDB.

**What happens at the daylight-saving switch?**
We join in UTC, where every hour is unique. In local time, 30 March has 23 hours and 26 October has 25. Our fact table keeps all of them; `ts_utc` stays unique.

**How do you know the data is correct?**
Eight automated quality checks (duplicates, completeness, nulls, value ranges, foreign keys) run every time; plus sources are official (Bundesnetzagentur).

**Why are prices negative sometimes?**
When wind and solar produce more than the grid needs, some producers pay to keep running (inflexible plants, subsidy rules). Consumers who can use power then are effectively paid.

**Why did Power BI first show 481 negative hours, not 573?**
The ct/kWh column is rounded to 2 decimals; tiny negative prices such as −0.01 €/MWh become 0.00 ct/kWh. Filtering on the unrounded flag `is_negative_price` gives the correct 573.

**Why Power BI instead of a coded dashboard?**
The stakeholder is a business user; Power BI is a standard BI tool, needs no extra code to maintain, and the star schema is visible in its Model view. All logic that needs to be reviewable stays in Python and SQL.

**Is the saving real for a household?**
The wholesale part changes hourly; grid fees and taxes are mostly a fixed amount per kWh, so the difference between two hours carries over to a dynamic tariff (plus VAT). The absolute bill is higher, the saving per kWh is similar.

**Why average five cities' weather?**
Wind is strongest in the north, sun in the south. Five spread-out cities approximate national conditions better than one.

**What would you improve with more time?**
Use 15-minute data, more cities or a weather grid, a forecasting model for tomorrow's cheapest hours, schedule the pipeline (e.g. Airflow or GitHub Actions), and move SQL into dbt models with tests.
