# Home Energy Profiler: Household Electricity Usage, 2025 PURC Tariff Analysis, and Power BI Architecture

**Technical Documentation & Evaluation Report**  
**Dataset Run:** `59addeae19a44a550310` (`seed = 42`, Jan–Dec 2025, Tema, Ghana, GMT)  
**Stack:** Python 3.10+ · MySQL (`home_energy`) · Power BI (`PBIP` / `TMDL` / `PBIR` / 12 Deneb Vega v5 visuals) · Live HTML Dashboard  
**Live Dashboard:** [dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/) · **Repository:** [github.com/Dzinpa1/Home-Energy-Profiler](https://github.com/Dzinpa1/Home-Energy-Profiler)

---

## Summary

Under tiered electricity tariffs that change mid-year, households often struggle to tell whether a higher monthly bill came from using more electricity, a tariff hike, or overlapping heavy appliances. This report documents the design, calculations, data model, and testing behind **Home Energy Profiler**—an end-to-end residential electricity analysis system covering **3 simulated Ghanaian homes (`GH01`, `GH02`, `GH03`)** and **20 monitored appliances** across all **365 days of 2025** at 15-minute intervals (`105,120` whole-home meter rows and `700,800` appliance rows; `805,920` records total). Energy is stored as whole integer watt-minutes (`60,000 W·min = 1 kWh`) to prevent rounding drift, billed against official **2025 Ghana Public Utilities Regulatory Commission (PURC)** residential tariffs, and verified across Python, MySQL, a 14-table Power BI Star Schema (`76` DAX measures), and a live HTML dashboard hosted on GitHub Pages. Across the 2025 run (`5,776.57 kWh`; `GHS 10,983.57`), three comparisons show that: (1) mid-year PURC rate increases added **GHS 1,012.83 (+10.2%)** above January rates—causing `GH03`'s May bill to rise **+GHS 15.23** even though usage fell **37.41 kWh**; (2) hourly averaging hides **38.2%–46.8%** of real 15-minute peak demand without changing total energy or bills; and (3) cutting active use of each home's main appliance by **10%** saves **2.8× to 11.0×** more than eliminating all standby power.

---

## 1. Introduction

### 1.1 Problem Statement
In Ghana's residential electricity market, regular utility meters leave households with two practical blind spots:
1. **Usage vs. Tariff Hikes:** Electricity is billed in stepped blocks (`0–300 kWh` vs. `301+ kWh`) plus percentage levies and a fixed monthly service fee, with PURC rate revisions during the year. When a monthly bill goes up, a single meter total cannot separate **higher electricity use** from **higher tariff rates**.
2. **Appliance Costs & Peak Demand:** Standard meters record total household energy, but cannot show which appliances drive spending, which loads run together during peak demand, how much power goes to standby versus active use, or how much sits on unmonitored circuits.

### 1.2 How the Project Evolved
Home Energy Profiler started as a 7-day (`4,032`-reading) prototype using a flat MySQL view (`vw_clean_energy_costs`) and a flat rate of `GHS 1.80/kWh`. Reviewing that early build from an electrical engineering and BI modelling perspective revealed five clear flaws that prompted a full rebuild:
- **Unrealistic test spikes:** Adding random `4,200–7,500 W` spikes to every appliance (including a `7.49 kW` TV reading) inflated total bills by **29.3%** while still marking them as "valid."
- **Wrong standby labels:** Treating any reading under `15 W` as "standby" mislabelled working LED lights and refrigerator compressor pauses as standby waste.
- **Skewed average power:** Averaging all readings above `0 W` mixed standby draw and test spikes into normal operating power (reporting `2,421.56 W` for an iron modelled at `1,000–1,600 W`).
- **Missing household peak metrics:** Single-appliance peaks were tracked without measuring simultaneous household **maximum demand (kW)** or **load factor (%)**, and a 7-day window missed seasonal cooling and monthly tariff blocks.
- **Flat table design:** Keeping everything in one table risked double-counting whole-home meters alongside appliance readings.

### 1.3 Scope
This project focuses on **descriptive, diagnostic, and what-if tariff analysis**:
- **Location & Tariffs:** Tema, Ghana (`Africa/Accra`, GMT), priced against official 2025 PURC residential tariff schedules (`1 Oct 2024`, `3 May 2025`, `1 Jul 2025`, `1 Oct 2025`).
- **Simulated Homes:** Three household profiles (`GH01`: 2 occupants / 4 appliances; `GH02`: 4 occupants / 7 appliances; `GH03`: 5 occupants / 9 appliances) covering 9 appliance types over all 365 days of 2025 (`1 Jan 2025 00:00` – `31 Dec 2025 23:45 GMT`).
- **Scope Boundary:** All readings are **simulated** (`seed = 42`), grounded in published Ghanaian household studies and utility statistics. The goal is to demonstrate clean data engineering, tariff calculations, and Power BI modelling—**not** to represent real customer accounts or national averages. Forecasting and live smart-meter ingestion are planned for future work.

### 1.4 What Was Built
1. **Minute-Level Load & Billing Simulator (`sensor_simulator.py`):** Simulates appliance cycles, unmonitored household load, and 41 ECG power outages, rolling them up into whole integer watt-minutes for both main meters and individual appliances with zero rounding drift.
2. **2025 PURC Tariff & Rate-Impact Calculator:** Applies stepped monthly blocks (`0–300` / `301+ kWh`), mid-month tariff changes, levies (`3%` public lighting + `2%` electrification), service fees (`GHS 10.73`), and a constant January-rate comparison to isolate price hikes.
3. **Power BI Star Schema (`home_energy_profiler.pbip`):** Built in TMDL/PBIR (`compatibilityLevel 1606`) with `14` tables, `9` one-to-many relationships, `76` DAX measures in 5 folders, `CSV`/`MySQL` Power Query parameters, and `12` custom Vega v5 Deneb visuals (including a single-scale hourly appliance chart and a standby cost donut breakdown).
4. **Verified Numbers & Live Web Version:** Checked across Python unit tests (`8/8`), snapshot validation (`105,120` meter / `700,800` appliance rows), MySQL-to-Python comparisons (`0` mismatches), Power BI Desktop, and a live interactive HTML version at [dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/).

---

## 2. Background & References

### 2.1 Why Simulated Ghanaian Data Instead of an Existing Dataset?
Public, multi-month, 15-minute appliance datasets for West African households are rare. We reviewed the German Open Power System Data (`DE05`, 2016) dataset because it provides a year of 15-minute sub-metered readings, but **ruled it out**: European heating loads, climate, tariffs, grid reliability, and occupancy habits do not fit coastal Ghanaian homes.

Instead, the simulation's appliance lists, daily schedules, power ratings, outage rates, and pricing are anchored in published Ghanaian sources:
- **Sakah et al. (2019), LBNL [1]:** Monitored 60 urban homes in Tema, Ghana at 30-minute appliance and hourly meter resolution; guides the appliance mix and evening-heavy usage curve.
- **Mertens (2021), TU Darmstadt [2]:** Tema residential cooling study (Section 5.1.3); guides monthly air-conditioning use across dry, rainy, and transition periods.
- **Ghana Statistical Service (2021) [3]:** Population and Housing Census Volume 3 Highlights; provides household size context (`2`, `4`, and `5` occupants).
- **Energy Commission of Ghana (2021, 2026) [4, 5]:** Domestic appliance rating examples guide power scale; 2026 Key Energy Statistics (Table 3.16) reports **12.2 annual interruptions** and **21.5 outage hours** for the 2025 ECG Metro category, setting daily outage probability (`12.2 / 365`) and outage lengths (`25–186 min`).
- **PURC Tariff Gazettes (2024–2025) & Energy Sector Levies Act (2025) [6–11]:** Provide exact unit rates, the `300 kWh` block threshold, service fees (`GHS 10.730886` standard / `GHS 2.13` lifeline), and statutory levies (`3%` + `2%`).

### 2.2 Core Design Rules
1. **No Double-Counting:** Whole-home meter totals already equal monitored appliances plus unmonitored loads. Appliance rows are never added to meter rows, and cumulative meter registers are never summed across intervals.
2. **Clean Default Data with Optional Fault Testing:** Real smart meters output clean readings most of the time; negative-watt glitches were removed from the default dataset (`100.0%` valid) and placed behind an optional `--faults` flag (`0.2%` missing, `0.1%` negative) that blanks invalid readings without altering actual energy totals.
3. **Easy Offline Refresh:** Most reviewers will not have a local MySQL server installed, so Power BI defaults to reading the bundled CSV snapshots (`DataSourceMode = "CSV"`) while still supporting live MySQL (`DataSourceMode = "MySQL"`).

### 2.3 Key Terms & Formulas

| Term | How It Is Defined | Engineering Note |
|---|---|---|
| **Watt-Minute (`W·min`)** | Whole integer product of real power (W) and time (min) | `60,000 W·min = 1.000000 kWh`; avoids floating-point rounding drift |
| **Interval Energy (`kWh`)** | $E_t = \text{watt\_minutes}_t / 60{,}000$ | Can be summed safely across time and homes |
| **Interval Power (`kW`)** | $P_t = \text{watt\_minutes}_t / (\Delta t \times 1{,}000)$, with $\Delta t = 15\text{ min}$ | 15-minute average real power; not instant motor startup current |
| **Peak Demand (`kW`)** | $P_{\max} = \max_t P_{t,\text{meter}}$ across all whole-home intervals | Captures multiple appliances running at the same time |
| **Load Factor (`%`)** | $\text{LF} = \frac{E_{\text{annual}} / 8{,}760}{P_{\max}} \times 100$ | Compares average usage to the single highest peak |
| **Active Time (`%`)** | $\text{Active minutes} / \text{Supplied minutes} \times 100$ | Outage minutes are excluded from the denominator |
| **Operating States (5)** | `Operating`, `Standby`, `Compressor idle`, `Off`, `Supply interrupted` | Standby applies to TV & AC; fridge compressor pauses are tracked separately |
| **Share Monitored (`%`)** | $\sum E_{\text{monitored}} / \sum E_{\text{meter}} \times 100$ | The remainder is unmonitored load, not theft or electrical loss |

---

## 3. Methodology & System Design

### 3.1 System Architecture
The project is split into four clean layers—**Data Generation**, **Storage & SQL**, **Power BI Star Schema**, and **Dashboards & Checks**—shown in **Figure 1**.

![Project Architecture and Power BI Star Schema](figures/fig5_system_architecture.svg)
*Figure 1: Four-layer project workflow from minute-level simulation to Power BI Star Schema, live HTML dashboard, and automated tests.*

#### Power BI Star Schema (`home_energy_profiler.SemanticModel`)
Keeping whole-home meters, appliance readings, and monthly bills in separate fact tables prevents double-counting and keeps filter paths clear (`compatibilityLevel 1606`, Auto Date/Time turned off, implicit measures disabled):

```mermaid
erDiagram
    DimDate ||--o{ FactMeterReadings : "usage_date (1:*)"
    DimDate ||--o{ FactSensorReadings : "usage_date (1:*)"
    DimDate ||--o{ FactMonthlyBills : "month_start (1:*)"
    DimHousehold ||--o{ FactMeterReadings : "home_id (1:*)"
    DimHousehold ||--o{ FactSensorReadings : "home_id (1:*)"
    DimHousehold ||--o{ FactMonthlyBills : "home_id (1:*)"
    Hour ||--o{ FactMeterReadings : "usage_hour (1:*)"
    Hour ||--o{ FactSensorReadings : "usage_hour (1:*)"
    DimAppliance ||--o{ FactSensorReadings : "appliance (1:*)"
```

- **Dimension Tables (5):** `DimDate` (marked as the official Date table, with `Season` and `DayType`), `Hour` (`0–23`), `DimHousehold` (`GH01`–`GH03`), `DimAppliance` (9 types), and `DimTariff` (4 PURC periods).
- **Fact Tables (3):**
  - `FactMeterReadings` (`105,120` rows; one row per home per 15-min interval) — whole-home kWh, peak demand (kW), load factor, unmonitored kWh, and outage hours.
  - `FactSensorReadings` (`700,800` rows; one row per home, appliance, and 15-min interval) — appliance costs, hourly power profiles, operating states, standby draw, and high-load intervals (`≥ 1,000 W`).
  - `FactMonthlyBills` (`36` rows; one row per home per month) — tiered PURC bills, levies, service fees, January-rate baselines, and tariff hike impact.
- **Measures & Helper Tables (6):** `_Measures` (`76` active DAX measures in 5 display folders with `0` unused measures) plus 5 UI helper tables (`Daily view`, `Detail period`, `Inspection hour`, `Log view`, `Refresh log`).
- **Data Source Parameters (`expressions.tmdl`):** `DataSourceMode = "CSV"` (default, reads `SnapshotFolder`) or `"MySQL"` (`MySqlServer` / `MySqlDatabase`).

### 3.2 Household Profiles & Simulation Rules (`sensor_simulator.py`)
Each home is simulated minute by minute (`525,600` minutes/year, `seed = 42`) and grouped cleanly into 15-minute intervals:

| Home | Occupants | Appliances Monitored | Appliance List | Unmonitored Load |
|---|---:|---:|---|---|
| **GH01** | 2 | 4 | TV, Fan, LED Lighting (4 lamps), Iron | `12 W` base + short `12–60 W` bursts |
| **GH02** | 4 | 7 | GH01 (6 lamps) + Refrigerator, Electric Kettle, Washing Machine | `16 W` base + short `12–60 W` bursts |
| **GH03** | 5 | 9 | GH02 (8 lamps) + Air Conditioner, Water Heater | `18 W` base + short `12–60 W` bursts |

**How appliance behaviour is modelled:**
- **Short high-watt bursts:** Running a `2,000 W` kettle for `3` minutes uses `6,000 W·min = 0.100 kWh`, which averages out to `400 W` across the 15-minute interval.
- **Cycling appliances:** The refrigerator cycles its compressor every hour (keeping `Compressor idle` separate from standby); the washing machine runs heat, wash, rinse, and spin stages (peaking on Saturdays); the iron and water heater cycle during active sessions.
- **Standby capture:** TV and AC standby energy includes idle minutes even inside mixed active intervals.
- **Power outages:** Daily outage draws (`p = 12.2 / 365`, lasting `25–186 min`) drop all appliances to `0 W` (`Supply interrupted`) without fabricating missing usage.

### 3.3 Energy & Billing Equations

#### Energy Balance & Interval Power
For household $h$ in 15-minute interval $t$, total meter watt-minutes equal the exact sum of monitored appliances plus unmonitored load:

$$W^{\text{meter}}_{h,t} = \sum_{a \in \mathcal{A}_h} W_{h,a,t} + W^{\text{other}}_{h,t}$$

$$E_{h,t} = \frac{W^{\text{meter}}_{h,t}}{60{,}000}\text{ (kWh)}, \qquad P_{h,t} = \frac{W^{\text{meter}}_{h,t}}{15 \times 1{,}000}\text{ (kW)}$$

#### 2025 PURC Tiered Residential Billing
Daily household energy $E_{h,d}$ accumulates across each calendar month $m$. Each day uses the active PURC rate $r_1(d)$ (first `300 kWh/month`) and $r_2(d)$ (above `300 kWh/month`), splitting a day proportionally if the `300 kWh` threshold is crossed mid-day:

| Effective Date | Lifeline (`≤ 30 kWh`, `--lifeline`) | First 300 kWh | Above 300 kWh | Standard Service Fee |
|---|---:|---:|---:|---:|
| **1 Oct 2024** *(Jan–May 2)* [6] | GHS `0.676495` | GHS `1.532683` | GHS `2.025190` | GHS `10.730886` |
| **3 May 2025** [7, 10] | GHS `0.776274` | GHS `1.758743` | GHS `2.323892` | GHS `10.730886` |
| **1 Jul 2025** [8] | GHS `0.795308` | GHS `1.801867` | GHS `2.380873` | GHS `10.730886` |
| **1 Oct 2025** [9] | GHS `0.804389` | GHS `1.822442` | GHS `2.408059` | GHS `10.730886` |

Each monthly component is rounded once to two decimal places (`ROUND_HALF_UP`):

$$C^{\text{energy}}_{h,m} = \text{round}_2\!\left(\sum_{d \in m} \left[E^{(1)}_{h,d}\,r_1(d) + E^{(2)}_{h,d}\,r_2(d)\right]\right)$$

$$C^{\text{bill}}_{h,m} = C^{\text{energy}}_{h,m} + \underbrace{\text{round}_2(0.03\,C^{\text{energy}}_{h,m})}_{\text{Public Lighting (3\%)}} + \underbrace{\text{round}_2(0.02\,C^{\text{energy}}_{h,m})}_{\text{Electrification (2\%)}} + \underbrace{\text{round}_2(10.730886)}_{\text{Service Fee}}$$

#### Separating Usage Changes from Tariff Hikes
Each month's actual electricity usage is also priced at constant January (`1 Oct 2024`) rates to get $C^{\text{jan}}_{h,m}$. The difference $\Delta^{\text{rate}}_{h,m} = C^{\text{bill}}_{h,m} - C^{\text{jan}}_{h,m}$ splits any month-to-month bill change into two clean parts:

$$C^{\text{bill}}_{h,m} - C^{\text{bill}}_{h,m-1} = \underbrace{\left(C^{\text{jan}}_{h,m} - C^{\text{jan}}_{h,m-1}\right)}_{\text{Change in Usage (at Jan Rates)}} + \underbrace{\left(\Delta^{\text{rate}}_{h,m} - \Delta^{\text{rate}}_{h,m-1}\right)}_{\text{Change from PURC Rate Hikes}}$$

#### Appliance Cost Allocation & High-Usage Day Screen
- **Appliance cost allocation:** Each appliance gets its share of the monthly energy charge based on its share of whole-home kWh: $C_{h,a,m} = C^{\text{energy}}_{h,m} \times (E_{h,a,m} / E_{h,m})$. Unmonitored load keeps its own share; levies and fixed fees stay at the household level.
- **Unusual-day review (Tukey fence):** Out of `1,095` household-days (`3 × 365`), `41` outage days are set aside. Within each `(home, season, day_type)` group (`Dry`: Jan–Apr; `Rainy`: Jun–Aug; `Transition`: May, Sep–Dec), any day above $Q_3 + 1.5(Q_3 - Q_1)$ is flagged for review.

### 3.4 Dashboards & Verification Checks
- **Power BI Report (`home_energy_profiler.Report`):** 6 pages (`Overview`, `Equipment`, `Diagnostics`, drillthrough `Appliance detail`, `Reading details` tooltip, `Metric guide`), Harbour theme ([themes/Harbour.json](../themes/Harbour.json)), 12 Deneb Vega v5 visuals, synced slicers, and Reset bookmarks.
- **Live Web Dashboard ([dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/)):** Single-file HTML dashboard embedding pre-aggregated JSON so recruiters can open and filter all 5 views in any browser without installing Power BI.
- **Automated Checks:**
  1. `python -m unittest discover -s tests -v` — 8 unit tests covering watt-minute totals, tiered blocks, levies, and `--faults` isolation.
  2. `python verify_data.py` — Checks all `105,120` meter rows, `700,800` appliance rows, cumulative registers, outages, and `36` monthly bills.
  3. `sensor_simulator.py --interval 60` + `Stage3/verify_intervals.py` — Compares 60-minute runs (`26,280` meter / `175,200` appliance groups) against the 15-minute run.
  4. `Stage3/stage3.sql` + `Stage3/crosscheck.py` — Compares MySQL query outputs (A–H) directly against Python results.
  5. Power BI TMDL validation (`14` tables, `76` measures, `9` relationships, `0` errors) plus automated JS and browser checks on the live HTML dashboard (`0` console errors).

---

## 4. Results & Evaluation

### 4.1 2025 Annual Summary by Household

| Home | Occupants | Appliances | Annual kWh | Daily Mean (kWh) | Share Monitored | Peak 15-Min (kW) | Load Factor | Outage Hrs | Annual Bill (GHS) | At Jan Rates (GHS) | Extra Cost from Hikes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 1.58 | 72.5% | 1.054 | 6.24% | 17.0 | 1,162.35 | 1,055.59 | +106.76 (+10.1%) |
| **GH02** | 4 | 7 | 1,349.51 | 3.70 | 83.2% | 1.844 | 8.35% | 26.4 | 2,545.43 | 2,300.56 | +244.87 (+10.6%) |
| **GH03** | 5 | 9 | 3,851.14 | 10.55 | 93.2% | 3.589 | 12.25% | 28.0 | 7,275.79 | 6,614.59 | +661.20 (+10.0%) |
| **Total** | **11** | **20** | **5,776.57** | **15.83** | **88.8%** | **3.589** | — | **71.5** | **10,983.57** | **9,970.74** | **+1,012.83 (+10.2%)** |

Unmonitored loads (`Other`) accounted for `649.05 kWh` (`11.2%` of total metered energy: `158.12`, `227.16`, and `263.78 kWh` across `GH01`–`GH03`), which is why meter totals and appliance totals must stay in separate tables.

### 4.2 Impact of 2025 PURC Tariff Increases
At constant January (`1 Oct 2024`) rates, the three homes would have paid **GHS 9,970.74** for the year. Under the actual 2025 PURC schedule (`3 May`, `1 Jul`, and `1 Oct` updates), total bills reached **GHS 10,983.57**—an extra **GHS 1,012.83 (+10.2%)** caused purely by rate increases.

![Monthly Bill vs Constant January Rates and GH03 May Bill Increase](figures/fig1_monthly_bill_vs_counterfactual.svg)
*Figure 2: (A) Combined monthly bills under 2025 PURC tariffs versus constant January rates, marking the three mid-year updates. (B) Why `GH03`'s May bill went up even though electricity use went down.*

- **Why `GH03`'s May bill rose while usage fell:** From April to May, `GH03` used **37.41 kWh less** (`432.62` → `395.21 kWh`), which would have lowered the bill by **GHS 79.55** at January rates (`GHS 775.54` → `GHS 695.99`). However, the **May 3 PURC hike** (`+14.7%`) added **GHS 94.78**, pushing the final May bill **+GHS 15.23 higher** (`GHS 790.77`).
- **May 1 vs. May 3 sensitivity check:** One PURC announcement lists `3 May` [10] while a decision appendix lists `1 May` [11]. Moving the effective date to `1 May` adds **GHS 9.01** across all three homes (`+GHS 0.86` GH01, `+GHS 1.85` GH02, `+GHS 6.30` GH03)—a `0.08%` annual difference.

### 4.3 What Happens with Hourly Instead of 15-Minute Data?
Running the exact same minute-by-minute activity at 60-minute intervals (`--interval 60`) produced **0.00 kWh** energy change and **GHS 0.00** billing change across all `36` household-months, but hid **38.2%–46.8%** of peak power demand (**Figure 3**):

| Home | 15-Min Peak (kW) | Hourly Avg Peak (kW) | Peak Understated By | Peak Timestamp (GMT) | Main Appliances Running at Peak |
|---|---:|---:|---:|---|---|
| **GH01** | 1.054 | 0.560 | **-46.8%** | `2025-05-22 06:00` | Iron `0.84 kW` (79.7%), Other `0.12 kW` (11.0%), Fan `0.07 kW` (6.6%) |
| **GH02** | 1.844 | 1.080 | **-41.4%** | `2025-07-05 07:00` | Iron `0.84 kW` (45.5%), Washer `0.60 kW` (32.5%), Kettle `0.27 kW` (14.5%) |
| **GH03** | 3.589 | 2.217 | **-38.2%** | `2025-09-04 19:00` | Water Heater `2.00 kW` (55.7%), AC `1.18 kW` (32.9%), Fridge `0.15 kW` (4.2%) |

![15-Minute vs Hourly Peak Demand and Appliances Running at Peak](figures/fig2_peak_masking_and_coincidence.svg)
*Figure 3: (A) Hourly averaging hides 38.2%–46.8% of real 15-minute peak demand. (B) The exact combination of appliances running during each home's annual peak.*

**Practical takeaway:** Sizing a home inverter, circuit breaker, or solar-battery system from hourly meter data would underestimate real peak loads by more than a third—and nearly half in smaller homes like `GH01`.

### 4.4 Time-of-Day, Weekend, Seasonal & Unusual-Day Patterns

![24-Hour Demand Profiles and Seasonal Cooling Usage](figures/fig3_diurnal_and_seasonal_profiles.svg)
*Figure 4: (A) Average 24-hour demand on weekdays (`261` days) versus weekends (`104` days). (B) Average daily energy across Dry (`120` d), Transition (`153` d), and Rainy (`92` d) periods.*

- **Evening peaks & weekend bump:** Average weekday demand peaked at **19:00 GMT** in `GH01` (`0.210 kW`) and `GH02` (`0.347 kW`), and at **21:00 GMT** in `GH03` (`0.919 kW`, continuing overnight with bedroom AC). Daily usage ran **+17.2% (`GH01`)**, **+10.0% (`GH02`)**, and **+6.4% (`GH03`)** higher on weekends due to daytime occupancy and Saturday laundry.
- **Dry vs. rainy season:** In `GH03`, average daily usage dropped **43.3%** from the Dry period (`12.82 kWh/day`, AC `8.47 kWh/day`) to the Rainy period (`7.27 kWh/day`, AC `3.02 kWh/day`). Homes without AC (`GH01`, `GH02`) changed by less than `12%` across seasons.
- **Unusual-day flags (`14` days):** After excluding `41` outage days, Tukey fencing flagged **4 days in `GH01`**, **10 in `GH02`**, and **0 in `GH03`**. On **6 May 2025** (`GH02`: `4.71 kWh` vs. `3.56 kWh` typical peer median), the iron and washing machine happened to run on the same Tuesday (`0.882 kWh` combined vs. `0.00 kWh` typical)—showing that a high-use day often comes from overlapping chores rather than a broken appliance.

### 4.5 Appliance Costs & Active Savings vs. Standby Reduction
Across all three homes, monitored energy charges (`GHS 8,966.09`, excluding unmonitored load, levies, and fixed fees) were led by **Air Conditioner (`GHS 4,023.31`, 44.9%)**, **Refrigerator (`GHS 2,019.87`, 22.5%)**, **Fan (`GHS 969.26`, 10.8%)**, and **TV (`GHS 623.28`, 7.0%)**. Modelled standby energy totalled `36.28 kWh` (`GHS 63.41`, or `0.6%` of total bills—`GHS 38.87` from TV and `GHS 24.54` from AC), while fridge compressor-idle energy (`GHS 43.94`) was tracked separately.

![Appliance Cost Breakdown and Active Savings vs Standby Comparison](figures/fig4_efficiency_vs_standby_ablation.svg)
*Figure 5: (A) Annual energy cost by appliance across all three homes. (B) Full household bill savings from a 10% cut in each home's top appliance versus removing all standby draw.*

| Home | Scenario A: 10% Active Cut | kWh Saved | Annual Bill Saved (GHS) | Scenario B: Zero Standby | kWh Saved | Annual Bill Saved (GHS) | Ratio (A ÷ B) |
|---|---|---:|---:|---|---:|---:|---:|
| **GH01** | Fan | 21.38 | **38.27** | All standby (TV) | 7.48 | 13.46 | **2.8×** |
| **GH02** | Refrigerator | 56.16 | **100.43** | All standby (TV) | 7.48 | 13.43 | **7.5×** |
| **GH03** | Air Conditioner | 226.72 | **505.69** | All standby (TV + AC) | 21.31 | 46.10 | **11.0×** |

Because `GH03` uses substantial energy in the higher `301+ kWh` PURC block (`GHS 2.03–2.41/kWh` + `5%` levies), cutting active AC use by just `10%` saves **GHS 505.69/year**—**11.0×** more than eliminating every watt of modelled standby (`GHS 46.10/year`).

### 4.6 Early Prototype vs. Final Build

| Area | Early Prototype | Final System |
|---|---|---|
| **Scale** | 7 days · 1 home · 6 appliances (`4,032` rows) | 365 days (2025) · 3 homes · 20 channels (`805,920` rows) |
| **Metering** | Appliance sensors only | Separate whole-home meter + appliance sensors |
| **Energy Math** | Floating-point `(watts / 1000) * 0.25` | Whole integer watt-minutes (`60,000 W·min = 1 kWh`) |
| **Tariffs** | Flat `GHS 1.80/kWh`, no levies or fees | 2025 PURC blocks (`300 kWh`), 3 hikes, 5% levies, GHS 10.73 fee |
| **Fault Data** | Random `4,200–7,500 W` spikes inflated bill by **29.3%** | Clean `100.0%` default run; optional `--faults` test flag |
| **Standby Labels** | Blanket `0 < W ≤ 15 W` rule | Explicit TV & AC standby; fridge compressor-idle separate |
| **Power BI Model** | Single flat view, Auto Date/Time ON | 14-table Star Schema, `9` rels, `76` DAX measures, Auto Date/Time OFF |
| **Verification** | Manual spot checks | `8/8` unit tests, `0` balance errors / `105,120` intervals, SQL/Python/BI/HTML match |

### 4.7 Summary of Verification Checks
All checks passed on run `59addeae19a44a550310` (reproducible locally via the commands in [README.md](../README.md)):
- **Unit Tests (`tests/test_simulator.py`):** `8 / 8` passed (watt-minute balance, tiered billing, levies, fault handling).
- **Snapshot Check (`verify_data.py`):** All `105,120` meter rows and `700,800` appliance rows passed with `0` duplicate timestamps and `0` negative energy registers.
- **MySQL Checks (`analysis.sql` & `Stage3/crosscheck.py`):** `0` energy-balance discrepancies across `105,120` intervals; SQL queries A–H matched Python outputs across all summary tables.
- **Power BI & Live Web Checks:** TMDL semantic model validated (`14` tables, `76` measures, `9` relationships, `0` errors); live browser QA of [dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/) matched Power BI totals (`GHS 10,983.57`, `5,776.57 kWh`, `GHS 63.41`, `+GHS 1,012.83`) with `0` console errors.

---

## 5. Discussion & Limitations

### 5.1 Simulated Data Scope
Because both whole-home meter totals and appliance rows come from the same minute-level generator, zero mismatches prove **internal arithmetic accuracy**, not agreement with real ECG customer meters. Appliance wattage, schedules, and cooling rates are transparent scenario inputs rather than measured national averages.

### 5.2 Electrical Engineering Simplifications
- **Real Power Only:** The model tracks active power (W) and energy (kWh), without reactive power (var), apparent power (VA), or power factor variations on motor loads (AC, fridge, fan).
- **No Millisecond Transients:** 15-minute averaging captures sustained peak loads for tariff and thermal/inverter sizing, but smooths out split-second motor startup surges needed for instantaneous breaker trip curves.
- **Synthetic Weather Patterns:** Monthly cooling probabilities follow published Tema seasonal patterns rather than actual 2025 daily weather records.

### 5.3 Tariff & Billing Edge Cases
- **Calendar Billing vs. Prepaid Top-Ups:** Prepaid customers in Ghana often buy electricity credit irregularly across months, which can shift when block thresholds reset compared with calendar-month consumption billing.
- **Lifeline Eligibility:** Standard residential rates are used by default; `--lifeline` models the `≤ 30 kWh/month` lifeline tier (`GHS 0.6765–0.8044/kWh` + `GHS 2.13` fee), without utility arrears or debt deductions.
- **Allocated Cost vs. True Savings:** Splitting monthly energy charges proportionally by kWh shows where spend went, but true savings must recalculate the full stepped bill (Section 4.5) because cut kWh in `GH03` come off the more expensive `301+ kWh` tier.

### 5.4 Practical Trade-Offs & Fixes During Build

| Area | Challenge / Edge Case | How It Was Handled |
|---|---|---|
| **MySQL 5.7 Grouping** | Early weekday/weekend SQL query returned extra groups on MySQL 5.7 | Replaced with explicit `CASE WHEN DAYOFWEEK(...)` grouping in `Stage3/stage3.sql` |
| **Schema Safety** | Running setup on an older database risked overwriting legacy tables | Added a pre-check that aborts safely if an older single-home table exists |
| **Partial Loads** | A failed mid-import run could leave views pointing to incomplete rows | Wrapped verification and run activation inside a single transaction with rollback |
| **DAX Blank Comparison** | `BLANK() = 0` in DAX created phantom `Sensor Error` rows on unfiltered cross-joins | Guarded status/log badge measures with `[Reading Count] > 0` and `NOT ISBLANK(...)` |
| **Offline Portability** | Hardcoded local file paths break CSV refresh after cloning the repo | Parameterized `SnapshotFolder`, `DataSourceMode`, `MySqlServer`, and `MySqlDatabase` |
| **Browser Performance** | Embedding `700,800` raw rows in HTML would be too heavy for mobile browsers | Pre-aggregated exact summary slices + sampled logs into a single lightweight HTML file |

---

## 6. Conclusion & Future Work

### 6.1 Key Takeaways
1. **Separating rates from usage explains confusing bills:** Comparing against January rates immediately explains why `GH03`'s May bill rose `+GHS 15.23` even though consumption fell `37.41 kWh`.
2. **Sub-hourly data matters for peak sizing:** Hourly meter averages hide `38%–47%` of true 15-minute peak loads, which directly affects inverter, breaker, and solar-battery planning.
3. **Focus on heavy active loads first:** A `10%` cut in `GH03`'s active Air Conditioner use saves `GHS 505.69/year`—11× more than eliminating every watt of modelled standby (`GHS 46.10/year`).
4. **Clean data modelling prevents silent errors:** Separating meter, appliance, and monthly bill tables—and verifying every layer from Python to Power BI to the live web dashboard—kept all totals consistent.

### 6.2 Next Steps (Phase 2)
1. **Real Smart-Meter Feeds:** Connect live smart plugs or CT-clamp monitors (e.g., Shelly, Tuya, or ESP32 over MQTT) into the existing MySQL schema, using the `--faults` validation layer for real dropouts.
2. **Prepaid Credit Forecasting:** Predict days of credit remaining under prepaid top-up patterns and alert households before they cross the `300 kWh` PURC block.
3. **Appliance Health Alerts:** Track normal duty cycles (e.g., flagging a refrigerator whose compressor duty climbs from `43%` to `75%` due to a worn door seal or low refrigerant).
4. **Solar PV & Battery Sizing:** Pair the 15-minute load profiles with Tema solar irradiance data to estimate inverter kW, battery size, and payback under PURC tariffs.
5. **Interactive What-If Web App:** Expand the live dashboard with sliders so users can test custom tariff rates, appliance swaps, or daily usage reductions in real time.

---

## References

1. Sakah, M., de la Rue du Can, S., Diawuo, F. A., Sedzro, M. D., & Kuhn, C. (2019). *A study of appliance ownership and electricity consumption determinants in urban Ghanaian households.* Lawrence Berkeley National Laboratory (LBNL). [PDF](https://eta-publications.lbl.gov/sites/default/files/a_study_of_appliance_ownership_and_electricity_consumption_determinants_in_urban_ghanaian_households_jan_2019.pdf)
2. Mertens, M. (2021). *Residential cooling demand in Tema, Ghana* (Section 5.1.3). TU Darmstadt Dissertation. [PDF](https://tuprints.ulb.tu-darmstadt.de/17643/1/2_Dissertation_Marriette_Mertens.pdf)
3. Ghana Statistical Service (2021). *Ghana 2021 Population and Housing Census — General Report Volume 3 Highlights.* [PDF](https://census2021.statsghana.gov.gh/gssmain/fileUpload/reportthemelist/Volume%203%20Highlights.pdf)
4. Energy Commission of Ghana (2021). *Key Energy Statistics — Domestic Appliance Rating Examples.* [Link](https://energycom.gov.gh/index.php/planning/energy-statistics?download=98%3A2021-key-energy-statistics)
5. Energy Commission of Ghana (2026). *2026 Key Energy Statistics (Table 3.16: 2025 ECG Metro Reliability).* [Link](https://energycom.gov.gh/index.php/planning/energy-statistics?download=855%3A2026-energy-statistics)
6. PURC (2024). *Electricity Tariff Reckoner — Effective 1 October 2024.* [PDF](https://www.purc.com.gh/attachment/994532-20241029051019.pdf)
7. PURC (2025). *Electricity Tariff Reckoner — Effective 3 May 2025.* [PDF](https://www.purc.com.gh/attachment/144716-20250602070612.pdf)
8. PURC (2025). *Electricity Tariff Reckoner — Effective 1 July 2025.* [PDF](https://purc.com.gh/attachment/415112-20250721040755.pdf)
9. PURC (2025). *Electricity Tariff Reckoner — Effective 1 October 2025.* [PDF](https://www.purc.com.gh/attachment/151888-20251003101018.pdf)
10. PURC (2025). *Quarterly Tariff Review Announcement (Table 2, Effective 3 May 2025).* [PDF](https://webmail.purc.com.gh/attachment/720141-20250411070456.pdf)
11. PURC (2025). *Tariff Decision Appendix (1 May 2025 Reference).* [PDF](https://purc.com.gh/attachment/193147-20250508090515.pdf)
12. PURC / ECG (2025). *ECG Residential Electricity Bill Computation Guidance (p. 49).* [PDF](https://www.purc.com.gh/attachment/262316-20250114090112.pdf)
13. Parliament of Ghana (2025). *Energy Sector Levies Act 2025 — Schedule.* [PDF](https://repository.parliament.gh/server/api/core/bitstreams/1b45cd1c-bbab-46aa-bd0b-3d2493f85bb7/content)
