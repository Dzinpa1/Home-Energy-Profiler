"""Home Energy Profiler • Synthetic electricity monitoring in Tema, Ghana.

Default: python sensor_simulator.py  (direct MySQL import)
Preview: python sensor_simulator.py --csv-only --out preview
Hours and dates are local to Africa/Accra (GMT). Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import sys
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from tempfile import TemporaryDirectory

VERSION = "5.1"
START_DATE = date(2025, 1, 1)
MONTHS = 12
INTERVAL_MINUTES = 15
RANDOM_SEED = 42
DATABASE = "home_energy"
HERE = Path(__file__).resolve().parent

# Each tuple holds occupants, LED count, and monitored channels. One channel
# measures the entire lighting group. Other appliances are individual devices.
BASE = ("TV", "Fan", "LED Lighting", "Iron")
PLUS = BASE + ("Refrigerator", "Electric Kettle", "Washing Machine")
HOMES = {
    "GH01": (2, 4, BASE),
    "GH02": (4, 6, PLUS),
    "GH03": (5, 8, PLUS + ("Air Conditioner", "Water Heater")),
}
# Model-specific input power in W, not Ghanaian averages. LED rating per lamp.
# name: (category, running maximum, idle W, idle state)
SPECS = {
    "TV": ("Entertainment", 90, 1, "Standby"),
    "Fan": ("Cooling", 70, 0, "Off"),
    "LED Lighting": ("Lighting", 9, 0, "Off"),
    "Iron": ("Laundry", 1400, 0, "Off"),
    "Refrigerator": ("Refrigeration", 150, 4, "Compressor idle"),
    "Electric Kettle": ("Cooking", 2000, 0, "Off"),
    "Washing Machine": ("Laundry", 1500, 0, "Off"),
    "Air Conditioner": ("Cooling", 1450, 2, "Standby"),
    "Water Heater": ("Water heating", 2000, 0, "Off"),
}
# Monthly cooling propensity is a simulation assumption.
COOLING = (0.79, 0.91, 1.00, 0.97, 0.85, 0.62, 0.48, 0.44, 0.53, 0.73, 0.84, 0.83)
# Effective date, exclusive lifeline, first 300, excess, lifeline fee,
# other residential fee, public lighting and electrification levy factors. GHS.
TARIFFS = [
    ("2024-10-01", "0.676495", "1.532683", "2.025190", "2.13", "10.730886", "0.03", "0.02"),
    ("2025-05-03", "0.776274", "1.758743", "2.323892", "2.13", "10.730886", "0.03", "0.02"),
    ("2025-07-01", "0.795308", "1.801867", "2.380873", "2.13", "10.730886", "0.03", "0.02"),
    ("2025-10-01", "0.804389", "1.822442", "2.408059", "2.13", "10.730886", "0.03", "0.02"),
]
WM_PER_KWH = 60000  # Keep energy exact as integer watt-minutes throughout.


def rng_for(seed, *keys):
    """Separate random streams prevent occupancy, outages and sensor tests interacting."""
    return random.Random("|".join(map(str, (seed,) + keys)))


def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def schedule(day):
    return next(row for row in reversed(TARIFFS) if row[0] <= day.isoformat())


def price(daily_wm, eligible=False, fixed_schedule=None):
    """Price one calendar month by day, retaining one 300 kWh block across May 3."""
    if not daily_wm or len({(d.year, d.month) for d in daily_wm}) != 1:
        raise ValueError("Expected one month of daily energies")
    total = sum(daily_wm.values())
    if min(daily_wm.values()) < 0:
        raise ValueError("Negative load")
    lifeline = eligible and total <= 30 * WM_PER_KWH
    remaining = 300 * WM_PER_KWH
    energy = lighting = electrification = D(0)
    for day, wm in sorted(daily_wm.items()):
        row = fixed_schedule or schedule(day)
        life, first, extra, fee_life, fee, light, scheme = map(D, row[1:])
        low = min(remaining, wm)
        remaining -= low
        charge = (wm * life if lifeline else low * first + (wm - low) * extra) / WM_PER_KWH
        energy += charge
        lighting += charge * light
        electrification += charge * scheme
    # Both monthly fees are constant across all 2025 schedules. Round once per component.
    parts = tuple(map(money, (energy, lighting, electrification, fee_life if lifeline else fee)))
    return ("Lifeline" if lifeline else "Residential", *parts, sum(parts))


def month_start(start, offset):
    return date(start.year + (start.month - 1 + offset) // 12,
                (start.month - 1 + offset) % 12 + 1, 1)


@dataclass(frozen=True)
class Config:
    start: date = START_DATE
    months: int = MONTHS
    step: int = INTERVAL_MINUTES
    seed: int = RANDOM_SEED
    homes: tuple = tuple(HOMES)
    outages: bool = True
    lifeline: bool = False
    faults: bool = False

    @property
    def end(self):
        return month_start(self.start, self.months)

    def validate(self):
        if self.start.year != 2025 or self.start.day != 1 or not 1 <= self.months <= 13-self.start.month:
            raise ValueError("Select complete months within 2025, the year with verified tariffs.")
        if self.step not in (1, 5, 10, 15, 30, 60):
            raise ValueError("Interval must be 1, 5, 10, 15, 30 or 60 minutes.")
        if not self.homes or len(set(self.homes)) != len(self.homes) or not set(self.homes) <= HOMES.keys():
            raise ValueError("Select distinct valid household IDs.")
        if not -(2**63) <= self.seed < 2**63:
            raise ValueError("Seed must fit a signed 64-bit integer.")

    @property
    def run_id(self):
        # The fingerprint also changes when simulation code or model parameters change.
        content = Path(__file__).read_text(encoding="utf8") + json.dumps(vars(self), default=str, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()[:20]


def supply_plan(seed, home, enabled):
    """Index outages by day of 2025. No backup supply. At most one event per day."""
    plan = {}
    if enabled:
        r = rng_for(seed, home, "supply")
        for offset in range(365):
            if r.random() < 12.2 / 365:
                duration = r.randint(25, 186)
                first = r.randint(0, 1440 - duration)
                plan[date(2025, 1, 1) + timedelta(days=offset)] = (first, duration)
    return plan


def activity_plan(day, home, seed):
    """Return 1,440 minute values per device. Zero means no active load.
    Standby and idle wattage are applied later, only while supply is available.
    """
    people, lamps, devices = HOMES[home]
    r = rng_for(seed, home, day, "routine")
    weekday = day.weekday()
    weekend = weekday >= 5
    warm = max(0.2, min(1, COOLING[day.month-1] + r.uniform(-0.09, 0.09)))
    wake = r.randint(310, 377) + (81 if weekend else 0)
    leave = wake + r.randint(82, 133)
    back = r.randint(975, 1125)
    bed = r.randint(1290, 1380) + (35 if weekend else 0)
    away = r.random() < (0.15 if weekend else 0.88 - 0.06 * people)
    present = [1] * 1440
    if away:
        present[leave:back] = [0] * (back - leave)
    use = {name: [0] * 1440 for name in devices}

    def session(name, first, duration, watts, unattended=False, cycle=0, on=0):
        if name not in use:
            return
        for m in range(max(0, first), min(first + duration, 1440)):
            if (unattended or present[m]) and (not cycle or (m-first) % cycle < on):
                use[name][m] = watts

    if r.random() < 0.95:
        session("TV", max(back if away else 0, r.randint(1030, 1150)), r.randint(95, 275), 90)
    if not away and r.random() < (0.74 if weekend else 0.36):
        session("TV", r.randint(520, 790), r.randint(40, 170), 90)
    if r.random() < (0.36 if weekend else 0.25):
        session("Iron", wake + r.randint(8, 45), r.randint(8, 35), 1400, cycle=5, on=3)
    if r.random() < 0.83:
        session("Electric Kettle", wake + r.randint(5, 55), r.randint(2, 6), 2000)
    if r.random() < 0.49:
        session("Electric Kettle", max(back, 1080) + r.randint(0, 105), r.randint(2, 5), 2000)
    if r.random() < (0.82 if weekday == 5 else 0.24 if weekday == 6 else 0.12):
        start = r.randint(425, 550) if not away else max(wake, leave - 10)
        # Heat, wash, rinse, spin. Each stage has its own input power.
        for duration, load in [(7, 1500), (r.randint(22, 36), 280), (12, 100), (8, 500)]:
            session("Washing Machine", start, duration, load, unattended=True)
            start += duration
    if r.random() < 0.88 - 0.22 * warm:
        session("Water Heater", wake, r.randint(15, 39), 2000, cycle=12, on=10)
    if r.random() < 0.31:
        session("Water Heater", max(back, 1080) + r.randint(5, 110), r.randint(9, 23), 2000)
    # Use the same random stream across midnight for a given night's cooling session.
    for shift in (-1, 0):
        evening = day + timedelta(days=shift)
        night = rng_for(seed, home, evening, "night cooling")
        hot = COOLING[evening.month-1]
        start = night.randint(1120, 1270) + shift * 1440
        if night.random() < 0.98 * hot:
            session("Air Conditioner", start, night.randint(280, 400) + round(210*hot),
                    night.randint(1050, 1450), cycle=25, on=round(14+8*hot))
        if night.random() < 0.75 + 0.23 * hot:
            session("Fan", start - 84, night.randint(540, 665), night.choice((42, 55, 70)))
    if not away and r.random() < warm:
        session("Fan", r.randint(560, 730), r.randint(130, 420), r.choice((42, 55, 70)))
        if r.random() < 0.35 * warm:
            session("Air Conditioner", 780, r.randint(35, 115), 1250, cycle=25, on=19)
    if "Air Conditioner" in use:
        for m, value in enumerate(use["Air Conditioner"]):
            if value:
                use["Fan"][m] = 0
    if "Refrigerator" in use:
        # Continuous compressor cycles with a stable phase on either side of midnight.
        for shift in (-1, 0):
            d = day + timedelta(days=shift)
            fr = rng_for(seed, home, d, "fridge")
            for start in range(0, 1440, 60):
                session("Refrigerator", start + 1440*shift + fr.randint(0, 38),
                        fr.randint(13, 22) + round(11*COOLING[d.month-1]), 150, unattended=True)
    for first in range(0, 1440, 15):
        if wake <= first < 398 or 1080 <= first < bed:
            session("LED Lighting", first, 15, 9 * r.randint(max(1, lamps//2), lamps))
    # Separately simulated, unmetered devices such as chargers and small electronics.
    other = [8 + 2*people] * 1440
    for _ in range(people + 1):
        first = r.choice([wake, back, 1110]) + r.randint(0, 50)
        watts = r.randint(12, 60)
        for m in range(first, min(1440, first+r.randint(20, 146))):
            other[m] += watts * present[m]
    return present, use, other


# Headers also drive the parameterised MySQL writer. Times refer to interval starts.
COLUMNS = {
    "simulation_runs": "run_id version_tag first_day end_exclusive interval_minutes random_seed household_list outages_enabled lifeline_enabled faults_enabled",
    "households": "run_id home_id occupants location_label timezone_name",
    "appliances": "run_id home_id appliance category device_count max_input_w idle_w idle_state",
    "electricity_tariffs": "run_id effective_from lifeline_rate standard_rate excess_rate lifeline_fee residential_fee lighting_fraction electrification_fraction",
    "meter_readings": "run_id home_id recorded_at interval_minutes occupied_minutes outage_minutes meter_wm monitored_wm other_wm cumulative_wm",
    "sensor_readings": "run_id home_id recorded_at appliance active_minutes idle_minutes standby_wm operating_state energy_wm observed_wm quality_flag",
    "monthly_bills": "run_id home_id month_start meter_wm tariff_class energy_ghs lighting_levy_ghs electrification_levy_ghs service_ghs estimated_total_ghs january_rates_total_ghs",
}
COLUMNS = {name: cols.split() for name, cols in COLUMNS.items()}


def state_of(name, active, idle):
    if not active and not idle:
        return "Supply interrupted"
    if active:
        return "Operating"
    return SPECS[name][3]


def record_device(name, values, first, end, available, fault_stream):
    active = sum(map(bool, values[first:end]))
    idle = available - active
    idle_wm = idle * SPECS[name][2]
    standby = idle_wm if SPECS[name][3] == "Standby" else 0
    energy = sum(values[first:end]) + idle_wm
    observed, flag = energy, "OK"
    if fault_stream and available:
        p = fault_stream.random()
        if p < 0.002:
            observed, flag = None, "Missing"
        elif p < 0.003:
            observed, flag = -15, "Negative"
    return active, idle, standby, state_of(name, active, idle), energy, observed, flag


def generate(cfg, sink):
    cfg.validate()
    run = cfg.run_id
    step = cfg.step
    sink.add("simulation_runs", (run, VERSION, str(cfg.start), str(cfg.end), step, cfg.seed,
                                 ",".join(cfg.homes), int(cfg.outages), int(cfg.lifeline), int(cfg.faults)))
    for row in TARIFFS:
        sink.add("electricity_tariffs", (run, *row))
    summary = {}
    for home in cfg.homes:
        people, lamps, devices = HOMES[home]
        sink.add("households", (run, home, people, "Tema, Ghana (synthetic)", "Africa/Accra"))
        for name in devices:
            category, rating, idle, state = SPECS[name]
            count = lamps if name == "LED Lighting" else 1
            sink.add("appliances", (run, home, name, category, count, rating*count, idle, state))
        outages = supply_plan(cfg.seed, home, cfg.outages)
        faults = rng_for(cfg.seed, home, "quality", step) if cfg.faults else None
        cumulative = total_other = outages_min = outage_count = bad = peak = 0
        total_cost = D(0)
        peak_start = ""
        for month in range(cfg.months):
            begin = month_start(cfg.start, month)
            days = (month_start(begin, 1) - begin).days
            daily = {}
            for i in range(days):
                day = begin + timedelta(days=i)
                present, use, other = activity_plan(day, home, cfg.seed)
                lost = [0] * 1440
                if day in outages:
                    start, duration = outages[day]
                    lost[start:start+duration] = [1] * duration
                    outages_min += duration
                    outage_count += 1
                    for arr in [*use.values(), other]:
                        arr[start:start+duration] = [0] * duration
                daily[day] = 0
                for first in range(0, 1440, step):
                    end = first + step
                    stamp = f"{day} {first//60:02d}:{first%60:02d}:00"
                    down = sum(lost[first:end])
                    extra = sum(other[first:end])
                    monitored = 0
                    records = []
                    for key, arr in use.items():
                        reading = record_device(key, arr, first, end, step-down, faults)
                        if reading[1] < 0 or not 0 <= reading[2] <= reading[4]:
                            raise ArithmeticError(f"Invalid operating minutes or energy at {stamp}")
                        monitored += reading[4]
                        bad += int(reading[-1] != "OK")
                        records.append((run, home, stamp, key, *reading))
                    wm = monitored + extra
                    if down == step and wm:
                        raise ArithmeticError("Nonzero load during full outage")
                    cumulative += wm
                    daily[day] += wm
                    total_other += extra
                    if wm > peak:
                        peak, peak_start = wm, stamp
                    sink.add("meter_readings", (run, home, stamp, step, sum(present[first:end]),
                                                down, wm, monitored, extra, cumulative))
                    for record in records:
                        sink.add("sensor_readings", record)
            bill = price(daily, cfg.lifeline)
            baseline = price(daily, cfg.lifeline, TARIFFS[0])[-1]
            total_cost += bill[-1]
            sink.add("monthly_bills", (run, home, str(begin), sum(daily.values()), *bill, baseline))
        summary[home] = {
            "meter_kwh": round(cumulative / WM_PER_KWH, 6),
            "monitored_kwh": round((cumulative-total_other) / WM_PER_KWH, 6),
            "other_kwh": round(total_other / WM_PER_KWH, 6),
            "coverage_percent": round(100 * (1-total_other/cumulative), 3) if cumulative else None,
            "peak_interval_kw": round(peak / (1000*step), 6), "first_peak_gmt": peak_start,
            "outage_events": outage_count, "outage_minutes": outages_min,
            "flagged_sensor_intervals": bad, "estimated_total_ghs": str(total_cost),
        }
        print(f"{home}    {cumulative/60000:,.2f} kWh    GHS {total_cost:,.2f}", flush=True)
    intervals = (cfg.end-cfg.start).days * 1440 // step
    expected = {"meter_readings": intervals*len(cfg.homes),
                "sensor_readings": intervals*sum(len(HOMES[h][2]) for h in cfg.homes),
                "monthly_bills": cfg.months*len(cfg.homes)}
    for table, size in expected.items():
        if sink.counts[table] != size:
            raise ArithmeticError(f"{table} row count mismatch")
    return dict(run_id=run, version=VERSION, synthetic=True, timezone="Africa/Accra",
                end_exclusive=str(cfg.end), parameters=vars(cfg), homes=summary, rows=dict(sink.counts))


def connect(setup):
    import mysql.connector
    from dotenv import load_dotenv
    load_dotenv(HERE / ".env")
    # Match the database name used by the original project and the SQL scripts.
    opts = dict(host=os.getenv("DB_HOST") or "127.0.0.1",
                port=int(os.getenv("DB_PORT") or "3306"), user=os.getenv("DB_USER") or "root",
                password=os.getenv("DB_PASSWORD", ""), connection_timeout=20, autocommit=False)
    if not setup:
        opts["database"] = DATABASE
    conn = mysql.connector.connect(**opts)
    if setup:
        try:
            with conn.cursor() as cur:
                # The original single-home project used the same table name with different fields.
                # Check before executing any DDL, which can commit immediately in MySQL.
                cur.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                            "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='sensor_readings'", (DATABASE,))
                previous = {row[0].lower() for row in cur.fetchall()}
                if previous and not previous.issuperset(COLUMNS["sensor_readings"]):
                    raise RuntimeError(
                        "Setup stopped. home_energy.sensor_readings has an older or incompatible layout. "
                        "No changes were made. Keep a backup and use a clean home_energy database "
                        "or a separate MySQL instance. See README.md.")
                sql = (HERE/"schema.sql").read_text(encoding="utf8")
                for statement in sql.split(";"):
                    if statement.strip():
                        cur.execute(statement)
            conn.commit()
        except Exception:
            conn.close()
            raise
    return conn


class Sink:
    """One pass writes MySQL directly, with CSV export only on request."""
    def __init__(self, cur=None, folder=None):
        self.cur, self.folder = cur, folder
        self.files = ExitStack()
        self.writers, self.inserts, self.batches = {}, {}, {}
        self.counts = Counter()
        for table, fields in COLUMNS.items():
            if folder:
                fp = self.files.enter_context((folder/f"{table}.csv").open("w", encoding="utf8", newline=""))
                self.writers[table] = csv.writer(fp, lineterminator="\n")
                self.writers[table].writerow(fields)
            cols = ",".join(f"`{c}`" for c in fields)
            params = ",".join(["%s"] * len(fields))
            self.inserts[table] = f"INSERT INTO `{table}` ({cols}) VALUES ({params})"
            self.batches[table] = []

    def add(self, table, row):
        self.counts[table] += 1
        if self.folder:
            self.writers[table].writerow(row)
        if self.cur:
            if table in ("sensor_readings","meter_readings"):
                self.batches[table].append(row)
                if len(self.batches[table]) >= 1500:
                    self.flush(table)
            else:
                self.cur.execute(self.inserts[table], row)

    def flush(self, table):
        batch = self.batches[table]
        if batch:
            self.cur.executemany(self.inserts[table], batch)
            batch.clear()


def select_run(cur, run_id):
    cur.execute("INSERT INTO active_run (slot_id,run_id) VALUES (1,%s) "
                "ON DUPLICATE KEY UPDATE run_id=%s", (run_id, run_id))


def verify_database(cur, cfg, counts):
    for name, count in counts.items():
        cur.execute(f"SELECT COUNT(*) FROM `{name}` WHERE run_id=%s", (cfg.run_id,))
        if cur.fetchone()[0] != count:
            raise RuntimeError(f"{name} count mismatch. Transaction cancelled.")
    cur.execute("SELECT COUNT(*) FROM vw_balance_checks WHERE is_balanced=0")
    if cur.fetchone()[0]:
        raise ArithmeticError("Energy balance failed. Transaction cancelled.")


def run(cfg, out=None, csv_only=False, setup=False):
    cfg.validate()
    metadata = None
    with ExitStack() as resources:
        conn = cur = None
        duplicate = False
        if not csv_only:
            conn = connect(setup)
            resources.callback(conn.close)
            cur = resources.enter_context(conn.cursor())
            cur.execute("SELECT GET_LOCK('home_energy_load', 15)")
            if cur.fetchone() != (1,):
                raise RuntimeError("A concurrent import is still running. Please retry shortly.")
            cur.execute("SELECT run_id FROM simulation_runs WHERE run_id=%s", (cfg.run_id,))
            duplicate = bool(cur.fetchone())
        temp = None
        if out:
            out = Path(out).resolve()
            if out.exists():
                raise FileExistsError(f"Choose a new output folder. {out} already exists.")
            out.parent.mkdir(parents=True, exist_ok=True)
            temp = Path(resources.enter_context(TemporaryDirectory(dir=out.parent)))
        try:
            if not duplicate or out:
                sink = Sink(None if duplicate else cur, temp)
                with sink.files:
                    metadata = generate(cfg, sink)
                    for name in sink.batches:
                        sink.flush(name)
                if temp:
                    (temp/"summary.json").write_text(json.dumps(metadata, default=str, indent=2)+"\n",
                                                     encoding="utf8")
            if cur:
                select_run(cur, cfg.run_id)
                if duplicate:
                    # Existing runs are immutable. Check counts before reactivating one.
                    cur.execute("SELECT row_counts FROM simulation_runs WHERE run_id=%s", (cfg.run_id,))
                    counts = json.loads(cur.fetchone()[0])
                else:
                    counts = metadata["rows"]
                    cur.execute("UPDATE simulation_runs SET row_counts=%s WHERE run_id=%s",
                                (json.dumps(counts), cfg.run_id))
                verify_database(cur, cfg, counts)
                conn.commit()
                print(("Existing run selected, no new rows" if duplicate else "Import committed")
                      + f" in {DATABASE}. Run {cfg.run_id}.")
            if temp:
                temp.rename(out)
                print(f"CSV snapshot saved in {out}")
        except BaseException:
            if conn:
                conn.rollback()
            raise
    if metadata:
        print(f"{metadata['rows']['sensor_readings']:,} appliance and "
              f"{metadata['rows']['meter_readings']:,} household readings.")
    return metadata


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--start", type=date.fromisoformat, default=START_DATE)
    p.add_argument("--months", type=int, default=MONTHS)
    p.add_argument("--interval", type=int, default=INTERVAL_MINUTES)
    p.add_argument("--seed", type=int, default=RANDOM_SEED)
    p.add_argument("--homes", nargs="+", choices=HOMES, default=list(HOMES))
    p.add_argument("--no-outages", action="store_true")
    p.add_argument("--lifeline", action="store_true", help="Assume eligibility in months up to 30 kWh")
    p.add_argument("--faults", action="store_true", help="Optional observation errors for QA only")
    p.add_argument("--out", type=Path, help="Optional new folder for a CSV snapshot")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--csv-only", action="store_true", help="Preview without MySQL or extra packages")
    mode.add_argument("--setup", action="store_true", help="Create/update dedicated schema before importing")
    args = p.parse_args()
    cfg = Config(args.start, args.months, args.interval, args.seed, tuple(sorted(args.homes)),
                 not args.no_outages, args.lifeline, args.faults)
    if args.csv_only and args.out is None:
        args.out = Path("ghana_preview_" + cfg.run_id)
    try:
        run(cfg, args.out, args.csv_only, args.setup)
    except ImportError as exc:
        p.exit(1, f"{exc}. Run python -m pip install -r requirements.txt or use --csv-only.\n")
    except Exception as exc:
        if getattr(exc, "errno", None) in (1049, 1146):
            p.exit(1, f"{exc}\nUse --setup on the first run or execute schema.sql in Workbench.\n")
        p.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
