"""Independently verify the clean 2025 snapshot or another clean exported run."""
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from itertools import groupby, zip_longest
import json
from pathlib import Path
import sys

def rows(root, name):
    with (root / (name+".csv")).open(encoding="utf8",newline="") as f:
        yield from csv.DictReader(f)

def check(ok, context):
    if not ok:
        raise ValueError(f"Verification failed at {context}")

def verify(root):
    meta=json.loads((root/"summary.json").read_text(encoding="utf8"))
    params=meta["parameters"]
    check(meta["synthetic"] and not params["faults"], "use a clean synthetic snapshot")
    step=params["step"]
    rid=meta["run_id"]
    first=datetime.fromisoformat(params["start"])
    end=datetime.fromisoformat(meta["end_exclusive"])
    specs=defaultdict(dict)
    for row in rows(root,"appliances"):
        specs[row["home_id"]][row["appliance"]]=int(row["max_input_w"])
    totals=defaultdict(int)
    daily=defaultdict(int)
    counts=defaultdict(int)
    peak=defaultdict(int)
    groups=groupby(rows(root,"sensor_readings"),key=lambda r:(r["home_id"],r["recorded_at"]))
    n=m=0
    for meter,group in zip_longest(rows(root,"meter_readings"),groups):
        check(meter is not None and group is not None, "different stream lengths")
        h,t=meter["home_id"],meter["recorded_at"]
        key,subset=group
        check(key==(h,t) and meter["run_id"]==rid,(h,t,"join"))
        check(t==(first+timedelta(minutes=step*counts[h])).isoformat(" "),(h,t,"timestamp"))
        counts[h]+=1
        lost=int(meter["outage_minutes"])
        check(0<=lost<=step and 0<=int(meter["occupied_minutes"])<=step,(h,t,"time bounds"))
        names=set()
        monitored=0
        for r in subset:
            name=r["appliance"]
            check(name not in names and r["run_id"]==rid,(h,t,name,"duplicate or run"))
            names.add(name)
            check(r["quality_flag"]=="OK" and r["energy_wm"]==r["observed_wm"],(h,t,name,"clean"))
            value=int(r["energy_wm"])
            check(0<=int(r["standby_wm"])<=value<=specs[h][name]*(step-lost),(h,t,name,"rating"))
            check(0<=int(r["active_minutes"])<=step-lost and
                  int(r["active_minutes"])+int(r["idle_minutes"])+lost==step,(h,t,name,"minutes"))
            monitored+=value
            n+=1
        check(names==specs[h].keys(),(h,t,"device coverage"))
        energy=int(meter["meter_wm"])
        check(monitored==int(meter["monitored_wm"]) and energy>=monitored and
              energy-monitored==int(meter["other_wm"]),(h,t,"balance"))
        check(lost<step or not energy,(h,t,"outage"))
        totals[h]+=energy
        peak[h]=max(peak[h],energy)
        check(totals[h]==int(meter["cumulative_wm"]),(h,t,"register"))
        daily[h,t[:10]]+=energy
        m+=1
    check(set(counts)==set(params["homes"])==set(specs),"households")
    for h in counts:
        check(counts[h]==(end-first).days*1440//step,h)
        check(round(totals[h]/60000,6)==meta["homes"][h]["meter_kwh"],h)
        check(round(peak[h]/(1000*step),6)==meta["homes"][h]["peak_interval_kw"],h)
    check((n,m)==(meta["rows"]["sensor_readings"],meta["rows"]["meter_readings"]),"record counts")
    rates=list(rows(root,"electricity_tariffs"))
    check(len(rates)==4,"tariff schedules")
    rates.sort(key=lambda r:r["effective_from"])
    bills=set()
    annual=defaultdict(Decimal)
    for b in rows(root,"monthly_bills"):
        h,month=b["home_id"],b["month_start"][:7]
        check((h,month) not in bills and b["run_id"]==rid,"duplicate month")
        bills.add((h,month))
        days=sorted((d,val) for (k,d),val in daily.items() if k==h and d.startswith(month))
        wm=sum(val for d,val in days)
        check(wm==int(b["meter_wm"]) and days,(h,month,"month sum"))
        life=params["lifeline"] and wm<=1800000
        check(b["tariff_class"]==("Lifeline" if life else "Residential"),(h,month,"tariff"))
        def cents(x):
            return x.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
        for baseline in (False,True):
            amount=Decimal(0)
            sofar=0
            for day,qty in days:
                rate=rates[0] if baseline else max((r for r in rates if r["effective_from"]<=day),
                                                    key=lambda r:r["effective_from"])
                over=max(0,qty+sofar-18000000)-max(0,sofar-18000000)
                sofar+=qty
                low=Decimal(rate["lifeline_rate" if life else "standard_rate"])
                amount+=(low*(qty-over)+Decimal(rate["excess_rate"])*over)/60000
            parts=[cents(amount),cents(amount*Decimal("0.03")),cents(amount*Decimal("0.02")),
                   cents(Decimal(rate["lifeline_fee" if life else "residential_fee"]))]
            if baseline:
                check(sum(parts)==Decimal(b["january_rates_total_ghs"]),(h,month,"constant tariff"))
            else:
                check(parts==[Decimal(b[c]) for c in ("energy_ghs","lighting_levy_ghs",
                                                        "electrification_levy_ghs","service_ghs")],(h,month,"charges"))
                check(sum(parts)==Decimal(b["estimated_total_ghs"]),(h,month,"bill"))
                annual[h]+=sum(parts)
    check(len(bills)==params["months"]*len(counts),"billing row count")
    for h in counts:
        check(annual[h]==Decimal(meta["homes"][h]["estimated_total_ghs"]),h)
    print(f"PASS   {n:,} device readings   {m:,} meter readings   {len(bills)} monthly estimates")
    print("Complete monitoring intervals, power bounds, registers, energy balances and tariff arithmetic verified.")

if __name__=="__main__":
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().with_name("snapshot"))
