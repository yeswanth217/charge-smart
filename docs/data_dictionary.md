# Data dictionary

## gold.fact_hourly_energy  (grain: one hour, 8,760 rows)

| Column | Type | Meaning | Source |
|---|---|---|---|
| date_key | INTEGER | FK to dim_date, local date as YYYYMMDD | derived |
| hour_key | INTEGER | FK to dim_hour, local hour 0–23 | derived |
| ts_utc | TIMESTAMP | Start of the hour in UTC (unique per row) | SMARD |
| ts_local | TIMESTAMP | Start of the hour in Europe/Berlin time | derived |
| price_eur_mwh | DOUBLE | Day-ahead wholesale price, bidding zone DE-LU | SMARD 4169 |
| price_ct_kwh | DOUBLE | Same price in cent per kWh (÷ 10) | derived |
| is_negative_price | BOOLEAN | Price below zero | derived |
| wind_onshore_mwh | DOUBLE | Onshore wind generation in that hour | SMARD 4067 |
| wind_offshore_mwh | DOUBLE | Offshore wind generation | SMARD 1225 |
| solar_mwh | DOUBLE | Photovoltaic generation | SMARD 4068 |
| load_mwh | DOUBLE | Total electricity consumption | SMARD 410 |
| wind_solar_share_pct | DOUBLE | (wind on + wind off + solar) ÷ load × 100. Can exceed 100 % (exports) | derived |
| temperature_c | DOUBLE | Air temperature at 2 m, average of 5 cities | Open-Meteo |
| wind_speed_kmh | DOUBLE | Wind speed at 100 m, average of 5 cities | Open-Meteo |
| solar_radiation_wm2 | DOUBLE | Shortwave radiation (sunshine strength) | Open-Meteo |
| cloud_cover_pct | DOUBLE | Cloud cover | Open-Meteo |

## gold.dim_date  (one row per day, 365 rows)

| Column | Meaning |
|---|---|
| date_key | PK, YYYYMMDD |
| full_date | The date |
| year, month_num, month_name, day_of_month | Calendar parts |
| weekday_num | 1 = Monday … 7 = Sunday (ISO) |
| weekday_name | Monday … Sunday |
| is_weekend | Saturday or Sunday |
| is_holiday, holiday_name | Nationwide public holiday (from CSV) |
| season | Winter (Dec–Feb), Spring, Summer, Autumn |
| day_type | "Weekend/Holiday" or "Workday" |

## gold.dim_hour  (24 rows)

| Column | Meaning |
|---|---|
| hour_key | PK, 0–23 local time |
| hour_label | "00:00" … "23:00" |
| time_band | Night (0–5), Morning (6–9), Midday (10–15), Evening peak (16–20), Late evening (21–23) |

## KPI views (gold)

| View | Answers |
|---|---|
| v_price_by_hour | Average price per hour of day, workday vs weekend |
| v_price_by_weekday | Average price per weekday |
| v_price_by_month | Price, wind/solar share and negative-price hours per month |
| v_heatmap_month_hour | Price per month × hour |
| v_price_by_wind_solar_band | Average price when wind+solar cover <20 %, 20–40 % … of demand |
| v_headline | Year totals: average/min/max price, negative hours, correlation price vs wind+solar |

## Silver tables

| Table | Content |
|---|---|
| silver.smard_long | One row per series per hour (long format) |
| silver.energy_hourly | SMARD pivoted to one row per hour |
| silver.weather_city_hourly | One row per city per hour |
| silver.weather_hourly | Weather averaged over 5 cities |
| silver.holidays | Holiday CSV with proper date type |
| silver.energy_weather_hourly | Energy + weather joined, filtered to 2025 local time |
