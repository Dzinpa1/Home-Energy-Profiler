# Analytical Guide — Home Energy Profiler

Our question is how a home can tell whether a larger bill comes from higher usage, a tariff change or both. A second question is which loads merit attention when demand peaks. The household meter answers the first question. Separate appliance monitors help answer the second.

All calculations here use the 2025 default run, seed 42. The files in [results](results) open directly as CSVs. Home IDs refer to individual fictional households. GHS denotes Ghana cedis. Each timestamp starts an interval in Ghana local time (GMT).

## Questions and results

| # | Question | Finding and supporting table |
|---|---|---|
| 1 | How much energy did each home use? | GH01 used 575.92 kWh, GH02 used 1,349.51 and GH03 used 3,851.14. Daily averages were 1.58, 3.70 and 10.55 kWh. See [homes](results/homes.csv). |
| 2 | How much did it cost? | Estimated annual charges were GHS 1,162.35, 2,545.43 and 7,275.79. See [monthly](results/monthly.csv) and [homes](results/homes.csv). |
| 3 | How much of the meter reading can we explain? | Monitored devices accounted for 72.54%, 83.17% and 93.15% of the respective meters. Other loads used 649.05 kWh in total. See [homes](results/homes.csv). |
| 4 | Which appliances used the most? | The fan led GH01 at 37.1%, the refrigerator led GH02 at 43.1% and the air conditioner led GH03 at 59.2%. [Appliances](results/appliances.csv) gives each share, allocated charge and active time. |
| 5 | When was demand usually highest? | Average weekday demand peaked in the hours starting at 19:00, 19:00 and 21:00. [Hourly profiles](results/hourly_profile.csv) compare all 24 hours on weekdays and weekends. |
| 6 | What was running at each home’s highest demand? | An iron contributed 0.84 kW at both GH01 and GH02 peaks. GH03 drew 3.589 kW, including 2.00 kW for water heating and 1.18 kW for cooling. See [peak contributions](results/peak_contributions.csv). |
| 7 | What changes with hourly readings? | The maximum hourly averages were 46.8%, 41.4% and 38.2% lower than the maximum quarter-hour averages. Energy and monthly estimates were unchanged. See [homes](results/homes.csv). |
| 8 | Do weekends look different? | Per-day averages were 17.2%, 10.0% and 6.4% higher at weekends. The two groups contain different numbers of days. See [daily](results/daily.csv). |
| 9 | How much does cooling matter? | GH03 averaged 12.82 kWh per day in the dry group and 7.27 in the rainy group. AC alone averaged 8.47 and 3.02. See [seasonal](results/seasonal.csv). |
| 10 | Can a bill rise when use falls? | In GH03, usage fell by 37.41 kWh from April to May. A GHS 79.55 reduction at January prices and a GHS 94.78 increase from May pricing gave a net GHS 15.23 increase. See [monthly](results/monthly.csv). |
| 11 | Which days warrant a closer look? | The [14 flagged days](results/review_days.csv) include 6 May in GH02. The [load comparison](results/review_loads.csv) shows a combined 0.882 kWh for the iron and washing machine, each typically at zero on comparable days. |
| 12 | Which change would make the biggest difference? | In GH03 a 10% cut in active AC energy reduced the estimate by GHS 505.69. Eliminating all simulated standby reduced it by GHS 46.10. See [scenarios](results/scenarios.csv) for all six separate comparisons. |

## Measurement rules

- Use household energy once. The meter already includes the monitored channels plus unmonitored loads. A residual by itself cannot establish waste, faults or losses. Do not add the device rows to the meter or sum the cumulative register.
- Divide watt-minutes by 60,000 for kWh. Divide watt-minutes by the interval length in minutes and then by 1,000 for mean kW. Short activities can be averaged over longer intervals. Neither interval length gives an instantaneous peak.
- For the peak, find the largest whole-home interval and read all channel values at that exact time. The supplied run has a single maximum for each home. Python reports the first and the number of tied intervals. SQL query G returns every tie. Load factor is average kW over all 8,760 hours divided by the maximum 15-minute kW, expressed as a percentage.
- Divide active minutes by supplied minutes to measure activity. Standby is explicitly modelled for TV and AC, including idle minutes inside mixed intervals. Refrigerator compressor idle time is separate.
- The hourly curve averages a given clock hour across comparable days. Its highest point differs from the single highest hour of the year. Weekend means use Saturdays and Sundays. Energy profiles include days affected by simulated outages.
- The dry group is January through April, the rainy group is June through August, and the remaining months form a transition group. These are simplified modelling choices. Cooling already varies by month in the simulator. The seasonal result does not verify local weather effects.

## Reviewing unusual days

Of 1,095 household days, 41 include an outage. Exclude these from the high-use screen and the reference distribution. For each home, season group and day type, compute inclusive quartiles on the remaining days including the day being tested. Flag usage strictly above Q3 + 1.5 × (Q3 − Q1). This leaves 1,040 days within the threshold and flags 14 for review. The number of peers includes the day itself.

For each flagged day, compare each load with its own median in that group. These medians need not sum to the median for the home. A day can be unusual simply because several appliances ran together. A flag alone cannot establish a fault.

## Pricing and savings

The [tariff references](../MODEL.md) explain the underlying assumptions. This run uses standard residential pricing, a single first block of 300 kWh per calendar month, two levies and one service charge. The model uses the consumption date. Prepaid purchase dates and individual account adjustments could change the actual amount.

1. Recalculate each month at the applicable rates and again using January rates throughout the year. These two estimates use identical energy. Annual totals across three homes are GHS 10,983.57 and GHS 9,970.74 respectively.
2. Define the tariff gap as scheduled cost minus the January-rate comparison. Each month-to-month bill change equals the change in the January-rate comparison plus the change in that gap. The gap also depends on how much electricity was used. January has no prior month in this sample, so the change fields are blank.
3. The main scenario uses 3 May. Moving the tariff change to 1 May increases the combined estimate by GHS 9.01 across the three homes. The two PURC documents are linked in the model notes. This is a sensitivity check.
4. Allocate each month’s energy charge by share of metered kWh, including Other. Levies and service charges stay at the household level. Allocations alone cannot predict savings.
5. Recalculate the bills after altering usage. In one case, remove 10% of the leading appliance’s active energy on every day, leaving idle consumption unchanged. In another, remove all simulated standby. Each comparison starts from the original household and keeps the other loads fixed. The standby case is an upper bound. The efficiency case assumes the same service using less energy. It does not assume any change to food storage or equipment operating schedules. Do not add the two savings estimates.

## Repeat the work

Run these commands from the project root folder (containing `README.md`). The first creates a new folder and refuses to overwrite previous output. Its default input is the bundled clean run.

~~~powershell
python Stage3/analyse.py --out my_results
~~~

To test the effect of interval length, generate a separate hourly run from the same minute-level activity.

~~~powershell
python sensor_simulator.py --interval 60 --csv-only --out hourly
python Stage3/verify_intervals.py . hourly
~~~

For the optional database check, follow the [MySQL setup](../README.md) and select the full default run. Execute [stage3.sql](stage3.sql) in MySQL Workbench or run the following read-only comparison against the supplied result tables. Keep the simulator source unchanged because its fingerprint is part of the run ID.

~~~powershell
python Stage3/crosscheck.py
~~~

The ten result tables in [results/](results/) describe the bundled run. A different seed or configuration produces a different scenario. The supplied comparison script expects the original run and row counts.
