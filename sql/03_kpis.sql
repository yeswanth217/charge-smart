-- =====================================================================
-- 03_kpis.sql  (GOLD layer: KPI views used by the dashboard)
-- ---------------------------------------------------------------------
-- Every view joins the fact table with its dimensions = typical
-- star-schema query. The dashboard only reads these views.
-- =====================================================================

-- KPI 1: average price for every hour of the day (workday vs weekend)
CREATE OR REPLACE VIEW gold.v_price_by_hour AS
SELECT
    h.hour_key, h.hour_label, h.time_band, d.day_type,
    round(avg(f.price_ct_kwh), 2) AS avg_price_ct_kwh,
    count(*)                      AS hours_in_sample
FROM gold.fact_hourly_energy f
JOIN gold.dim_hour h USING (hour_key)
JOIN gold.dim_date d USING (date_key)
GROUP BY ALL
ORDER BY d.day_type, h.hour_key;

-- KPI 2: average price per weekday
CREATE OR REPLACE VIEW gold.v_price_by_weekday AS
SELECT
    d.weekday_num, d.weekday_name,
    round(avg(f.price_ct_kwh), 2) AS avg_price_ct_kwh
FROM gold.fact_hourly_energy f
JOIN gold.dim_date d USING (date_key)
GROUP BY ALL
ORDER BY d.weekday_num;

-- KPI 3: average price and wind/solar share per month
CREATE OR REPLACE VIEW gold.v_price_by_month AS
SELECT
    d.month_num, d.month_name, d.season,
    round(avg(f.price_ct_kwh), 2)         AS avg_price_ct_kwh,
    round(avg(f.wind_solar_share_pct), 1) AS avg_wind_solar_share_pct,
    sum(CASE WHEN f.is_negative_price THEN 1 ELSE 0 END) AS negative_price_hours
FROM gold.fact_hourly_energy f
JOIN gold.dim_date d USING (date_key)
GROUP BY ALL
ORDER BY d.month_num;

-- KPI 4: heatmap month x hour
CREATE OR REPLACE VIEW gold.v_heatmap_month_hour AS
SELECT
    d.month_num, d.month_name, f.hour_key,
    round(avg(f.price_ct_kwh), 2) AS avg_price_ct_kwh
FROM gold.fact_hourly_energy f
JOIN gold.dim_date d USING (date_key)
GROUP BY ALL;

-- KPI 5: does wind + solar make electricity cheaper?
CREATE OR REPLACE VIEW gold.v_price_by_wind_solar_band AS
SELECT
    CASE WHEN wind_solar_share_pct < 20 THEN '1) < 20 %'
         WHEN wind_solar_share_pct < 40 THEN '2) 20-40 %'
         WHEN wind_solar_share_pct < 60 THEN '3) 40-60 %'
         WHEN wind_solar_share_pct < 80 THEN '4) 60-80 %'
         ELSE '5) >= 80 %' END              AS wind_solar_band,
    round(avg(price_ct_kwh), 2)             AS avg_price_ct_kwh,
    count(*)                                AS hours
FROM gold.fact_hourly_energy
WHERE wind_solar_share_pct IS NOT NULL
GROUP BY ALL
ORDER BY wind_solar_band;

-- KPI 6: headline numbers for the whole year
CREATE OR REPLACE VIEW gold.v_headline AS
SELECT
    round(avg(price_ct_kwh), 2)                                    AS avg_price_ct_kwh,
    round(min(price_ct_kwh), 2)                                    AS min_price_ct_kwh,
    round(max(price_ct_kwh), 2)                                    AS max_price_ct_kwh,
    sum(CASE WHEN is_negative_price THEN 1 ELSE 0 END)             AS negative_price_hours,
    round(avg(wind_solar_share_pct), 1)                            AS avg_wind_solar_share_pct,
    round(corr(price_eur_mwh, wind_solar_share_pct), 2)            AS corr_price_vs_wind_solar,
    count(*)                                                       AS total_hours
FROM gold.fact_hourly_energy;
