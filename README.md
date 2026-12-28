# Home Energy Profiler

**Power BI · Python · MySQL | Simulated 2025 Household Electricity Analysis (Tema, Ghana)**

Regular electricity meters only show a monthly total. Households can't tell which appliances cost the most, when usage peaks during the day, how much standby power is wasted, or whether a higher bill came from using more power or from PURC raising rates.

**Home Energy Profiler** analyzes a full year of simulated 15-minute electricity readings across **3 Ghanaian homes (`GH01`, `GH02`, `GH03`)** and **20 monitored appliances** (`105,120` whole-home meter intervals and `700,800` appliance intervals). Monthly bills are calculated against Ghana's actual **2025 PURC residential tiered tariffs** (including the May 3, July 1, and October 1 rate increases, 3% public lighting and 2% electrification levies, and the GHS 10.73 monthly service fee).

> **Note on data:** All readings are simulated (`seed = 42`, Africa/Accra GMT) to model realistic Ghanaian household usage without using private customer records. See [MODEL.md](MODEL.md) for the PURC tariff sources and modelling assumptions.

## Live Dashboard

**[Open the interactive dashboard →](https://dzinpa1.github.io/Home-Energy-Profiler/)**  
Works directly in any desktop or mobile browser—no login or Power BI licence required.

## Reports & Documentation

| Reader | GitHub Markdown | Printable PDF |
|---|---|---|
| **Quick Overview** *(2-page summary for recruiters & hiring managers)* | [docs/CASE_STUDY.md](docs/CASE_STUDY.md) | [Home_Energy_Profiler_Case_Study.pdf](docs/Home_Energy_Profiler_Case_Study.pdf) |
| **Full Technical Report** *(methodology, formulas, checks & limitations)* | [docs/TECHNICAL_REPORT.md](docs/TECHNICAL_REPORT.md) | [Home_Energy_Profiler_Technical_Report.pdf](docs/Home_Energy_Profiler_Technical_Report.pdf) |

---

## Key Findings (2025 Simulation)

| Home | Occupants | Appliances Monitored | Annual kWh | Share Monitored | Peak 15-min kW | Annual Bill (GHS) | At Jan Rates (GHS) | Extra Cost from 2025 Hikes (GHS) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GH01** | 2 | 4 | 575.92 | 72.5% | 1.054 | 1,162.35 | 1,055.59 | +106.76 |
| **GH02** | 4 | 7 | 1,349.51 | 83.2% | 1.844 | 2,545.43 | 2,300.56 | +244.87 |
| **GH03** | 5 | 9 | 3,851.14 | 93.2% | 3.589 | 7,275.79 | 6,614.59 | +661.20 |
| **Total** | **11** | **20** | **5,776.57** | **88.8%** | **3.589** | **10,983.57** | **9,970.74** | **+1,012.83** |

- **Bills can still go up when usage goes down:** In `GH03`, May electricity use dropped by **37.41 kWh** compared to April (which would have saved GHS 79.55 at January prices). Because PURC raised rates on May 3 (+GHS 94.78), the monthly bill still increased by **GHS 15.23**.
- **Cutting active use saves far more than unplugging standby devices:** Reducing active Air Conditioner use in `GH03` by **10%** saves **GHS 505.69/year**, compared with **GHS 46.10/year** if every watt of standby draw were eliminated.
- **Hourly readings hide real peak loads:** Averaging the same 15-minute data into hourly intervals keeps total energy and bills identical, but understates peak power demand by **46.8% (`GH01`)**, **41.4% (`GH02`)**, and **38.2% (`GH03`)**—an important factor when sizing inverters, breakers, or solar batteries.

---

## How the Power BI Model Is Structured

Built as a **Power BI Project (`home_energy_profiler.pbip`)** with a clean Star Schema, a custom theme ([themes/Harbour.json](themes/Harbour.json)), and **12 custom Vega visuals (Deneb)** across 6 pages (`Overview`, `Equipment`, `Diagnostics`, `Appliance detail`, `Reading details` tooltip, and `Metric guide`).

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

- **No double-counting:** Whole-home meter totals (`FactMeterReadings`), individual appliance readings (`FactSensorReadings`), and monthly bills (`FactMonthlyBills`) sit in separate fact tables so appliance readings are never added on top of the main meter.
- **Clean DAX & data model:** Auto Date/Time is turned off (`DimDate` is marked as the Date table), implicit summarization is turned off on numeric fact columns, and all **76 DAX measures** live in `_Measures` grouped into 5 folders (also exported in [dax/energy_profiler_measures.dax](dax/energy_profiler_measures.dax)).
- **Works offline or with MySQL:** Power Query parameters let you switch between the bundled CSV files (`DataSourceMode = "CSV"`, default) and a live MySQL database (`DataSourceMode = "MySQL"`).

---

## How to Run or Explore

### 1. View the Live Dashboard (Fastest)
Open **[dzinpa1.github.io/Home-Energy-Profiler](https://dzinpa1.github.io/Home-Energy-Profiler/)** in any browser to filter by household (`GH01`–`GH03`) and month range, inspect hourly appliance profiles, check standby costs, and review high-load or outage events.

### 2. Open in Power BI Desktop (No MySQL Needed)
1. Open [home_energy_profiler.pbip](home_energy_profiler.pbip) in Power BI Desktop.
2. If you cloned the repo to a different folder, go to **Transform data → Edit parameters** and point `SnapshotFolder` to your local `snapshot` folder (leave `DataSourceMode = "CSV"`).
3. Click **Refresh** to load all 14 tables from [snapshot/](snapshot/).
4. To use a local MySQL `home_energy` database instead, set `DataSourceMode = "MySQL"` along with `MySqlServer` and `MySqlDatabase`.

### 3. Run the Python + MySQL Pipeline (Optional)
Requires Python 3.10+ and MySQL:

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with your local DB_HOST, DB_PORT, DB_USER, DB_PASSWORD
python sensor_simulator.py --setup
```

Run [analysis.sql](analysis.sql) or [Stage3/stage3.sql](Stage3/stage3.sql) in MySQL Workbench, or compare MySQL results directly against Python:

```powershell
python Stage3/crosscheck.py
```

### 4. Run Tests & Data Checks (No MySQL Needed)

```powershell
python verify_data.py
python -m unittest discover -s tests -v
python Stage3/analyse.py --out analysis_check
```

---

## Repository Contents

| Path | What It Does |
|---|---|
| [index.html](index.html) & [home-energy-profiler.html](home-energy-profiler.html) | Live interactive web version of the dashboard hosted on GitHub Pages |
| [docs/](docs/) | 2-page Case Study, 6-section Technical Report (Markdown + PDF), and SVG charts |
| [home_energy_profiler.pbip](home_energy_profiler.pbip) | Power BI Project file |
| [home_energy_profiler.SemanticModel/](home_energy_profiler.SemanticModel/) | Power BI data model (14 tables, 76 DAX measures, 9 relationships) |
| [home_energy_profiler.Report/](home_energy_profiler.Report/) | Power BI report layout (6 pages, 12 Vega visuals, bookmarks, drillthrough) |
| [dax/energy_profiler_measures.dax](dax/energy_profiler_measures.dax) | Full list of DAX measures |
| [themes/Harbour.json](themes/Harbour.json) | Custom Power BI color and font theme |
| [sensor_simulator.py](sensor_simulator.py) | Generates the 2025 15-minute usage data and PURC monthly bills |
| [schema.sql](schema.sql) & [analysis.sql](analysis.sql) | MySQL database schema, active-run views, and SQL check queries |
| [verify_data.py](verify_data.py) & [tests/test_simulator.py](tests/test_simulator.py) | Data validation script and unit tests (8 tests) |
| [snapshot/](snapshot/) & [monthly_summary.csv](monthly_summary.csv) | Bundled 2025 CSV dataset (`run_id: 59addeae19a44a550310`) |
| [Stage3/](Stage3/) | 12-question analysis guide ([Stage3/README.md](Stage3/README.md)), SQL/Python check script, and summary CSVs |
| [MODEL.md](MODEL.md) | Cited PURC tariff sources and simulation assumptions |
