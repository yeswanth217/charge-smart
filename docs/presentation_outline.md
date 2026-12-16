# Presentation outline (about 10 minutes, 10 slides)

1. **Title** – Charge Smart: when is electricity cheapest for EV charging? Name, course, date.
2. **The problem** – Hourly prices in Germany swing a lot; dynamic tariffs pass this on; EV charging is the biggest flexible household load. Stakeholder: EV owner.
3. **Business question** – When to charge to pay the least, and how much do wind and solar lower the price?
4. **Data sources** – SMARD (price, generation, load), Open-Meteo (weather, 5 cities), holiday CSV. Show the formats table from `decisions.md`.
5. **Architecture** – the flowchart from the README: APIs → S3 bronze → DuckDB silver → DuckDB gold → Parquet → Power BI.
6. **Transformations** – 3–4 cleaning rules from `01_silver.sql` (milliseconds → timestamp, nulls, pivot long→wide, UTC vs local time).
7. **Star schema** – the ER diagram; grain = one hour; why season/holiday are in dim_date.
8. **Data quality** – the 8 checks, all PASS (screenshot of terminal output).
9. **Dashboard / findings** – live demo of the Power BI report: hour-of-day curve (workday 13:00 = 5.74 vs 19:00 = 14.72 ct/kWh), season slicer (summer vs winter), heatmap, wind + solar bands (13.6 ct below 20 % → negative above 100 %).
10. **Recommendation & limitations** – "Charge around midday (11:00–15:00), especially in summer and at weekends; in winter charge at night; avoid 18:00–21:00. On workdays midday is about 61 % cheaper than 19:00." Limits: wholesale vs retail price, one year of history, not a forecast; next steps: more years, forecast model, scheduling.

Tip: keep `code_walkthrough.md` open during questions.
