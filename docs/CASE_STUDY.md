# Home Energy Profiler — Project Summary

**Python · MySQL · Power BI (`PBIP` · `DAX` · `Deneb`) · Interactive Web Dashboard**  
**Live Dashboard:** [dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/) · **Code:** [github.com/Dzinpa1/Home-Energy-Profiler](https://github.com/Dzinpa1/Home-Energy-Profiler) · **Full Report:** [Technical Report](TECHNICAL_REPORT.md)

---

## 1. The Problem

Under Ghana's tiered residential electricity tariffs (`0–300 kWh` vs. `301+ kWh`, 5% levies, a GHS 10.73 monthly service fee, and mid-year PURC rate adjustments), a standard electricity meter only shows one monthly total. That leaves households with two blind spots:
1. **Why did my bill go up?** A single meter total cannot separate **using more electricity** from **PURC raising tariffs**.
2. **Where should I cut back?** Aggregate meters hide which appliances actually drive spending, when power demand peaks, and whether unplugging standby devices saves meaningful money compared with cutting heavy appliance use.

**Home Energy Profiler** answers both questions using a full year of simulated 15-minute readings across **3 Ghanaian households (`GH01`–`GH03`)** and **20 monitored appliances** over **2025**.

| Data Scale | Power BI Model | Dashboards | Checks Passed |
|---|---|---|---|
| **805,920** 15-min intervals (`105,120` meter + `700,800` appliance) | **14-table Star Schema** (`9` relationships, `76` DAX measures) | **6 Power BI pages** (`12` custom visuals) + **live HTML version** | **0 mismatches** across Python, MySQL, Power BI & HTML (`8/8` unit tests) |

---

## 2. Main Findings (2025 Simulation)

| Home | Occupants | Appliances | Annual kWh | Share Monitored | Peak 15-Min kW | Hourly Peak Drop | Annual Bill (GHS) | Extra Cost from 2025 Hikes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 72.5% | 1.054 | -46.8% | 1,162.35 | +106.76 (+10.1%) |
| **GH02** | 4 | 7 | 1,349.51 | 83.2% | 1.844 | -41.4% | 2,545.43 | +244.87 (+10.6%) |
| **GH03** | 5 | 9 | 3,851.14 | 93.2% | 3.589 | -38.2% | 7,275.79 | +661.20 (+10.0%) |
| **Total** | **11** | **20** | **5,776.57** | **88.8%** | **3.589** | — | **10,983.57** | **+1,012.83 (+10.2%)** |

1. **Bills can rise even when usage drops:** Mid-year PURC rate revisions (`3 May`, `1 Jul`, `1 Oct 2025`) added **GHS 1,012.83 (+10.2%)** compared with keeping January rates all year (`GHS 9,970.74`). In `GH03`, May usage fell by **37.41 kWh** vs. April (saving `GHS 79.55` at January rates), yet the May 3 rate hike added **GHS 94.78**, leaving a **+GHS 15.23 higher bill**.
2. **Hourly readings hide 38%–47% of peak power demand:** Aggregating the same minute-by-minute activity into hourly intervals left total kWh and monthly bills unchanged, but understated peak demand by **46.8% (`GH01`)**, **41.4% (`GH02`)**, and **38.2% (`GH03`)**—a major trap when sizing inverters, breakers, or solar batteries.
3. **Cutting active AC use beats unplugging standby by up to 11×:** Recalculating full tiered bills shows a **10% cut in active Air Conditioner use** saves `GH03` **GHS 505.69/year**, compared with **GHS 46.10/year** if every watt of standby draw were eliminated (`7.5×` for the Refrigerator in `GH02`; `2.8×` for the Fan in `GH01`).

![Monthly Bill vs Constant January Rates and GH03 May Bill Increase](figures/fig1_monthly_bill_vs_counterfactual.svg)

---

## 3. How It Was Built

![Project Architecture and Power BI Star Schema](figures/fig5_system_architecture.svg)

- **Python Simulator & PURC Tariff Calculator (`sensor_simulator.py`):** Simulates minute-by-minute appliance schedules, 41 ECG outage events (`71.5` hours), unmonitored base load, and stepped 2025 PURC tariffs using **whole integer watt-minutes** (`60,000 W·min = 1 kWh`) so totals never drift from rounding.
- **MySQL Database & Offline CSVs:** Stores meter readings, appliance readings, and monthly bills in normalized tables with active-run views, rollback safety on failed imports, and matching CSV snapshots.
- **Power BI Project (`home_energy_profiler.pbip`):** Separates whole-home meters, sub-metered appliances, and monthly bills into a 14-table Star Schema so totals are never double-counted. Power Query parameters let anyone refresh offline from the bundled CSVs without installing MySQL. Custom Deneb visuals include a single-scale hourly appliance power chart and a standby cost donut breakdown.
- **Live Web Dashboard:** [dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/) lets recruiters and hiring managers interact with all 5 views, household/month slicers, and appliance drilldowns directly in any browser with the exact same numbers as Power BI.

---

## 4. What Improved After Reviewing the Early Prototype

Before finalizing the project, an engineering and data-model review caught five major flaws in the early prototype and rebuilt it cleanly:

| Issue in Early Prototype | Fix in Final Version |
|---|---|
| Random `4,200–7,500 W` test spikes on every appliance inflated total bills by **29.3%** | Removed artificial noise from the default dataset (`100.0%` valid) and moved optional fault testing behind `--faults` |
| A blanket `≤ 15 W` rule mislabelled LED lights and fridge compressor pauses as "standby" | Separated 5 clear states: `Operating`, `Standby`, `Compressor idle`, `Off`, and `Supply interrupted` |
| A single flat MySQL view risked double-counting meter and appliance totals | Rebuilt into a **14-table Star Schema** (`FactMeterReadings`, `FactSensorReadings`, `FactMonthlyBills`) with `76` organized DAX measures |
| A 7-day flat-rate (`GHS 1.80/kWh`) test missed seasons and tiered pricing | Expanded to a full **365-day 2025 PURC tiered tariff model** (`0–300` / `301+ kWh`, 3 hikes, 5% levies, GHS 10.73 fee, January-rate comparison) |
| Manual spot-checks only; MySQL 5.7 weekday-grouping edge case | Added `8` automated unit tests, `verify_data.py`, and `Stage3/crosscheck.py` (`0` mismatches across `105,120` intervals & `36` bills) |

---

## 5. Transparency & How to Explore

- **Simulated data:** All readings are **simulated** (`seed = 42`, Tema, Ghana GMT) using published Ghanaian household studies (Sakah et al., LBNL 2019; Ghana Energy Commission; 2024–2025 PURC tariff gazettes)—no private customer data is included.
- **Explore in 10 seconds:** Open the **[live dashboard](https://dzinpa1.github.io/Home-Energy-Profiler/)** in your browser, open [home_energy_profiler.pbip](../home_energy_profiler.pbip) in Power BI Desktop (offline CSV refresh enabled by default), or read the full methodology and formulas in [docs/TECHNICAL_REPORT.md](TECHNICAL_REPORT.md).
