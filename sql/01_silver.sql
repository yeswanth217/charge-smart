-- =====================================================================
-- 01_silver.sql  (TRANSFORM -> SILVER layer)
-- ---------------------------------------------------------------------
-- Reads the raw bronze files (JSON + CSV), cleans them and joins them
-- into ONE table with one row per hour.
--
-- {{BRONZE}} is replaced by Python with either
--   s3://<bucket>/bronze      (cloud)   or   data/raw   (local test)
--
-- Cleaning rules (be ready to explain each one):
--   1. SMARD stores time as milliseconds since 1970 (UTC) -> real timestamp
--   2. Open-Meteo stores time as text "2025-01-01T00:00" (UTC) -> timestamp
--   3. Empty hours (null values at the end of a SMARD week file) are dropped
--   4. Duplicates are removed (one value per series per hour)
--   5. Weather of 5 cities is averaged into one "Germany" value per hour
--   6. All joins happen on UTC time (no duplicate/missing hours at the
--      daylight-saving switch); local Berlin time is added at the end
-- =====================================================================

SET TimeZone = 'UTC';
CREATE SCHEMA IF NOT EXISTS silver;

-- ---------------------------------------------------------------- SMARD
-- raw shape: {"series": [[timestamp_ms, value], ...]}
-- -> one row per (series_name, hour)
CREATE OR REPLACE TABLE silver.smard_long AS
WITH exploded AS (
    SELECT
        regexp_extract(filename, 'smard[/\\]([a-z_]+)[/\\]', 1) AS series_name,
        unnest(series)                                           AS point
    FROM read_json('{{BRONZE}}/smard/*/*.json', filename = true)
)
SELECT DISTINCT
    series_name,
    timezone('UTC', to_timestamp(point[1] / 1000)) AS ts_utc,   -- rule 1
    point[2]                                       AS value
FROM exploded
WHERE point[2] IS NOT NULL;                                      -- rule 3

-- long -> wide: one column per series, one row per hour  (rule 4)
CREATE OR REPLACE TABLE silver.energy_hourly AS
SELECT
    ts_utc,
    max(value) FILTER (WHERE series_name = 'price')         AS price_eur_mwh,
    max(value) FILTER (WHERE series_name = 'wind_onshore')  AS wind_onshore_mwh,
    max(value) FILTER (WHERE series_name = 'wind_offshore') AS wind_offshore_mwh,
    max(value) FILTER (WHERE series_name = 'solar')         AS solar_mwh,
    max(value) FILTER (WHERE series_name = 'load')          AS load_mwh
FROM silver.smard_long
GROUP BY ts_utc;

-- ---------------------------------------------------------------- weather
-- raw shape: {"hourly": {"time": [...], "temperature_2m": [...], ...}}
-- unnest() of several lists in one SELECT keeps them aligned by position
CREATE OR REPLACE TABLE silver.weather_city_hourly AS
SELECT
    regexp_extract(filename, '([a-z_]+)\.json$', 1)          AS city,
    CAST(unnest(hourly.time) AS TIMESTAMP)                   AS ts_utc,       -- rule 2
    CAST(unnest(hourly.temperature_2m) AS DOUBLE)            AS temperature_c,
    CAST(unnest(hourly.wind_speed_100m) AS DOUBLE)           AS wind_speed_kmh,
    CAST(unnest(hourly.shortwave_radiation) AS DOUBLE)       AS solar_radiation_wm2,
    CAST(unnest(hourly.cloud_cover) AS DOUBLE)               AS cloud_cover_pct
FROM read_json('{{BRONZE}}/weather/*.json', filename = true);

CREATE OR REPLACE TABLE silver.weather_hourly AS               -- rule 5
SELECT
    ts_utc,
    round(avg(temperature_c), 1)       AS temperature_c,
    round(avg(wind_speed_kmh), 1)      AS wind_speed_kmh,
    round(avg(solar_radiation_wm2), 0) AS solar_radiation_wm2,
    round(avg(cloud_cover_pct), 0)     AS cloud_cover_pct,
    count(*)                           AS cities_reporting
FROM silver.weather_city_hourly
WHERE temperature_c IS NOT NULL
GROUP BY ts_utc;

-- ---------------------------------------------------------------- holidays (CSV)
CREATE OR REPLACE TABLE silver.holidays AS
SELECT CAST(holiday_date AS DATE) AS holiday_date, holiday_name
FROM read_csv('{{BRONZE}}/reference/*.csv', header = true);

-- ---------------------------------------------------------------- final silver table
CREATE OR REPLACE TABLE silver.energy_weather_hourly AS
SELECT
    e.ts_utc,
    timezone('Europe/Berlin', timezone('UTC', e.ts_utc)) AS ts_local,   -- rule 6
    e.price_eur_mwh,
    e.wind_onshore_mwh,
    e.wind_offshore_mwh,
    e.solar_mwh,
    e.load_mwh,
    w.temperature_c,
    w.wind_speed_kmh,
    w.solar_radiation_wm2,
    w.cloud_cover_pct
FROM silver.energy_hourly e
LEFT JOIN silver.weather_hourly w USING (ts_utc)
WHERE e.price_eur_mwh IS NOT NULL
  AND year(timezone('Europe/Berlin', timezone('UTC', e.ts_utc))) = {{YEAR}}
ORDER BY e.ts_utc;
