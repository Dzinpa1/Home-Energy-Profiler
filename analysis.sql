-- Run after the import. Views always refer to one selected scenario.
USE home_energy;

-- 1. Confirm the selected scenario and the number of intervals.
SELECT s.run_id,s.first_day,s.end_exclusive,s.interval_minutes,s.household_list,s.random_seed,
       s.faults_enabled,s.lifeline_enabled
FROM simulation_runs s JOIN active_run a ON a.run_id=s.run_id AND a.slot_id=1;
SELECT COUNT(*) AS household_intervals, SUM(device_count) AS appliance_intervals,
       SUM(is_balanced=0) AS balance_errors
FROM vw_balance_checks;

-- 2. Peak here means the highest interval-average demand.
SELECT home_id,ROUND(SUM(meter_kwh),2) AS total_kwh,
       ROUND(SUM(monitored_kwh),2) AS monitored_kwh,ROUND(SUM(other_kwh),2) AS other_kwh,
       ROUND(100*SUM(monitored_kwh)/NULLIF(SUM(meter_kwh),0),2) AS coverage_pct,
       ROUND(MAX(demand_kw),4) AS peak_kw,ROUND(SUM(outage_minutes)/60,2) AS outage_hours
FROM vw_household_demand GROUP BY home_id ORDER BY home_id;

-- 3. Monthly estimated cost and counterfactual using January prices.
SELECT home_id,month_start,ROUND(meter_kwh,2) AS kwh,energy_ghs,
       lighting_levy_ghs,electrification_levy_ghs,service_ghs,estimated_total_ghs,
       january_rates_total_ghs,rate_change_ghs
FROM vw_monthly_costs ORDER BY home_id,month_start;

-- 4. Appliance totals. Energy charges exclude fixed fees and levies.
SELECT home_id,appliance,ROUND(SUM(kwh_used),3) AS kwh,ROUND(SUM(standby_kwh),3) AS standby_kwh,
       ROUND(SUM(allocated_energy_ghs),2) AS allocated_energy_ghs,
       SUM(is_valid_reading=0) AS flagged_intervals
FROM vw_clean_energy_costs GROUP BY home_id,appliance ORDER BY home_id,kwh DESC;

-- 5. Look at appliance contributions during the highest-demand intervals.
SELECT p.home_id,p.recorded_at,p.demand_kw,c.appliance,ROUND(c.watts,1) AS avg_w
FROM vw_household_demand p
JOIN (SELECT home_id,MAX(meter_wm) AS peak_wm FROM vw_household_demand GROUP BY home_id) x
  ON x.home_id=p.home_id AND x.peak_wm=p.meter_wm
JOIN vw_clean_energy_costs c ON c.home_id=p.home_id AND c.recorded_at=p.recorded_at
ORDER BY p.home_id,p.recorded_at,avg_w DESC;
