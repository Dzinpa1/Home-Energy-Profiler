-- Read-only Stage 3 queries. Execute after selecting the full default 2025 run.
-- The active views protect totals from duplicate simulation runs.
USE home_energy;

-- A. One row per household. Peak is an interval average.
SELECT home_id, ROUND(SUM(meter_kwh),6) AS kwh,
       ROUND(SUM(meter_kwh)/COUNT(DISTINCT usage_date),6) AS average_daily_kwh,
       ROUND(100*SUM(monitored_kwh)/NULLIF(SUM(meter_kwh),0),6) AS monitored_pct,
       ROUND(SUM(other_kwh),6) AS other_kwh,
       ROUND(MAX(demand_kw),6) AS peak_interval_kw,
       ROUND(100*AVG(demand_kw)/NULLIF(MAX(demand_kw),0),6) AS load_factor_pct,
       ROUND(SUM(outage_minutes)/60.0,4) AS outage_hours
FROM vw_household_demand GROUP BY home_id ORDER BY home_id;

-- B. Compare day types by daily means, including outage days in the energy profile.
SELECT home_id,IF(WEEKDAY(usage_date)>=5,'Weekend','Weekday') AS day_type,
       COUNT(DISTINCT usage_date) AS day_count,
       ROUND(SUM(meter_kwh)/COUNT(DISTINCT usage_date),6) AS daily_kwh
FROM vw_household_demand GROUP BY home_id,day_type ORDER BY home_id,day_type;

-- C. Mean demand for each local hour. Each hour has four equal-duration samples per day.
SELECT home_id,IF(WEEKDAY(usage_date)>=5,'Weekend','Weekday') AS day_type,usage_hour,
       ROUND(AVG(demand_kw),6) AS mean_kw
FROM vw_household_demand GROUP BY home_id,day_type,usage_hour
ORDER BY home_id,day_type,usage_hour;

-- D. Join only AFTER summing the meter data. Use whole-home consumption as the denominator.
SELECT a.home_id,a.appliance,ROUND(SUM(a.kwh_used),6) AS device_kwh,
       ROUND(100*SUM(a.kwh_used)/NULLIF(MAX(h.household_kwh),0),6) AS share_pct,
       ROUND(SUM(a.standby_kwh),6) AS standby_kwh,
       ROUND(SUM(a.allocated_energy_ghs),2) AS energy_charge_ghs,
       SUM(1-a.is_valid_reading) AS invalid_intervals
FROM vw_clean_energy_costs a
JOIN (SELECT home_id,SUM(meter_kwh) AS household_kwh
      FROM vw_household_demand GROUP BY home_id) h ON h.home_id=a.home_id
GROUP BY a.home_id,a.appliance ORDER BY a.home_id,device_kwh DESC;

-- E. Hold usage fixed and compare the scheduled rates with January rates all year.
SELECT home_id,SUM(estimated_total_ghs) AS estimated_ghs,
       SUM(january_rates_total_ghs) AS fixed_price_ghs,SUM(rate_change_ghs) AS difference_ghs
FROM vw_monthly_costs GROUP BY home_id ORDER BY home_id;

-- F. Counterfactual monthly decomposition with January as the reference price.
-- The tariff-gap term also depends on the quantity used in each month.
SELECT c.home_id,c.month_start,ROUND(c.meter_kwh,6) AS kwh,c.estimated_total_ghs,
       c.estimated_total_ghs-p.estimated_total_ghs AS monthly_delta_ghs,
       c.january_rates_total_ghs-p.january_rates_total_ghs AS usage_change_ghs,
       c.rate_change_ghs-p.rate_change_ghs AS tariff_gap_change_ghs
FROM vw_monthly_costs c
LEFT JOIN vw_monthly_costs p ON c.home_id=p.home_id AND p.month_start=DATE_SUB(c.month_start,INTERVAL 1 MONTH)
ORDER BY c.home_id,c.month_start;

-- G. Use exact integer energy over fixed intervals to identify ties. Show unmonitored load once.
SELECT m.home_id,m.recorded_at,c.appliance AS load_name,ROUND(c.watts/1000,6) AS average_kw
FROM vw_household_demand m
JOIN (SELECT home_id,MAX(meter_wm) AS mx FROM vw_household_demand GROUP BY home_id) f
  ON f.home_id=m.home_id AND f.mx=m.meter_wm
JOIN vw_clean_energy_costs c ON c.home_id=m.home_id AND c.recorded_at=m.recorded_at
UNION ALL
SELECT m.home_id,m.recorded_at,'Other',ROUND(m.other_kwh*60/m.interval_minutes,6)
FROM vw_household_demand m
JOIN (SELECT home_id,MAX(meter_wm) AS mx FROM vw_household_demand GROUP BY home_id) f
  ON f.home_id=m.home_id AND f.mx=m.meter_wm
ORDER BY home_id,recorded_at,average_kw DESC;

-- H. Seasonal bins used by this simulation, with mean energy per day.
SELECT home_id,
       CASE WHEN MONTH(usage_date)<=4 THEN 'Dry'
            WHEN MONTH(usage_date) BETWEEN 6 AND 8 THEN 'Rainy' ELSE 'Transition' END AS period_label,
       COUNT(DISTINCT usage_date) AS day_count,
       ROUND(SUM(meter_kwh)/COUNT(DISTINCT usage_date),6) AS daily_kwh
FROM vw_household_demand GROUP BY home_id,period_label ORDER BY home_id,period_label;
