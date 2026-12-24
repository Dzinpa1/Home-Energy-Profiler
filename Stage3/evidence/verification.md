# Verification record | 14 December 2026

The 2025 simulation dataset and import pipeline were verified from a fresh extraction before running the analytical checks. All 20 core dataset files matched, and all software and data-integrity checks passed with no gaps.

| Test | Observed result | Evidence |
|---|---|---|
| Simulation dataset archive | 3,619,106 bytes, archive CRC passed, exact binary match | SHA-256 below |
| Original tests | All eight passed | [Unit tests](unit.log) |
| Meter and sensor timing, registers, units, ratings, outages and monthly totals | 105,120 meter records and 700,800 channel records passed | [Snapshot](snapshot.log) |
| Recreate the default run in a separate MySQL database | Eight new snapshot files matched the supplied files byte for byte | [Database checks](mysql_retest.log) |
| Original SQL | Six result sets, 0 balance errors across 105,120 intervals | [Database checks](mysql_retest.log) |
| Run Python setup against the earlier single-home schema | Setup stopped before applying DDL. The existing table, test reading and view were preserved | [Database checks](mysql_retest.log) |
| Repeat the setup and import | Same run ID selected without additional readings | [Database checks](mysql_retest.log) |
| Raise an exception during verification of a one-month import, before commit | Transaction rolled back and the previously selected run stayed active | [Database checks](mysql_retest.log) |
| Switch to a one-month scenario containing faults | Invalid observations excluded from validated energy, active views isolated, full default run restored | [Database checks](mysql_retest.log) |
| Generate a separate hourly run | 26,280 meter groups and 175,200 appliance groups matched four quarter-hours each. All 36 monthly estimates and summaries matched | [Interval checks](interval_check.txt) |
| Recalculate billing in a separate Python routine | 36 monthly energy charges, both levies, service charges and totals agreed to the pesewa. The January-rate comparisons also agreed | [Analysis checks](analysis_checks.txt) |
| Compare SQL with Python | A through H returned 3, 6, 144, 20, 3, 36, 23 and 9 rows respectively. All selected fields matched at reporting precision | [SQL comparisons](sql_validation.txt) |

## What was corrected

During development, the initial weekday query returned too many groups on MySQL 5.7. The final query groups on an explicit weekday or weekend calculation for each household. Its six rows match Python results. The correction is in the analytical SQL script (`Stage3/stage3.sql`). All eight data files and all ten analysis tables match byte for byte.

## How to interpret the checks

The archive comparison establishes the saved contents. An intentional application error tested rollback before commit. This does not reproduce the earlier network interruption or test a lost connection after commit. Tests used a local isolated MySQL Community Server 5.7.29 on Linux and Python 3.12. They do not cover a Windows installation, a live utility meter, Power BI Desktop or a published service.

Internal consistency cannot establish how well the simulation matches a real home. In particular, the meter and the device monitors derive from the same model. The report compares outcomes with the Ghanaian study to make differences visible. No raw observations from that study are included.

## Identification

- Verified dataset archive SHA-256: `9f0ecd6358d719cda036a90f131b57db4eba663c0439ae24c584f95e35cbb118`.
- The selected simulation run is 59addeae19a44a550310, seed 42. Timestamps cover 1 January through 31 December 2025.
- Follow the verification commands in [README.md](../../README.md) (`verify_data.py`, `unittest`, and `Stage3/analyse.py`) to reproduce these checks locally.
