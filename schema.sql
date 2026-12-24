-- Home Energy Profiler. Dedicated database for synthetic data.
-- Use python sensor_simulator.py --setup to detect an incompatible older sensor_readings table.
-- Run this SQL directly only on an empty schema or a matching installation.
CREATE DATABASE IF NOT EXISTS home_energy CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE home_energy;

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id CHAR(20) PRIMARY KEY,
    version_tag VARCHAR(10) NOT NULL,
    first_day DATE NOT NULL,
    end_exclusive DATE NOT NULL,
    interval_minutes TINYINT UNSIGNED NOT NULL,
    random_seed BIGINT NOT NULL,
    household_list VARCHAR(100) NOT NULL,
    outages_enabled TINYINT NOT NULL,
    lifeline_enabled TINYINT NOT NULL,
    faults_enabled TINYINT NOT NULL,
    row_counts TEXT,
    imported_utc TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS active_run (
    slot_id TINYINT PRIMARY KEY,
    run_id CHAR(20) NOT NULL,
    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS households (
    run_id CHAR(20) NOT NULL,
    home_id CHAR(4) NOT NULL,
    occupants SMALLINT UNSIGNED NOT NULL,
    location_label VARCHAR(60) NOT NULL,
    timezone_name VARCHAR(32) NOT NULL,
    PRIMARY KEY (run_id,home_id),
    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS appliances (
    run_id CHAR(20) NOT NULL,
    home_id CHAR(4) NOT NULL,
    appliance VARCHAR(36) NOT NULL,
    category VARCHAR(30) NOT NULL,
    device_count SMALLINT UNSIGNED NOT NULL,
    max_input_w INT UNSIGNED NOT NULL,
    idle_w INT UNSIGNED NOT NULL,
    idle_state VARCHAR(25) NOT NULL,
    PRIMARY KEY (run_id,home_id,appliance),
    FOREIGN KEY (run_id,home_id) REFERENCES households(run_id,home_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS electricity_tariffs (
    run_id CHAR(20) NOT NULL,
    effective_from DATE NOT NULL,
    lifeline_rate DECIMAL(12,6) NOT NULL,
    standard_rate DECIMAL(12,6) NOT NULL,
    excess_rate DECIMAL(12,6) NOT NULL,
    lifeline_fee DECIMAL(12,6) NOT NULL,
    residential_fee DECIMAL(12,6) NOT NULL,
    lighting_fraction DECIMAL(6,4) NOT NULL,
    electrification_fraction DECIMAL(6,4) NOT NULL,
    PRIMARY KEY (run_id,effective_from),
    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS meter_readings (
    run_id CHAR(20) NOT NULL,
    home_id CHAR(4) NOT NULL,
    recorded_at DATETIME NOT NULL,
    interval_minutes TINYINT UNSIGNED NOT NULL,
    occupied_minutes TINYINT UNSIGNED NOT NULL,
    outage_minutes TINYINT UNSIGNED NOT NULL,
    meter_wm INT UNSIGNED NOT NULL,
    monitored_wm INT UNSIGNED NOT NULL,
    other_wm INT UNSIGNED NOT NULL,
    cumulative_wm BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (run_id,home_id,recorded_at),
    FOREIGN KEY (run_id,home_id) REFERENCES households(run_id,home_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sensor_readings (
    run_id CHAR(20) NOT NULL,
    home_id CHAR(4) NOT NULL,
    recorded_at DATETIME NOT NULL,
    appliance VARCHAR(36) NOT NULL,
    active_minutes TINYINT UNSIGNED NOT NULL,
    idle_minutes TINYINT UNSIGNED NOT NULL,
    standby_wm INT UNSIGNED NOT NULL,
    operating_state VARCHAR(25) NOT NULL,
    energy_wm INT UNSIGNED NOT NULL,
    observed_wm INT,
    quality_flag VARCHAR(16) NOT NULL,
    PRIMARY KEY (run_id,home_id,recorded_at,appliance),
    INDEX ix_device_history (run_id,home_id,appliance,recorded_at),
    FOREIGN KEY (run_id,home_id,appliance) REFERENCES appliances(run_id,home_id,appliance)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS monthly_bills (
    run_id CHAR(20) NOT NULL,
    home_id CHAR(4) NOT NULL,
    month_start DATE NOT NULL,
    meter_wm BIGINT UNSIGNED NOT NULL,
    tariff_class VARCHAR(20) NOT NULL,
    energy_ghs DECIMAL(12,2) NOT NULL,
    lighting_levy_ghs DECIMAL(12,2) NOT NULL,
    electrification_levy_ghs DECIMAL(12,2) NOT NULL,
    service_ghs DECIMAL(12,2) NOT NULL,
    estimated_total_ghs DECIMAL(12,2) NOT NULL,
    january_rates_total_ghs DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (run_id,home_id,month_start),
    FOREIGN KEY (run_id,home_id) REFERENCES households(run_id,home_id)
) ENGINE=InnoDB;

-- Each view selects only the active run. No summing across simulation scenarios.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_household_demand AS
SELECT m.run_id,m.home_id,m.recorded_at,DATE(m.recorded_at) AS usage_date,
       HOUR(m.recorded_at) AS usage_hour,WEEKDAY(m.recorded_at)>=5 AS is_weekend,
       m.interval_minutes,m.occupied_minutes,m.outage_minutes,m.meter_wm,
       (m.meter_wm*1.00000000)/60000 AS meter_kwh,
       (m.monitored_wm*1.00000000)/60000 AS monitored_kwh,
       (m.other_wm*1.00000000)/60000 AS other_kwh,
       (m.cumulative_wm*1.00000000)/60000 AS cumulative_kwh,
       (m.meter_wm*1.00000000)/(1000*m.interval_minutes) AS demand_kw
FROM meter_readings m JOIN active_run r ON r.slot_id=1 AND r.run_id=m.run_id;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_monthly_costs AS
SELECT b.run_id,b.home_id,b.month_start,b.tariff_class,
       (b.meter_wm*1.00000000)/60000 AS meter_kwh,b.energy_ghs,
       b.lighting_levy_ghs,b.electrification_levy_ghs,b.service_ghs,
       b.estimated_total_ghs,b.january_rates_total_ghs,
       b.estimated_total_ghs-b.january_rates_total_ghs AS rate_change_ghs
FROM monthly_bills b JOIN active_run r ON r.slot_id=1 AND r.run_id=b.run_id;

-- Valid observations only for usage. Null readings are never imputed as zero.
-- Appliance costs allocate the monthly energy component only, pro rata by kWh.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_clean_energy_costs AS
SELECT s.run_id,s.home_id,s.appliance,s.recorded_at,DATE(s.recorded_at) AS usage_date,
       HOUR(s.recorded_at) AS usage_hour,m.interval_minutes,m.outage_minutes,
       s.quality_flag,s.quality_flag='OK' AS is_valid_reading,
       s.operating_state AS usage_state,s.active_minutes,s.idle_minutes,
       (s.observed_wm*1.00000000)/m.interval_minutes AS raw_watts,
       CASE WHEN s.quality_flag='OK' THEN (s.observed_wm*1.00000000)/m.interval_minutes END AS watts,
       CASE WHEN s.quality_flag='OK' THEN (s.observed_wm*1.00000000)/60000 END AS kwh_used,
       CASE WHEN s.quality_flag='OK' THEN (s.standby_wm*1.00000000)/60000 END AS standby_kwh,
       CASE WHEN s.quality_flag='OK' THEN
            (s.observed_wm*1.00000000*b.energy_ghs)/NULLIF(b.meter_wm,0) END AS allocated_energy_ghs
FROM sensor_readings s
JOIN active_run r ON r.slot_id=1 AND r.run_id=s.run_id
JOIN meter_readings m ON m.run_id=s.run_id AND m.home_id=s.home_id AND m.recorded_at=s.recorded_at
JOIN monthly_bills b ON b.run_id=s.run_id AND b.home_id=s.home_id
  AND b.month_start=CAST(DATE_FORMAT(s.recorded_at,'%Y-%m-01') AS DATE);

-- The physical check uses simulated truth even when --faults is selected.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW vw_balance_checks AS
SELECT m.run_id,m.home_id,m.recorded_at,COUNT(s.appliance) AS device_count,
       SUM(s.energy_wm) AS device_sum_wm,m.meter_wm,m.other_wm,
       IF(SUM(s.energy_wm)=m.monitored_wm AND m.monitored_wm+m.other_wm=m.meter_wm
          AND (m.outage_minutes<m.interval_minutes OR m.meter_wm=0)
          AND MIN(s.active_minutes+s.idle_minutes+m.outage_minutes)=m.interval_minutes
          AND MAX(s.active_minutes+s.idle_minutes+m.outage_minutes)=m.interval_minutes,1,0) AS is_balanced
FROM meter_readings m JOIN active_run r ON r.slot_id=1 AND r.run_id=m.run_id
LEFT JOIN sensor_readings s ON s.run_id=m.run_id AND s.home_id=m.home_id AND s.recorded_at=m.recorded_at
GROUP BY m.run_id,m.home_id,m.recorded_at,m.meter_wm,m.monitored_wm,m.other_wm,
         m.outage_minutes,m.interval_minutes;
