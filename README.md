# ⚡ Charge Smart: When is electricity cheapest for EV charging in Germany?

An end-to-end data pipeline that combines German electricity market data with weather data to answer one business question for one stakeholder.

| | |
|---|---|
| **Stakeholder** | An EV owner in Germany on a dynamic (hourly) electricity tariff |
| **Business question** | When should I charge to pay the least, and how much do wind and solar lower the price? |
| **Answer delivered as** | A 4-page Power BI report: cheapest hours by day type and season, a month × hour heatmap, price vs wind + solar share, and a recommendation |
| **Period** | Calendar year 2025, hourly, German local time |

## Key findings (2025)

- **Midday is cheapest, the evening peak most expensive.** On workdays, 13:00 averages **5.74 ct/kWh** and 19:00 **14.72 ct/kWh**: charging at midday is about **61 % cheaper**. On weekends, 13:00 drops to **2.06 ct/kWh**.
- **The best time depends on the season.** In summer, midday is cheapest (solar); in winter the midday dip almost disappears and night is cheapest.
- **Wind and solar drive the price down.** When they cover under 20 % of demand, the average price is about **13.6 ct/kWh**; above 100 % (more than Germany uses) it is **negative**.
- **573 hours** in 2025 had a negative wholesale price.

**Recommendation:** charge around midday, especially in summer and at weekends; in winter, charge at night; always avoid 18:00–21:00.

## Architecture

```mermaid
flowchart LR
    A[SMARD API<br/>price, generation, load<br/>JSON] --> C[Python ingestion<br/>data/raw]
    B[Open-Meteo API<br/>weather, 5 cities<br/>JSON] --> C
    R[Public holidays<br/>CSV, own reference data] --> D
    C --> D[(AWS S3<br/>BRONZE<br/>raw, unchanged)]
    D --> E[(DuckDB<br/>SILVER<br/>clean + joined per hour)]
    E --> F[(DuckDB<br/>GOLD<br/>star schema + KPI views)]
    F --> G[Parquet export]
    G --> H[Power BI<br/>report]
```

**Medallion layers**

| Layer | Where | What |
|---|---|---|
| Bronze | `s3://<bucket>/bronze/` | Raw API answers and CSV exactly as received. Never edited. |
| Silver | DuckDB schema `silver` | Timestamps fixed, empty values and duplicates removed, 5 cities averaged, everything joined per hour |
| Gold | DuckDB schema `gold` | Star schema (`fact_hourly_energy`, `dim_date`, `dim_hour`) and KPI views |
| Serving | `powerbi/` | Gold tables exported as Parquet and modelled again as a star schema in Power BI |

## Star schema (gold)

```mermaid
erDiagram
    dim_date ||--o{ fact_hourly_energy : date_key
    dim_hour ||--o{ fact_hourly_energy : hour_key
    dim_date {
        int date_key PK
        date full_date
        string weekday_name
        string month_name
        string season
        bool is_holiday
        string day_type
    }
    dim_hour {
        int hour_key PK
        string hour_label
        string time_band
    }
    fact_hourly_energy {
        int date_key FK
        int hour_key FK
        timestamp ts_utc
        double price_eur_mwh
        double price_ct_kwh
        bool is_negative_price
        double wind_onshore_mwh
        double wind_offshore_mwh
        double solar_mwh
        double load_mwh
        double wind_solar_share_pct
        double temperature_c
        double wind_speed_kmh
    }
```

**Grain:** one row in `fact_hourly_energy` = one hour in Germany (8,760 rows for 2025).

## Data sources

| Source | Content | Format | Licence |
|---|---|---|---|
| [SMARD](https://www.smard.de) (Bundesnetzagentur) | Day-ahead price DE-LU, wind onshore/offshore, solar, total load | JSON API | CC BY 4.0 |
| [Open-Meteo](https://open-meteo.com) historical API | Temperature, wind speed at 100 m, solar radiation, cloud cover for Hamburg, Berlin, Cologne, Frankfurt, Munich | JSON API | CC BY 4.0 |
| Own reference file | German nationwide public holidays 2025 | CSV | – |

## Power BI report

| Page | Shows |
|---|---|
| When to charge | KPI cards (average, lowest, highest price, negative-price hours), price by hour of day for workdays vs weekends/holidays, season slicer |
| Price heatmap | Average price per month × hour, coloured from cheap to expensive |
| Why: wind and sun | Average price by wind + solar share of demand (20 % bands) |
| Recommendation | Key numbers and the advice for the EV owner |

## Repository structure

```
charge-smart/
├── README.md                    this file
├── requirements.txt             Python packages
├── .env.example                 template for your AWS settings (copy to .env)
├── data/reference/              small static CSV (public holidays)
├── src/
│   ├── config.py                all settings in one place
│   ├── extract_smard.py         EXTRACT  electricity data  -> data/raw/smard/
│   ├── extract_weather.py       EXTRACT  weather data      -> data/raw/weather/
│   ├── load_to_s3.py            LOAD     raw files         -> S3 bronze
│   ├── transform.py             TRANSFORM runs the SQL files in DuckDB
│   ├── quality_checks.py        TESTS    8 data quality checks on gold
│   ├── export_for_powerbi.py    SERVE    gold tables       -> powerbi/data/*.parquet
│   └── run_pipeline.py          runs all steps in order
├── sql/
│   ├── 01_silver.sql            bronze -> silver (cleaning + joins)
│   ├── 02_gold_star_schema.sql  silver -> gold (star schema)
│   └── 03_kpis.sql              KPI views
├── powerbi/
│   └── charge_smart.pbix        Power BI report
└── docs/
    ├── decisions.md             why each tool / design choice
    ├── data_dictionary.md       every column explained
    ├── code_walkthrough.md      file-by-file explanation + likely questions
    └── presentation_outline.md  slide plan
```

## How to run

```bash
# 1. install
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
python -m pip install -r requirements.txt

# 2. settings: copy .env.example to .env and fill in bucket + AWS keys

# 3. run the whole pipeline (download -> S3 -> DuckDB -> checks -> Parquet)
python src/run_pipeline.py

# 4. open powerbi/charge_smart.pbix in Power BI Desktop and click Refresh
```

Without AWS (local test only): set `USE_S3=false` in `.env`; the local `data/raw` folder then acts as bronze.

## Data quality checks

The pipeline stops if any check fails: unique hours, year complete (≥ 8,700 hours), no missing prices, prices within market limits, no negative generation, weather joined for ≥ 99 % of hours, and foreign keys from the fact table to both dimensions.

## Limitations

- Prices are **wholesale** day-ahead prices. A household pays grid fees, taxes and VAT on top, but these are mostly fixed per kWh, so the *difference* between hours carries over.
- One year of history describes patterns; it is not a price forecast.
- Weather is an average of 5 cities, not a full national grid.
- Each run reloads all raw files from S3 (full load, not incremental).

## Next steps

- Add more years and 15-minute data
- A forecasting model for tomorrow's cheapest hours from the weather forecast (the gold layer already holds price, weather and time features per hour)
- Schedule the pipeline (e.g. GitHub Actions or Airflow) and load only new files
