# Home Energy Profiler: Multi-Grain Residential Electricity Analytics, PURC Tariff Decomposition, and Dual-Surface BI Architecture

**Technical Documentation & Engineering Evaluation Report**  
**Dataset Run:** `59addeae19a44a550310` (`seed = 42`, Jan–Dec 2025, Tema, Ghana, GMT)  
**Stack:** Python 3.10+ · MySQL (`home_energy`) · Power BI (`PBIP` / `TMDL` / `PBIR` / 12 Deneb Vega v5 visuals) · Standalone HTML5  
**Repository:** [github.com/Dzinpa1/Home-Energy-Profiler](https://github.com/Dzinpa1/Home-Energy-Profiler)

---

## Abstract

Residential electricity consumers under stepped, periodically revised tariff schedules often struggle to determine whether a higher monthly bill reflects increased usage, a regulatory rate hike, or coincident peak loads. This report documents the design, mathematical formulation, implementation, and verification of **Home Energy Profiler** — an end-to-end residential energy analytics system modelling **3 synthetic households (`GH01`, `GH02`, `GH03`)** and **20 monitored appliance channels** across **365 days of 2025** at 15-minute resolution (`105,120` whole-home meter intervals and `700,800` appliance intervals; `805,920` records total). Built upon exact integer watt-minute accounting (`60,000 W·min = 1 kWh`), dual-grain metering (whole-home meter + appliance sub-meters), and official **2025 Ghana Public Utilities Regulatory Commission (PURC)** residential tariff orders, the system reconciles identically across Python, MySQL, a 14-table multi-grain Power BI Star Schema (`76` DAX measures), and a self-contained interactive HTML mirror. Across the default 2025 run (`5,776.57 kWh`; `GHS 10,983.57`), three quantitative ablations demonstrate that: (1) mid-year PURC rate revisions added **GHS 1,012.83 (+10.2%)** above constant January rates — causing `GH03`'s May bill to rise **+GHS 15.23** even as usage fell **37.41 kWh**; (2) hourly averaging understates 15-minute maximum demand by **38.2%–46.8%** without altering energy or bills; and (3) a **10% active-energy reduction** on each home's leading appliance saves **2.8× to 11.0×** more than eliminating all modelled standby consumption.

---

## 1. Introduction

### 1.1 Problem Statement
In Ghana's residential electricity market, households face two distinct analytical blind spots:
1. **Tariff vs. Consumption Attribution:** Residential electricity is billed under a stepped block tariff (`0–300 kWh` vs. `301+ kWh`), statutory percentage levies, and a fixed monthly service charge, with quarterly or mid-year adjustments issued by the Public Utilities Regulatory Commission (PURC). When a monthly bill or prepaid spend increases, a single utility register cannot separate **behavioural usage changes** from **regulatory price changes**.
2. **Load Composition & Peak Visibility:** Standard utility meters record aggregate household energy but cannot identify which individual appliances drive total expenditure, which loads coincide during maximum demand intervals, how much consumption occurs in standby versus active operation, or how much energy resides in unmonitored circuits.

### 1.2 Motivation & Project Evolution
Home Energy Profiler began as a 7-day (`4,032`-reading) prototype backed by a flat MySQL view (`vw_clean_energy_costs`) and a flat rate of `GHS 1.80/kWh`. A formal **electrical engineering and data-modelling audit** of that early prototype uncovered five structural flaws that motivated a ground-up redesign:
- **Appliance-agnostic synthetic spikes:** Injecting arbitrary `4,200–7,500 W` glitches into all appliances (including a `7.49 kW` TV reading) inflated total simulated bills by **29.3%** while marking implausible loads as "valid."
- **Misclassified operating states:** Applying a global `0 < watts ≤ 15 W` threshold wrongly classified operational LED lighting and refrigerator compressor-off intervals as "phantom standby."
- **Mixed active-power averages:** Computing mean power over `watts > 0` combined standby draw and injected faults, inflating normal operating means (e.g., reporting `2,421.56 W` for an iron modelled at `1,000–1,600 W`).
- **Missing system-level demand metrics:** Single-appliance peaks were tracked without computing simultaneous household **maximum demand (kW)** or **load factor (%)**, and a 7-day window could not capture seasonal cooling or multi-month tariff blocks.
- **Flat semantic model:** Storing all facts in a single denormalised table prevented clean multi-grain separation between whole-home utility meters, sub-metered appliances, and calendar-month bills.

### 1.3 Scope
This Phase 1 analytical system focuses on **descriptive, diagnostic, and counterfactual tariff analytics**:
- **Geographic & Regulatory Context:** Tema, Ghana (`Africa/Accra`, GMT, no DST), priced against official 2025 PURC residential tariff schedules (`1 Oct 2024`, `3 May 2025`, `1 Jul 2025`, `1 Oct 2025`).
- **Synthetic Fleet:** Three illustrative household profiles (`GH01` with 2 occupants / 4 channels; `GH02` with 4 occupants / 7 channels; `GH03` with 5 occupants / 9 channels) spanning 9 appliance types over all 365 days of 2025 (`1 Jan 2025 00:00` – `31 Dec 2025 23:45 GMT`).
- **Scope Boundary:** All telemetry is **synthetic** (`seed = 42`), transparently parameterized from published Ghanaian literature and national utility statistics. It is engineered to demonstrate analytical architecture, tariff math, and multi-grain data integrity — **not** to represent measured customer records or national population averages. Machine learning forecasting and live IoT hardware ingestion are scoped for Phase 2.

### 1.4 Key Contributions
1. **Exact Watt-Minute Dual-Grain Simulator (`sensor_simulator.py`):** Models minute-level appliance duty cycles, unmonitored household base load, and 41 simulated ECG supply interruptions, aggregating into exact integer watt-minutes across both whole-home meters and appliance sub-meters with zero floating-point drift.
2. **Verified 2025 PURC Billing & Counterfactual Engine:** Implements daily stepped-block pricing across mid-month tariff revisions, statutory levies (`3%` public lighting + `2%` national electrification), monthly service fees (`GHS 10.73`), and exact January-rate counterfactual decomposition.
3. **Multi-Grain Power BI Star Schema (`home_energy_profiler.pbip`):** Rebuilt in Git-native TMDL/PBIR (`compatibilityLevel 1606`) with `14` tables, `9` single-direction `1:*` relationships, `76` DAX measures in 5 display folders, dual `CSV`/`MySQL` Power Query parameters, and `12` custom Vega v5 Deneb visuals using the Harbour design system.
4. **End-to-End Parity & Dual Delivery:** Verified byte-for-byte across Python unit tests (`8/8`), snapshot validation (`105,120` meter / `700,800` channel rows), MySQL SQL↔Python crosschecks (`0` discrepancies), Power BI Desktop, and a zero-dependency interactive HTML mirror ([home-energy-profiler.html](../home-energy-profiler.html)) suitable for GitHub Pages.

---

## 2. Background & Related Work

### 2.1 Prior Art & Empirical Anchors
Publicly downloadable, multi-month, 15-minute appliance-level electricity datasets for West African households remain scarce. During project scoping, the German Open Power System Data (`DE05`, 2016) dataset was evaluated as an off-the-shelf alternative because it offers a full year of 15-minute sub-metered readings. It was **deliberately rejected** for this project because European climate regimes, space heating loads, tariff structures, grid reliability, and occupancy patterns do not transfer to coastal Ghanaian households.

Instead, the simulator's appliance inventories, timing profiles, power ratings, outage frequency, and tariffs were anchored in six published Ghanaian and empirical references:
- **Sakah et al. (2019), LBNL [1]:** Monitored appliance ownership and electricity usage across 60 urban households in Tema, Ghana at 30-minute appliance and hourly household resolution; informs appliance mix and evening-peaking behaviour.
- **Mertens (2021), TU Darmstadt [2]:** Tema residential cooling study (Section 5.1.3); informs monthly air-conditioning propensity across Ghana's dry, rainy, and transition periods.
- **Ghana Statistical Service (2021) [3]:** Population and Housing Census Volume 3 Highlights; provides household occupancy context (`2`, `4`, and `5` occupants).
- **Energy Commission of Ghana (2021, 2026) [4, 5]:** Domestic appliance rating examples establish plausible power scale; 2026 Key Energy Statistics (Table 3.16) reports **12.2 annual interruptions** and **21.5 outage hours** for the 2025 ECG Metro category, parameterizing daily outage probability (`12.2 / 365`) and outage durations (`25–186 min`).
- **PURC Tariff Gazettes (2024–2025) & Energy Sector Levies Act (2025) [6–11]:** Provide exact unit prices, block thresholds (`300 kWh`), service fees (`GHS 10.730886` standard / `GHS 2.13` lifeline), and statutory levies (`3%` + `2%`).

### 2.2 Constraints & Design Principles
1. **No Double-Counting:** Whole-home meter readings already equal the sum of monitored appliance sub-meters plus unmonitored household loads. Appliance rows must never be added to meter rows, nor may cumulative meter registers be summed across intervals.
2. **Clean Telemetry vs. Fault Injection:** Real automated smart meters produce structurally clean telemetry; artificial negative-watt noise was removed from the default run (`100.0%` valid readings) and isolated behind an optional `--faults` QA flag (`0.2%` missing, `0.1%` negative) that nulls validated outputs without corrupting physical energy truth.
3. **Portfolio Portability:** Reviewers rarely have a local MySQL instance running. The semantic model must refresh identically from bundled offline CSV snapshots (`DataSourceMode = "CSV"`) or a live MySQL instance (`DataSourceMode = "MySQL"`).

### 2.3 Key Electrical Engineering & Analytical Definitions

| Term | Operational Definition in System | Engineering Note |
|---|---|---|
| **Exact Watt-Minute (`W·min`)** | Integer product of real power (W) and duration (min) summed per interval | `60,000 W·min = 1.000000 kWh`; eliminates floating-point accumulation drift |
| **Interval Energy (`kWh`)** | $E_t = \text{watt\_minutes}_t / 60{,}000$ | Additive across time, devices (within sub-meters), and homes |
| **Mean Interval Demand (`kW`)** | $P_t = \text{watt\_minutes}_t / (\Delta t \times 1{,}000)$, with $\Delta t = 15\text{ min}$ | 15-min average real power; not instantaneous motor inrush |
| **Maximum Demand (`kW`)** | $P_{\max} = \max_t P_{t,\text{meter}}$ over all whole-home intervals | Captures coincident multi-appliance load |
| **Load Factor (`%`)** | $\text{LF} = \frac{E_{\text{annual}} / 8{,}760}{P_{\max}} \times 100$ | Measures utilization smoothness vs. peak capacity |
| **Active Duty Share (`%`)** | $\text{Active minutes} / \text{Supplied minutes} \times 100$ | Excludes outage minutes from denominator |
| **Operating States (5)** | `Operating`, `Standby`, `Compressor idle`, `Off`, `Supply interrupted` | Standby explicitly modelled for TV & AC; fridge compressor-idle tracked separately |
| **Monitored Coverage (`%`)** | $\sum E_{\text{monitored}} / \sum E_{\text{meter}} \times 100$ | Residual is modelled unmonitored load, not loss or theft |

---

## 3. Methodology & System Design

### 3.1 End-to-End Architecture
The system is organized into four decoupled layers — **Generation**, **Storage & SQL**, **Multi-Grain Semantic Model**, and **Dual Delivery & Verification** — illustrated in **Figure 1**.

![End-to-End Architecture and Multi-Grain Star Schema](figures/fig5_system_architecture.svg)
*Figure 1: Four-layer system architecture from minute-level simulation to Power BI Star Schema, standalone HTML mirror, and automated verification.*

#### Multi-Grain Star Schema (`home_energy_profiler.SemanticModel`)
To eliminate meter/appliance double-counting and enforce unambiguous filter propagation, the semantic model implements a strict **multi-grain Star Schema** (`compatibilityLevel 1606`, Auto Date/Time disabled, `discourageImplicitMeasures = true`):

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

- **Conformed Dimensions (5):** `DimDate` (marked `dataCategory: Time`, `isKey` on `Date`, with `Season` and `DayType`), `Hour` (`0–23` clock hour), `DimHousehold` (`GH01`–`GH03`), `DimAppliance` (9 types), and `DimTariff` (4 PURC schedule tiers).
- **Multi-Grain Facts (3):**
  - `FactMeterReadings` (`105,120` rows; grain: `home_id × 15-min interval`) — powers whole-home kWh, peak demand (kW), load factor, unmonitored kWh, and outage hours.
  - `FactSensorReadings` (`700,800` rows; grain: `home_id × appliance × 15-min interval`) — powers appliance cost allocation, hourly peak/mean watts, operating states, standby energy, and high-load intervals (`≥ 1,000 W`).
  - `FactMonthlyBills` (`36` rows; grain: `home_id × calendar month`) — powers stepped PURC bills, levies, service fees, January counterfactuals, and tariff hike impact.
- **Measure & Parameter Layer (6):** Dedicated `_Measures` table (`76` active measures organized in 5 display folders: `01 Billing & Tariffs`, `02 Energy & Demand`, `03 Appliances & States`, `04 Diagnostics & Quality`, `05 Dynamic Text & UI`, with `0` orphaned measures) plus 5 disconnected UI/metadata tables (`Daily view`, `Detail period`, `Inspection hour`, `Log view`, `Refresh log`).
- **Dual-Source Power Query Parameters (`expressions.tmdl`):** `DataSourceMode = "CSV"` (default, reading `SnapshotFolder`) or `"MySQL"` (connecting to `MySqlServer` / `MySqlDatabase`), enabling zero-setup offline refresh alongside live database connectivity.

### 3.2 Synthetic Fleet & Behavioural Model (`sensor_simulator.py`)
Each household is simulated at **1-minute granularity** (`525,600` minutes/year, deterministic `seed = 42`) and rolled up cleanly to 15-minute intervals:

| Home | Occupants | Monitored Channels | Appliance Inventory | Unmonitored Base |
|---|---:|---:|---|---|
| **GH01** | 2 | 4 | TV, Fan, LED Lighting (4 lamps), Iron | `8 + 2×2 = 12 W` + short `12–60 W` bursts |
| **GH02** | 4 | 7 | GH01 (6 lamps) + Refrigerator, Electric Kettle, Washing Machine | `8 + 2×4 = 16 W` + short `12–60 W` bursts |
| **GH03** | 5 | 9 | GH02 (8 lamps) + Air Conditioner, Water Heater | `8 + 2×5 = 18 W` + short `12–60 W` bursts |

**Key physical realism mechanisms:**
- **Fractional-Interval Duty Averaging:** Short high-power events are integrated accurately over 15 minutes (e.g., a `2,000 W` kettle running for `3` minutes consumes `6,000 W·min = 0.100 kWh`, appearing as `400 W` averaged over the 15-minute interval).
- **Cycling & Multi-Stage Loads:** The refrigerator runs hourly compressor cycles (separating `Compressor idle` from standby); the washing machine executes staged heat/wash/rinse/spin cycles (peaking Saturdays); iron and water heater cycle thermostatically during sessions.
- **Standby Capture:** TV and Air Conditioner standby energy explicitly captures idle minutes even inside mixed active intervals.
- **Simulated Outages:** Independent daily outage draws (`p = 12.2 / 365`, durations `25–186 min`, bounded within calendar days) force all supplied loads to `0 W` (`Supply interrupted`) without imputing missing energy or shifting interrupted sessions.

### 3.3 Mathematical Formulation & Billing Rules

#### Energy Conservation & Interval Power
For household $h$ in interval $t$ of duration $\Delta t = 15\text{ min}$, total meter watt-minutes satisfy exact additive conservation:

$$W^{\text{meter}}_{h,t} = \sum_{a \in \mathcal{A}_h} W_{h,a,t} + W^{\text{other}}_{h,t}$$

$$E_{h,t} = \frac{W^{\text{meter}}_{h,t}}{60{,}000}\text{ (kWh)}, \qquad P_{h,t} = \frac{W^{\text{meter}}_{h,t}}{15 \times 1{,}000}\text{ (kW)}$$

#### 2025 PURC Stepped Residential Tariff Model
Daily household energy $E_{h,d}$ accumulates across each calendar month $m$. For every consumption day $d \in m$, the effective PURC rate table $r_1(d)$ (first `300 kWh/month`) and $r_2(d)$ (above `300 kWh/month`) is applied — splitting an intra-day block crossing proportionally when cumulative monthly energy crosses `300 kWh`:

| Effective Date | Lifeline (`≤ 30 kWh`, `--lifeline`) | Block 1 (`0–300 kWh`) | Block 2 (`301+ kWh`) | Standard Service Fee |
|---|---:|---:|---:|---:|
| **1 Oct 2024** *(Jan–May 2)* [6] | GHS `0.676495` | GHS `1.532683` | GHS `2.025190` | GHS `10.730886` |
| **3 May 2025** [7, 10] | GHS `0.776274` | GHS `1.758743` | GHS `2.323892` | GHS `10.730886` |
| **1 Jul 2025** [8] | GHS `0.795308` | GHS `1.801867` | GHS `2.380873` | GHS `10.730886` |
| **1 Oct 2025** [9] | GHS `0.804389` | GHS `1.822442` | GHS `2.408059` | GHS `10.730886` |

Each monthly bill component is rounded once to pesewas (`ROUND_HALF_UP`):

$$C^{\text{energy}}_{h,m} = \text{round}_2\!\left(\sum_{d \in m} \left[E^{(1)}_{h,d}\,r_1(d) + E^{(2)}_{h,d}\,r_2(d)\right]\right)$$

$$C^{\text{bill}}_{h,m} = C^{\text{energy}}_{h,m} + \underbrace{\text{round}_2(0.03\,C^{\text{energy}}_{h,m})}_{\text{Public Lighting (3\%)}} + \underbrace{\text{round}_2(0.02\,C^{\text{energy}}_{h,m})}_{\text{Electrification (2\%)}} + \underbrace{\text{round}_2(10.730886)}_{\text{Service Fee}}$$

#### Counterfactual Tariff Decomposition
Holding simulated daily energy fixed, each month is repriced under constant January (`1 Oct 2024`) rates to obtain $C^{\text{jan}}_{h,m}$. The monthly **tariff gap** $\Delta^{\text{rate}}_{h,m} = C^{\text{bill}}_{h,m} - C^{\text{jan}}_{h,m}$ yields an exact month-over-month additive decomposition:

$$C^{\text{bill}}_{h,m} - C^{\text{bill}}_{h,m-1} = \underbrace{\left(C^{\text{jan}}_{h,m} - C^{\text{jan}}_{h,m-1}\right)}_{\text{Usage Change at Jan Rates}} + \underbrace{\left(\Delta^{\text{rate}}_{h,m} - \Delta^{\text{rate}}_{h,m-1}\right)}_{\text{Tariff Schedule Impact}}$$

#### Appliance Cost Allocation & Unusual-Day Screening
- **Pro-rata Energy Allocation:** Each appliance $a$ is allocated its monthly share of whole-home energy charges: $C_{h,a,m} = C^{\text{energy}}_{h,m} \times (E_{h,a,m} / E_{h,m})$. Unmonitored load retains its own share; levies and fixed service fees remain at household level.
- **Unusual-Day Screen (Tukey Fence):** Of `1,095` household-days (`3 × 365`), `41` outage-affected days are excluded from both screening and reference quartiles. Within each `(home, season, day_type)` stratum (`Dry`: Jan–Apr; `Rainy`: Jun–Aug; `Transition`: May, Sep–Dec), a day is flagged for review if $E_{h,d} > Q_3 + 1.5(Q_3 - Q_1)$.

### 3.4 Presentation & Verification Setup
- **Power BI Report (`home_energy_profiler.Report`):** 6 pages (`Overview`, `Equipment`, `Diagnostics`, drillthrough `Appliance detail`, custom tooltip `Reading details`, `Metric guide`), Harbour theme ([themes/Harbour.json](../themes/Harbour.json)), 12 Vega v5 Deneb specs, synced Household & Date range slicers, and 3 page-specific Reset bookmarks.
- **Standalone HTML Mirror ([home-energy-profiler.html](../home-energy-profiler.html)):** Single-file `671.6 KB` web app embedding pre-aggregated exact JSON with zero external dependencies, matching Power BI KPIs and Harbour visuals pixel-for-pixel across `1280×720` and `1440×900` viewports.
- **Experimental & Verification Suite:**
  1. `python -m unittest discover -s tests -v` — 8 unit tests covering watt-minute math, block transitions, levies, and fault isolation.
  2. `python verify_data.py` — Independent snapshot audit of `105,120` meter rows, `700,800` sensor rows, registers, outages, and `36` monthly bills.
  3. `sensor_simulator.py --interval 60` + `Stage3/verify_intervals.py` — Interval-resolution ablation verifying `26,280` hourly meter groups and `175,200` appliance groups against 15-minute runs.
  4. `Stage3/stage3.sql` + `Stage3/crosscheck.py` — Full MySQL vs. Python parity verification across queries A–H.
  5. TMDL/PBIP validation via Power BI Modeling MCP (`14` tables, `76` measures, `9` relationships, `0` errors) + headless JS & live Chrome visual QA of the HTML mirror (`0` console errors, `0` a11y warnings).

---

## 4. Results & Evaluation

### 4.1 Annual Household Summary (2025 Default Run)

| Home | Occupants | Channels | Annual kWh | Daily Mean (kWh) | Monitored Share | Peak 15-Min (kW) | Load Factor | Outage Hrs | Annual Bill (GHS) | At Jan Rates (GHS) | PURC Rate Impact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 1.58 | 72.5% | 1.054 | 6.24% | 17.0 | 1,162.35 | 1,055.59 | +106.76 (+10.1%) |
| **GH02** | 4 | 7 | 1,349.51 | 3.70 | 83.2% | 1.844 | 8.35% | 26.4 | 2,545.43 | 2,300.56 | +244.87 (+10.6%) |
| **GH03** | 5 | 9 | 3,851.14 | 10.55 | 93.2% | 3.589 | 12.25% | 28.0 | 7,275.79 | 6,614.59 | +661.20 (+10.0%) |
| **Total** | **11** | **20** | **5,776.57** | **15.83** | **88.8%** | **3.589** | — | **71.5** | **10,983.57** | **9,970.74** | **+1,012.83 (+10.2%)** |

Unmonitored household loads (`Other`) accounted for `649.05 kWh` (`11.2%` of total metered energy; `158.12`, `227.16`, and `263.78 kWh` across `GH01`–`GH03`), demonstrating why meter-level and appliance-level grains must remain separated.

### 4.2 Baseline Evaluation 1: 2025 PURC Schedule vs. Constant January Rates
Holding consumption constant at January (`1 Oct 2024`) rates yields a combined baseline bill of **GHS 9,970.74**. Under the actual 2025 PURC schedule (`3 May`, `1 Jul`, and `1 Oct` adjustments), total expenditure rose to **GHS 10,983.57** — a pure regulatory price effect of **+GHS 1,012.83 (+10.2%)**.

![Monthly Bill vs Constant January Counterfactual and GH03 May Paradox](figures/fig1_monthly_bill_vs_counterfactual.svg)
*Figure 2: (A) Combined 3-home monthly electricity bill under 2025 PURC rates versus constant January rates, highlighting the three mid-year tariff revisions. (B) Decomposition of `GH03`'s April→May bill paradox.*

- **The `GH03` May Bill Paradox:** Between April and May, `GH03` reduced consumption by **37.41 kWh** (`432.62` → `395.21 kWh`). At constant January rates, that reduction would have lowered the bill by **GHS 79.55** (`GHS 775.54` → `GHS 695.99`). However, the **May 3 PURC increase** (`+14.7%` across both tariff blocks) added **GHS 94.78** to May's charge, producing a **net +GHS 15.23 bill increase** (`GHS 790.77`) despite lower electricity use.
- **Effective-Date Sensitivity Ablation (`May 1` vs. `May 3`):** Two official PURC documents list `3 May` (Table 2 announcement [10]) versus `1 May` (decision appendix [11]). Repricing the May hike from `1 May` instead of `3 May` adds **+GHS 9.01** across the three homes (`+GHS 0.86` GH01, `+GHS 1.85` GH02, `+GHS 6.30` GH03) — a `0.08%` annual sensitivity bound.

### 4.3 Baseline Evaluation 2: 15-Minute vs. Hourly Resolution Ablation
Running the simulator at `--interval 60` on identical minute-level loads verified **0.00 kWh** energy drift and **GHS 0.00** billing drift across all `36` household-months, while exposing severe **peak demand masking** (**Figure 3**):

| Home | 15-Min Peak (kW) | Hourly Avg Peak (kW) | Peak Masking | Peak Timestamp (GMT) | Dominant Coincident Loads at Peak |
|---|---:|---:|---:|---|---|
| **GH01** | 1.054 | 0.560 | **-46.8%** | `2025-05-22 06:00` | Iron `0.84 kW` (79.7%), Other `0.12 kW` (11.0%), Fan `0.07 kW` (6.6%) |
| **GH02** | 1.844 | 1.080 | **-41.4%** | `2025-07-05 07:00` | Iron `0.84 kW` (45.5%), Washer `0.60 kW` (32.5%), Kettle `0.27 kW` (14.5%) |
| **GH03** | 3.589 | 2.217 | **-38.2%** | `2025-09-04 19:00` | Water Heater `2.00 kW` (55.7%), AC `1.18 kW` (32.9%), Fridge `0.15 kW` (4.2%) |

![15-Minute vs Hourly Peak Demand Masking and Coincident Loads](figures/fig2_peak_masking_and_coincidence.svg)
*Figure 3: (A) Hourly averaging understates maximum demand by 38.2%–46.8% across all three homes. (B) Exact simultaneous appliance breakdown during each home's annual peak interval.*

**Engineering implication:** Sizing residential inverters, circuit breakers, or solar-battery discharge limits from hourly meter logs would underestimate true 15-minute household peak demand by more than one-third (and nearly half in low-base-load homes like `GH01`).

### 4.4 Diurnal, Weekend, Seasonal & Unusual-Day Analysis

![24-Hour Diurnal Demand Profiles and Seasonal Cooling Sensitivity](figures/fig3_diurnal_and_seasonal_profiles.svg)
*Figure 4: (A) Mean 24-hour demand curves on weekdays (`261` d) vs. weekends (`104` d). (B) Mean daily usage across Dry (`120` d), Transition (`153` d), and Rainy (`92` d) seasonal groups.*

- **Evening Peaking & Weekend Shift:** Mean weekday demand peaked at **19:00 GMT** in `GH01` (`0.210 kW`) and `GH02` (`0.347 kW`) and at **21:00 GMT** in `GH03` (`0.919 kW`, sustained overnight by bedroom AC). Per-day consumption was **+17.2% (`GH01`)**, **+10.0% (`GH02`)**, and **+6.4% (`GH03`)** higher on weekends, driven by daytime occupancy and Saturday laundry.
- **Seasonal Cooling Dominance:** In `GH03`, mean daily demand fell **43.3%** from the Dry group (`12.82 kWh/day`, AC `8.47 kWh/day`) to the Rainy group (`7.27 kWh/day`, AC `3.02 kWh/day`). Non-AC homes (`GH01`, `GH02`) varied by less than `12%` across seasons.
- **Unusual-Day Review (`14` Flagged Days):** Excluding `41` outage days left `1,054` normal days; Tukey fencing flagged **4 days in `GH01`**, **10 in `GH02`**, and **0 in `GH03`** (`14` total). For example, on **6 May 2025** (`GH02`: `4.71 kWh` vs. `3.56 kWh` peer median, fence `4.35 kWh`), the iron and washing machine ran on the same Tuesday (`0.882 kWh` combined versus `0.00 kWh` typical peer medians) — illustrating that an upper-fence flag reflects load coincidence rather than necessarily an appliance fault.

### 4.5 Baseline Evaluation 3: Appliance Attribution & Efficiency vs. Standby Ablation
Across all three homes, monitored energy charges (`GHS 8,966.09` total excluding unmonitored load, levies, and fees) were led by **Air Conditioner (`GHS 4,023.31`, 44.9%)**, **Refrigerator (`GHS 2,019.87`, 22.5%)**, **Fan (`GHS 969.26`, 10.8%)**, and **TV (`GHS 623.28`, 7.0%)**. Total modelled standby energy was `36.28 kWh` (`GHS 63.41` allocated; `0.6%` of total bill across TV `GHS 38.87` and AC `GHS 24.54`), while refrigerator compressor-idle energy (`GHS 43.94`, `0.5%` of monitored spend) was tracked separately.

![Appliance Cost Attribution and Efficiency vs Standby Savings Ablation](figures/fig4_efficiency_vs_standby_ablation.svg)
*Figure 5: (A) Annual allocated energy cost across all 9 appliance types. (B) Full household bill repricing comparing a 10% active-energy cut on each home's leading appliance versus eliminating 100% of modelled standby.*

| Home | Scenario A: 10% Active Cut (Target) | kWh Saved | Annual Bill Saved (GHS) | Scenario B: Zero Modelled Standby | kWh Saved | Annual Bill Saved (GHS) | Leverage Ratio (A ÷ B) |
|---|---|---:|---:|---|---:|---:|---:|
| **GH01** | Fan | 21.38 | **38.27** | All standby (TV) | 7.48 | 13.46 | **2.8×** |
| **GH02** | Refrigerator | 56.16 | **100.43** | All standby (TV) | 7.48 | 13.43 | **7.5×** |
| **GH03** | Air Conditioner | 226.72 | **505.69** | All standby (TV + AC) | 21.31 | 46.10 | **11.0×** |

Because `GH03` spends significant consumption in the upper `301+ kWh` PURC block (`GHS 2.03–2.41/kWh` + `5%` levies), reducing active AC energy by just `10%` yields **GHS 505.69/year** — **11.0×** the absolute upper bound of eliminating every watt of modelled standby (`GHS 46.10/year`).

### 4.6 Architecture Evaluation: V1/V4 Prototype vs. Final Production System

| Engineering Dimension | Early Prototype (V1–V4, Dec 2–13) | Production System (Final, Dec 14–24) |
|---|---|---|
| **Horizon & Scale** | 7 days · 1 home · 6 appliances (`4,032` rows) | 365 days (2025) · 3 homes · 20 channels (`805,920` rows) |
| **Metering Architecture** | Appliance sensors only (no unmonitored load) | Dual-grain: whole-home meter + appliance sub-meters |
| **Energy Representation** | Floating-point `(watts / 1000) * 0.25` | Exact integer watt-minutes (`60,000 W·min = 1 kWh`) |
| **Tariff Model** | Flat `GHS 1.80/kWh`, no levies/fees | 2025 PURC stepped blocks (`300 kWh`), 3 rate hikes, 5% levies, GHS 10.73 fee |
| **Fault / Spike Integrity** | `4,200–7,500 W` random spikes inflated bill by **29.3%** | Clean `100.0%` telemetry by default; `--faults` QA mode preserves truth |
| **Standby Classification** | Global `0 < W ≤ 15 W` (misclassified LEDs & fridge) | Appliance-specific TV & AC standby; fridge compressor-idle separated |
| **Power BI Semantic Model** | Single flat view (`vw_clean_energy_costs`), Auto Date/Time ON | Multi-grain Star Schema (`14` tables, `9` `1:*` rels, `76` DAX measures, Auto Date/Time OFF) |
| **Cross-Layer Verification** | Manual spot checks | `8/8` unit tests, `0` balance errors / `105,120` intervals, exact Python↔SQL↔BI↔HTML parity |

### 4.7 Verification Matrix
All checks below passed against run `59addeae19a44a550310` (see [Stage3/evidence/verification.md](../Stage3/evidence/verification.md) for raw logs):
- **Unit Tests (`tests/test_simulator.py`):** `8 / 8` PASS (watt-minute conservation, stepped billing, levies, fault isolation).
- **Snapshot Integrity (`verify_data.py`):** `105,120` meter rows and `700,800` channel rows PASS; `0` duplicate timestamps; `0` negative energy registers.
- **MySQL Balance & Transaction Safety:** `0` energy-balance discrepancies across `105,120` intervals; schema-collision guard preserved earlier single-home schema; forced verification error rolled back atomically before commit.
- **SQL ↔ Python Crosscheck (`Stage3/crosscheck.py`):** Queries A–H (`3`, `6`, `144`, `20`, `3`, `36`, `23`, `9` rows) matched Python outputs at reporting precision.
- **Power BI & HTML Parity:** Power BI Modeling MCP confirmed `14` tables, `76` measures, `9` relationships, `0` errors; live Power BI Desktop refresh and Chrome QA of [home-energy-profiler.html](../home-energy-profiler.html) matched to the pesewa (`GHS 10,983.57`, `5,776.57 kWh`, `GHS 63.41`, `+GHS 1,012.83`) with `0` console errors and `0` accessibility warnings.

---

## 5. Discussion & Limitations

### 5.1 Synthetic Data & External Validity Boundary
Because both whole-home meter totals and appliance channels derive from the same minute-level generator, zero-discrepancy agreement proves **internal arithmetic consistency**, not empirical accuracy against real ECG smart-meter deployments. Power ratings, occupancy schedules, and cooling propensities are transparent scenario parameters rather than statistical estimates of Ghanaian households.

### 5.2 Electrical Engineering Simplifications
- **Active Power Only (Unity Power Factor):** The simulator models real power (W) and energy (kWh) without reactive power (var), apparent power (VA), or power factor ($\cos\phi$) variations across inductive loads (AC compressors, fans, fridge motors).
- **Sub-Interval Transients:** Even at 15-minute resolution, short motor startup inrush currents (milliseconds–seconds) and sub-minute surges are smoothed out. `Maximum 15-Min Demand` is suitable for tariff demand analysis and inverter thermal sizing, not instantaneous breaker trip curves.
- **Synthetic Seasonality:** Monthly cooling propensity follows published Tema seasonal patterns rather than actual 2025 meteorological temperature/humidity time series.

### 5.3 Tariff & Billing Edge Cases
- **Calendar-Month vs. Prepaid Vending:** Ghanaian residential prepaid customers often purchase electricity credit irregularly across months, which can shift block resets relative to calendar-month consumption billing.
- **Lifeline Eligibility:** Standard residential pricing is assumed by default; `--lifeline` models the exclusive `≤ 30 kWh/month` lifeline rate (`GHS 0.6765–0.8044/kWh` + `GHS 2.13` service fee) as a clean scenario switch, excluding utility arrears or debt-recovery deductions.
- **Pro-Rata Allocation vs. Marginal Savings:** Allocating monthly energy charges pro rata by kWh is an accounting convention; estimating true bill savings requires repricing the stepped household bill after load modification (as done in Section 4.5) because saved kWh in `GH03` come off the higher `301+ kWh` marginal tier.

### 5.4 Engineering Trade-Offs & Failure Modes

| Area | Trade-Off / Failure Mode | Mitigation Implemented |
|---|---|---|
| **MySQL 5.7 Grouping** | Early weekday/weekend SQL query returned extra groups under MySQL 5.7 strict grouping rules | Rewrote `Stage3/stage3.sql` with explicit `CASE WHEN DAYOFWEEK(...)` grouping; verified exact `6`-row match |
| **Schema Collision** | Running V5.1 `--setup` against a legacy Stage 1 database risked dropping old tables | Added pre-DDL schema check that aborts safely if legacy single-home table is present |
| **Partial Imports** | Interrupted database load could leave active views pointing to incomplete data | Wrapped verification and run-activation inside a transaction; verified rollback on forced exception |
| **Power BI Portability** | Hardcoded local folder paths break CSV refresh after `git clone` | Parameterized `SnapshotFolder`, `DataSourceMode`, `MySqlServer`, `MySqlDatabase` in `expressions.tmdl` |
| **Deneb vs. Native Visuals** | Native Power BI visuals could not match Harbour rounded layouts, custom halos, or 5-state tables | Combined 12 Vega v5 Deneb specs with native slicers/bookmarks; validated all JSON bindings programmatically |
| **HTML Delivery Size** | Embedding `700,800` raw rows in HTML would exceed browser memory limits | Pre-aggregated exact multi-grain slices + sampled interval logs into a `671.6 KB` standalone file with `0.00` KPI drift |

---

## 6. Conclusion & Future Work

### 6.1 Key Takeaways
Home Energy Profiler demonstrates that pairing **domain-faithful electrical engineering metrics** with a **multi-grain Star Schema** solves real interpretability problems in residential energy analytics:
1. **Tariff decomposition separates behaviour from policy:** Constant-rate counterfactuals immediately explain counterintuitive outcomes like `GH03`'s May bill increase (`+GHS 15.23`) during a `37.41 kWh` usage drop.
2. **Interval resolution materially changes peak engineering conclusions:** Hourly averaging conceals `38%–47%` of true 15-minute maximum demand, underscoring why sub-hourly metering matters for load management and solar/battery sizing.
3. **Prioritizing active efficiency beats standby chasing:** Targeting high-duty thermal/cooling loads (`10%` AC cut = `GHS 505.69/yr`) delivers an order-of-magnitude greater return than eliminating all modelled standby (`GHS 46.10/yr`).
4. **End-to-end engineering rigor matters:** Auditing early metrics, replacing flat views with a multi-grain Star Schema, and enforcing automated Python↔SQL↔BI↔HTML reconciliation produced a reproducible, recruiter-accessible portfolio system.

### 6.2 Phase 2 Roadmap (Future Work)
1. **Live Telemetry Ingestion:** Connect real smart-plug / CT-clamp streams (e.g., Shelly, Tuya, or MQTT-backed ESP32 energy monitors) into the existing normalized MySQL schema while retaining the `--faults` validation layer for real sensor dropouts.
2. **Prepaid Credit & Tariff Forecasting:** Add time-series forecasting (Prophet / LightGBM) to estimate days-of-credit remaining under prepaid vending patterns and warn households before crossing the `300 kWh` PURC block boundary.
3. **Appliance Degradation & Anomaly Detection:** Train baseline duty-cycle models (e.g., detecting a refrigerator whose compressor duty rises from `43%` to `75%` due to failing door seals or refrigerant loss — a failure mode invisible to fixed-watt thresholds).
4. **Solar PV & Battery Sizing Module:** Extend the 15-minute diurnal profiles with Tema solar irradiance curves to estimate self-consumption ratios, inverter kW sizing, and battery payback under PURC tariffs.
5. **Full-Stack Web Application:** Evolve the standalone HTML dashboard into a FastAPI + React/PostgreSQL web app supporting CSV/smart-meter uploads and interactive what-if tariff/efficiency sliders.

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
