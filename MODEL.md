# Model and evidence

## Measurement and behaviour

Each monitor represents one appliance or a group of lamps. Ordinary utility meters provide the combined household reading. Separate simulated instruments provide appliance readings. Additional loads represent unmonitored electronics and short activities. No household total is inferred from utility credit purchases.

The model is inspired by [Sakah et al. (2019), sections 3.2.2 and 4.1](https://eta-publications.lbl.gov/sites/default/files/a_study_of_appliance_ownership_and_electricity_consumption_determinants_in_urban_ghanaian_households_jan_2019.pdf). In Tema, the researchers monitored appliance use at 30-minute resolution, collected hourly household readings, and analysed 60 complete household datasets for selected weekdays and weekend days in 2017. Their reported annual figures were extrapolated. The study informs timing and appliance selection. Its individual readings were unavailable.

The three scenarios, their exact power levels and schedules, and the whole year of 15-minute readings are model choices. See HOMES, SPECS and COOLING in the Python source. The following assumptions can be reviewed independently.

- GH01 has a TV, fan, four LED lamps on one channel and iron. GH02 adds a fridge, kettle and washing machine and has six lamps. GH03 adds an AC and water heater and has eight lamps. The homes have two, four and five occupants. The [2021 Ghana census highlights](https://census2021.statsghana.gov.gh/gssmain/fileUpload/reportthemelist/Volume%203%20Highlights.pdf) provide household size context. No incomes have been assigned.
- People are more likely to be away during weekday daytime hours. Washing is most likely on Saturdays. TV sessions and lighting favour evenings. The refrigerator follows hourly compressor cycles. The iron and water heater cycle during scheduled sessions. The washer has heat, wash, rinse and spin stages. The cooling schedule uses a monthly propensity informed by [the Tema cooling study, section 5.1.3](https://tuprints.ulb.tu-darmstadt.de/17643/1/2_Dissertation_Marriette_Mertens.pdf). Actual 2025 weather was not used.
- Individual power levels are illustrative model inputs. The [Energy Commission handbook, domestic appliance examples](https://energycom.gov.gh/index.php/planning/energy-statistics?download=98%3A2021-key-energy-statistics) helps establish scale. No claim is made that any value is a national average or the specification of a particular product.
- Additional unmonitored power starts at 8 W plus 2 W per occupant. A small number of 12 to 60 W sessions are added during occupied periods. These are explicit assumptions. The difference between meter and appliance totals therefore measures the simulated unmonitored load. It is not evidence of theft, waste or losses.
- The [Energy Commission, 2026 Key Energy Statistics, table 3.16](https://energycom.gov.gh/index.php/planning/energy-statistics?download=855%3A2026-energy-statistics) reports 12.2 annual interruptions and 21.5 hours for the 2025 ECG metro category. The model uses daily probability 12.2/365 and durations of 25 to 186 minutes. Individual random outcomes differ. Outages are contained within a calendar day, with no backup power and no automatic extension of interrupted sessions. Full outages remain visible as zero use. We assume the logger can record or recover outage duration.
- Minute-level activity is aggregated to the chosen interval. A 2 kW kettle on for 3 minutes uses 0.1 kWh, equivalent to 400 W averaged over 15 minutes. Active minutes count powered minutes, including actual heating periods for cycling devices. TV and AC standby energy also includes the idle part of mixed intervals. Refrigerator compressor idle energy is separate from standby. The state label prioritises active operation in mixed intervals.
- For QA only, --faults affects observations with a 0.2% chance of a missing reading and 0.1% chance of a negative reading per supplied channel interval. The dashboard view returns NULL for their validated values. Simulated physical energy and billing still use the original truth. Outages and measurement faults have different meanings.

## Pricing assumptions

The model estimates calendar-month residential expenditure. The unit rates below are GHS per kWh. Divide the published pesewa figures by 100. Click each effective date for the source document.

| Effective date | Lifeline | First 300 kWh | Above 300 kWh |
|---|---:|---:|---:|
| [1 October 2024](https://www.purc.com.gh/attachment/994532-20241029051019.pdf) | 0.676495 | 1.532683 | 2.025190 |
| [3 May 2025](https://www.purc.com.gh/attachment/144716-20250602070612.pdf) | 0.776274 | 1.758743 | 2.323892 |
| [1 July 2025](https://purc.com.gh/attachment/415112-20250721040755.pdf) | 0.795308 | 1.801867 | 2.380873 |
| [1 October 2025](https://www.purc.com.gh/attachment/151888-20251003101018.pdf) | 0.804389 | 1.822442 | 2.408059 |

The [PURC announcement, table 2](https://webmail.purc.com.gh/attachment/720141-20250411070456.pdf) gives 3 May. [A separate PURC decision appendix](https://purc.com.gh/attachment/193147-20250508090515.pdf) gives 1 May. We chose 3 May and kept a single 300 kWh allowance for the whole month. The calculation applies the rate in effect on each consumption date, including an intra-day split between blocks if necessary. It does not emulate a prepaid meter's purchase calendar.

Each scenario uses the standard residential class by default. With --lifeline the model assumes eligibility when total monthly consumption is at most 30 kWh and uses the exclusive rate for that entire month. The monthly service charge is GHS 10.730886 for standard residential customers or GHS 2.13 for lifeline customers. We model 3% public lighting and 2% national electrification levies on the energy charge. See the [PURC-hosted ECG computation guidance, page 49](https://www.purc.com.gh/attachment/262316-20250114090112.pdf) and [Energy Sector Levies Act 2025, schedule](https://repository.parliament.gh/server/api/core/bitstreams/1b45cd1c-bbab-46aa-bd0b-3d2493f85bb7/content). Each component is rounded once to pesewas, half up. There are no arrears, debt deductions, other account adjustments or additional tax assumptions. All GHS figures are scenario estimates.

The January comparison holds actual simulated usage fixed and recomputes each monthly bill at January prices. The difference shows the effect of the price schedule for that month's usage. Appliance costs allocate only the monthly energy charge by share of whole-home kWh. Unmonitored consumption retains its own share. Fixed charges and levies remain at household level. The allocation is an accounting convention. To estimate savings one would have to reprice the household after changing usage.

## Scope of the evidence

The simulator contains three selected scenarios. The same underlying minute-level loads drive both meter and device records. Agreement demonstrates internal arithmetic consistency. It cannot validate performance against independent observations or establish population-level consumption in Ghana.
