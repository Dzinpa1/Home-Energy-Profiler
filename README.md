# Home Energy Profiler

**Power BI (PBIP · TMDL · PBIR · Deneb) · Python · MySQL | Synthetic 2025 Residential Monitoring in Tema, Ghana**

An end-to-end residential electricity analytics project modelling **3 synthetic households (`GH01`, `GH02`, `GH03`)**, **20 monitored appliance channels**, and **whole-home utility meters** across every 15-minute interval of **2025** (`105,120` meter intervals, `700,800` appliance intervals). Bills are computed daily against **2025 Ghana PURC residential tiered tariffs** (including the May 3, July 1, and October 1 rate updates, 3% public lighting & 2% electrification levies, and GHS 10.73 monthly service fee).

> **Scope note:** All meter and appliance records are synthetic (seed `42`, Africa/Accra GMT). No private customer data or actual ECG records are included. See [MODEL.md](MODEL.md) for cited PURC tariff sources and modelling assumptions.

## Live Dashboard

**[Open the interactive dashboard](https://dzinpa1.github.io/Home-Energy-Profiler/)** - no login or Power BI licence needed; works on desktop and mobile.

## Documentation & Reports

| Audience | GitHub Markdown | Printable PDF |
|---|---|---|
| **Hiring Managers & Recruiters** *(2-page executive brief)* | [docs/CASE_STUDY.md](docs/CASE_STUDY.md) | [Home_Energy_Profiler_Case_Study.pdf](docs/Home_Energy_Profiler_Case_Study.pdf) |
| **Engineers & Technical Reviewers** *(6-section full technical report)* | [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md) | [Home_Energy_Profiler_Technical_Report.pdf](docs/Home_Energy_Profiler_Technical_Report.pdf) |

---

## Headline Findings (2025 Default Run)

| Home | Occupants | Monitored Channels | Annual kWh | Monitored Coverage | Peak 15-min kW | Annual Bill (GHS) | At Jan Rates (GHS) | PURC Rate Impact (GHS) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 72.5% | 1.054 | 1,162.35 | 1,055.59 | +106.76 |
| **GH02** | 4 | 7 | 1,349.51 | 83.2% | 1.844 | 2,545.43 | 2,300.56 | +244.87 |
| **GH03** | 5 | 9 | 3,851.14 | 93.2% | 3.589 | 7,275.79 | 6,614.59 | +661.20 |
| **Total** | **11** | **20** | **5,776.57** | **88.8%** | **3.589** | **10,983.57** | **9,970.74** | **+1,012.83** |

- **Bills can rise even when usage falls:** In `GH03`, May consumption dropped by **37.41 kWh** vs. April (saving GHS 79.55 at constant January rates), yet the May 3 PURC tariff increase added **GHS 94.78**, producing a **+GHS 15.23 net bill increase**.
- **Peak masking from hourly averaging:** Aggregating 15-minute readings to hourly intervals leaves energy and bills identical, but understates peak demand by **46.8% (`GH01`)**, **41.4% (`GH02`)**, and **38.2% (`GH03`)**.
- **Efficiency vs. standby ceiling:** A 10% reduction in active Air Conditioner usage saves `GH03` **GHS 505.69/year**, compared with **GHS 46.10/year** if all modelled standby draw were eliminated.

---

## Power BI Architecture

Built as a Git-native **Power BI Project (`home_energy_profiler.pbip`)** with TMDL semantic model definitions, PBIR report JSONs, a custom Harbour theme ([themes/Harbour.json](themes/Harbour.json)), and **12 custom Vega v5 Deneb visuals** across 6 pages (`Overview`, `Equipment`, `Diagnostics`, drillthrough `Appliance detail`, custom tooltip `Reading details`, and `Metric guide`).

### Multi-Grain Star Schema

```mermaid
erDiagram
    DimDate ||--o{ FactMeterReadings : "usage_date"
    DimDate ||--o{ FactSensorReadings : "usage_date"
    DimDate ||--o{ FactMonthlyBills : "month_start"
    DimHousehold ||--o{ FactMeterReadings : "home_id"
    DimHousehold ||--o{ FactSensorReadings : "home_id"
    DimHousehold ||--o{ FactMonthlyBills : "home_id"
    Hour ||--o{ FactMeterReadings : "usage_hour"
    Hour ||--o{ FactSensorReadings : "usage_hour"
    DimAppliance ||--o{ FactSensorReadings : "appliance"
```

- **Multi-grain integrity:** Whole-home kWh, peak demand (kW), and outages aggregate from `FactMeterReadings`; appliance profiles and standby from `FactSensorReadings`; tiered PURC bills and January counterfactuals from `FactMonthlyBills` — avoiding meter/appliance double-counting.
- **Model best practices:** Auto Date/Time disabled (`DimDate` marked as official Date table), implicit measures discouraged (`summarizeBy: none` on fact/key columns), dedicated `_Measures` table organized into 5 display folders (exported in [dax/energy_profiler_measures.dax](dax/energy_profiler_measures.dax)).
- **Dual-source Power Query parameters:** Switch between bundled offline CSVs (`DataSourceMode = "CSV"`, default) and live MySQL (`DataSourceMode = "MySQL"`) in **Transform data → Edit parameters**.

---

## Quick Start

### 1. Preview the Interactive HTML Dashboard (No Setup Required)

Open [home-energy-profiler.html](home-energy-profiler.html) directly in any browser (or serve it via GitHub Pages) to explore all 5 interactive Harbour views (`Overview`, `Equipment`, `Diagnostics`, `Appliance detail`, and `Metric guide`) with live Household (`GH01`–`GH03`) and Date range slicers matching the Power BI model to the pesewa.

### 2. Open and Refresh in Power BI Desktop (No MySQL Required)

1. Open [home_energy_profiler.pbip](home_energy_profiler.pbip) in Power BI Desktop (Developer Mode / PBIP enabled).
2. If you cloned the repository into a different path, open **Transform data → Edit parameters** and set `SnapshotFolder` to your local `snapshot` folder path (keeping `DataSourceMode = "CSV"`).
3. Click **Refresh** to load all 14 tables directly from [snapshot/](snapshot/).
4. To connect to your live MySQL `home_energy` database instead, set `DataSourceMode = "MySQL"` (plus `MySqlServer` and `MySqlDatabase`).

### 3. Run the Python + MySQL Pipeline (Optional)

Requires Python 3.10+ and a running MySQL server.

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with your local DB_HOST, DB_PORT, DB_USER, DB_PASSWORD
python sensor_simulator.py --setup
```

Then run [analysis.sql](analysis.sql) or [Stage3/stage3.sql](Stage3/stage3.sql) in MySQL Workbench, or cross-check SQL against Python:

```powershell
python Stage3/crosscheck.py
```

### 4. Verify Data & Run Automated Tests (No MySQL Required)

```powershell
python verify_data.py
python -m unittest discover -s tests -v
python Stage3/analyse.py --out analysis_check
```

---

## Repository Map

| Path | Purpose |
|---|---|
| [home-energy-profiler.html](home-energy-profiler.html) | Self-contained interactive HTML mirror of the Harbour Power BI dashboard (zero external dependencies) |
| [docs/](docs/) | Executive Case Study, 6-section Technical Report (Markdown + PDF), and vector Harbour figures (`docs/figures/`) |
| [home_energy_profiler.pbip](home_energy_profiler.pbip) | Power BI Project entry point |
| [home_energy_profiler.SemanticModel/](home_energy_profiler.SemanticModel/) | TMDL Star Schema (14 tables, 76 measures, 9 relationships, M parameters) |
| [home_energy_profiler.Report/](home_energy_profiler.Report/) | PBIR report (6 pages, 12 Vega v5 Deneb visuals, bookmarks, drillthrough) |
| [dax/energy_profiler_measures.dax](dax/energy_profiler_measures.dax) | Complete DAX measure library synced with `_Measures.tmdl` |
| [themes/](themes/) | Custom Harbour theme JSON & SVG page layout assets |
| [sensor_simulator.py](sensor_simulator.py) | Minute-level synthetic load & 2025 PURC tariff simulator (exact integer watt-minutes) |
| [schema.sql](schema.sql) & [analysis.sql](analysis.sql) | Normalized MySQL schema, active-run views, and energy balance verification queries |
| [verify_data.py](verify_data.py) & [tests/test_simulator.py](tests/test_simulator.py) | Independent snapshot verifier & unit test suite (8 tests) |
| [snapshot/](snapshot/) & [monthly_summary.csv](monthly_summary.csv) | Complete reproducible 2025 CSV dataset (`run_id: 59addeae19a44a550310`) |
| [Stage3/](Stage3/) | 12-question analytical guide ([Stage3/README.md](Stage3/README.md)), SQL/Python crosscheck, and results |
| [MODEL.md](MODEL.md) | Cited PURC tariff schedules, behavioural assumptions, and scope limits |
| [Stage3/evidence/verification.md](Stage3/evidence/verification.md) | Verification log covering unit, snapshot, interval, and SQL parity checks |
