# Home Energy Profiler — Executive Case Study

**End-to-End Residential Electricity Analytics · Power BI (`PBIP` · `TMDL` · `Deneb`) · Python · MySQL · HTML5**  
**Repository:** [github.com/Dzinpa1/Home-Energy-Profiler](https://github.com/Dzinpa1/Home-Energy-Profiler) · **Live Dashboard:** [home-energy-profiler.html](../home-energy-profiler.html) · **Full Paper:** [Technical Report](TECHNICAL_REPORT.md)

---

## 1. The Problem

Under Ghana's stepped residential electricity tariffs (`0–300 kWh` vs. `301+ kWh`, 5% statutory levies, GHS 10.73 monthly fee, and mid-year PURC rate revisions), households face two practical blind spots:
1. **Why did my bill jump?** A utility meter alone cannot separate **higher electricity consumption** from **regulatory tariff increases**.
2. **Which appliances actually drive cost and peak load?** Aggregate meters conceal coincident peaks, seasonal cooling surges, and whether targeting standby waste is worth the effort compared with active efficiency.

**Home Energy Profiler** solves both questions through a fully reconciled, multi-grain analytics pipeline covering **3 synthetic households in Tema, Ghana (`GH01`–`GH03`)** and **20 monitored appliance channels** across every 15-minute interval of **2025**.

| Scale & Data | Semantic Model | Visual Delivery | Verification |
|---|---|---|---|
| **805,920** 15-min intervals (`105,120` meter + `700,800` sensor) | **14-table Star Schema** (`9` `1:*` rels, `76` DAX measures, Auto Date/Time OFF) | **6 Power BI pages** (`12` Vega v5 Deneb visuals) + **standalone HTML mirror** | **0 discrepancies** across Python, MySQL, Power BI & HTML (`8/8` unit tests) |

---

## 2. Top 3 Quantified Findings (2025 Default Run)

| Home | Occupants | Channels | Annual kWh | Monitored Share | Peak 15-Min kW | Hourly Peak Masking | Annual Bill (GHS) | PURC Rate Impact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 72.5% | 1.054 | -46.8% | 1,162.35 | +106.76 (+10.1%) |
| **GH02** | 4 | 7 | 1,349.51 | 83.2% | 1.844 | -41.4% | 2,545.43 | +244.87 (+10.6%) |
| **GH03** | 5 | 9 | 3,851.14 | 93.2% | 3.589 | -38.2% | 7,275.79 | +661.20 (+10.0%) |
| **Total** | **11** | **20** | **5,776.57** | **88.8%** | **3.589** | — | **10,983.57** | **+1,012.83 (+10.2%)** |

1. **Bills can rise even when consumption falls:** Mid-year PURC revisions (`3 May`, `1 Jul`, `1 Oct 2025`) added **GHS 1,012.83 (+10.2%)** above constant January rates (`GHS 9,970.74`). In `GH03`, May usage dropped **37.41 kWh** vs. April (saving `GHS 79.55` at Jan rates), yet the May 3 rate hike added **GHS 94.78**, producing a **+GHS 15.23 net bill increase**.
2. **Hourly meter data hides 38%–47% of peak demand:** Running the identical minute-level loads at 60-minute resolution kept annual energy and bills identical (`0.00` drift), but understated peak demand by **46.8% (`GH01`)**, **41.4% (`GH02`)**, and **38.2% (`GH03`)** — a critical distortion for inverter, breaker, or solar-battery sizing.
3. **Active efficiency beats standby elimination by up to 11×:** Repricing full tiered bills shows a **10% active cut on `GH03`'s Air Conditioner** saves **GHS 505.69/year**, compared with an upper bound of **GHS 46.10/year** if every watt of modelled standby were eliminated (`7.5×` for Refrigerator in `GH02`; `2.8×` for Fan in `GH01`).

![Monthly Bill vs Constant January Counterfactual and GH03 May Paradox](figures/fig1_monthly_bill_vs_counterfactual.svg)

---

## 3. Architecture & Technical Stack

![End-to-End Architecture and Multi-Grain Star Schema](figures/fig5_system_architecture.svg)

- **Python Simulation & Tariff Engine (`sensor_simulator.py`):** Simulates 1-minute appliance duty cycles, 41 ECG outage events (`71.5` hrs), unmonitored base load, and stepped PURC tariffs using **exact integer watt-minutes** (`60,000 W·min = 1 kWh`) to eliminate floating-point drift.
- **Normalized MySQL & Offline Snapshot:** Stores multi-grain tables (`meter_readings`, `sensor_readings`, `monthly_bills`) with active-run views, schema-collision guards, transactional rollback protection, and byte-identical CSV snapshots.
- **Git-Native Power BI (`PBIP` / `TMDL` / `PBIR`):** Multi-grain Star Schema separates whole-home meters, sub-metered appliances, and monthly bills to prevent double-counting. Dual Power Query parameters (`DataSourceMode = "CSV" | "MySQL"`) let reviewers refresh offline with zero database setup, while 12 custom **Vega v5 Deneb** visuals implement the custom Harbour design system.
- **Zero-Dependency Interactive Web Mirror:** [home-energy-profiler.html](../home-energy-profiler.html) (`671.6 KB`) replicates all 5 Harbour pages, live Household/Date slicers, and cross-filtering directly in any browser with pesewa-exact parity to Power BI.

---

## 4. Engineering Rigor: From Early Prototype to Audited Production System

Rather than shipping an unchecked prototype, the project underwent a formal **electrical engineering and BI architecture audit** that resolved five high-impact flaws:

| Audit Finding in Early Prototype (V1–V4) | Production Engineering Fix |
|---|---|
| Appliance-agnostic `4,200–7,500 W` random spikes inflated total bill by **29.3%** | Removed artificial corruption from default run (`100.0%` valid); isolated QA fault injection behind `--faults` while preserving ground-truth energy |
| Global `≤ 15 W` rule misclassified LEDs & fridge compressor-off as "standby" | Separated 5 explicit operating states (`Operating`, `Standby`, `Compressor idle`, `Off`, `Supply interrupted`) |
| Single flat MySQL view (`vw_clean_energy_costs`) risked meter/device double-counting | Rebuilt into a **14-table multi-grain Star Schema** (`FactMeterReadings`, `FactSensorReadings`, `FactMonthlyBills`) with `76` folder-organized DAX measures |
| 7-day flat-rate (`GHS 1.80/kWh`) window missed seasonality and stepped blocks | Expanded to full **365-day 2025 PURC tariff model** (`0–300` / `301+ kWh`, 3 hikes, 5% levies, GHS 10.73 fee, January counterfactual) |
| Manual spot-checks only; MySQL 5.7 weekday-grouping edge case | Added `8` automated unit tests, `verify_data.py`, `Stage3/crosscheck.py` (`0` SQL↔Python discrepancies across `105,120` intervals & `36` bills) |

---

## 5. Transparency & How to Explore

- **Transparency:** All telemetry is **synthetic** (`seed = 42`, Tema, Ghana GMT), grounded in published Ghanaian household literature (Sakah et al., LBNL 2019; Ghana Energy Commission; PURC 2024–2025 gazettes) to demonstrate analytical architecture — not real customer records.
- **Explore in 10 seconds:** Open [home-energy-profiler.html](../home-energy-profiler.html) in any browser (no install needed), open [home_energy_profiler.pbip](../home_energy_profiler.pbip) in Power BI Desktop (offline CSV refresh enabled by default), or read the full 6-section methodology, formulas, ablations, and limitations in [docs/TECHNICAL_REPORT.md](TECHNICAL_REPORT.md).
