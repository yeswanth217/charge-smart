-- =====================================================================
-- 02_gold_star_schema.sql  (GOLD layer = star schema)
-- ---------------------------------------------------------------------
--                 dim_date
--                    |
--   dim_hour --- fact_hourly_energy
--
-- Grain of the fact table: ONE ROW = ONE HOUR in Germany.
-- Facts (numbers we aggregate): price, generation, load, weather.
-- Dimensions (how we slice them): date (day, weekday, month, season,
--   holiday) and hour of day (with a time band like "Evening peak").
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS gold;

-- ---------------------------------------------------------------- dim_date
CREATE OR REPLACE TABLE gold.dim_date AS
WITH days AS (
    SELECT CAST(d AS DATE) AS full_date
    FROM range(DATE '{{YEAR}}-01-01', DATE '{{NEXT_YEAR}}-01-01', INTERVAL 1 DAY) t(d)
)
SELECT
    CAST(strftime(full_date, '%Y%m%d') AS INTEGER)  AS date_key,      -- e.g. 20250314
    full_date,
    year(full_date)                                  AS year,
    month(full_date)                                 AS month_num,
    strftime(full_date, '%b')                        AS month_name,
    day(full_date)                                   AS day_of_month,
    isodow(full_date)                                AS weekday_num,   -- 1 = Monday
    strftime(full_date, '%A')                        AS weekday_name,
    isodow(full_date) >= 6                           AS is_weekend,
    h.holiday_name IS NOT NULL                       AS is_holiday,
    h.holiday_name,
    CASE WHEN month(full_date) IN (12, 1, 2) THEN 'Winter'
         WHEN month(full_date) IN (3, 4, 5)  THEN 'Spring'
         WHEN month(full_date) IN (6, 7, 8)  THEN 'Summer'
         ELSE 'Autumn' END                           AS season,
    CASE WHEN isodow(full_date) >= 6 OR h.holiday_name IS NOT NULL
         THEN 'Weekend/Holiday' ELSE 'Workday' END   AS day_type
FROM days
LEFT JOIN silver.holidays h ON h.holiday_date = days.full_date;

-- ---------------------------------------------------------------- dim_hour
CREATE OR REPLACE TABLE gold.dim_hour AS
SELECT
    CAST(h AS INTEGER)                    AS hour_key,     -- 0 ... 23 (local time)
    lpad(CAST(h AS VARCHAR), 2, '0') || ':00' AS hour_label,
    CASE WHEN h BETWEEN 0 AND 5   THEN 'Night'
         WHEN h BETWEEN 6 AND 9   THEN 'Morning'
         WHEN h BETWEEN 10 AND 15 THEN 'Midday'
         WHEN h BETWEEN 16 AND 20 THEN 'Evening peak'
         ELSE 'Late evening' END          AS time_band
FROM range(0, 24) t(h);

-- ---------------------------------------------------------------- fact_hourly_energy
CREATE OR REPLACE TABLE gold.fact_hourly_energy AS
SELECT
    CAST(strftime(ts_local, '%Y%m%d') AS INTEGER)        AS date_key,   -- FK -> dim_date
    CAST(hour(ts_local) AS INTEGER)                      AS hour_key,   -- FK -> dim_hour
    ts_utc,                                                             -- unique per row
    ts_local,
    -- price
    price_eur_mwh,
    round(price_eur_mwh / 10, 2)                         AS price_ct_kwh,  -- 1 EUR/MWh = 0.1 ct/kWh
    price_eur_mwh < 0                                    AS is_negative_price,
    -- generation and demand
    wind_onshore_mwh,
    wind_offshore_mwh,
    solar_mwh,
    load_mwh,
    round(100 * (wind_onshore_mwh + wind_offshore_mwh + solar_mwh) / nullif(load_mwh, 0), 1)
                                                         AS wind_solar_share_pct,
    -- weather (average of 5 cities)
    temperature_c,
    wind_speed_kmh,
    solar_radiation_wm2,
    cloud_cover_pct
FROM silver.energy_weather_hourly;
