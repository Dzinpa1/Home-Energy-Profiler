"""Repeat the Stage 3 analysis with Python 3.10+ and no external packages.
Run from any directory. Defaults to the bundled Stage 2 snapshot. Writes a NEW folder.
"""
from __future__ import annotations
import argparse
import csv
import json
from collections import defaultdict, Counter
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from itertools import groupby
from pathlib import Path
from statistics import mean, median, quantiles

BASE = Path(__file__).resolve().parent
WM = 60000
CENT = D(".01")
def require(test, msg):
    if not test:
        raise ValueError(msg)
def cents(n):
    return n.quantize(CENT, rounding=ROUND_HALF_UP)
def read(path):
    with path.open(newline="", encoding="utf8") as fp:
        yield from csv.DictReader(fp)
def write(out, name, records, fields=None):
    records=list(records)
    with (out/(name+".csv")).open("w",encoding="utf8",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=fields or list(records[0]),lineterminator="\n")
        w.writeheader()
        for r in records:
            w.writerow({k:round(x,6) if isinstance(x,float) else x for k,x in r.items()})
def weekday(d):
    return "Weekend" if date.fromisoformat(d).weekday()>=5 else "Weekday"
def season(d):
    m=int(d[5:7])
    return "Dry" if m<=4 else "Rainy" if 6<=m<=8 else "Transition"

# Rebuild the bill independently of the simulator. Split daily loads at the
# monthly 300 kWh boundary. All time keys in a bill belong to the same month.
def charge(series, tariffs, life=False, constant=False, may1=False):
    small=life and sum(series.values())<=30*WM
    used=total=D(0)
    for day in sorted(series):
        wm=D(series[day])
        require(wm>=0,day)
        key="2025-01-01" if constant else ("2025-05-03" if may1 and day[:7]=="2025-05" else day)
        plan=max((r for r in tariffs if r["effective_from"]<=key),key=lambda r:r["effective_from"])
        excess=max(D(0),used+wm-300*WM)-max(D(0),used-300*WM)
        low=D(plan["lifeline_rate" if small else "standard_rate"])
        total+=((wm-excess)*low+excess*D(plan["excess_rate"]))/WM
        used+=wm
    # All 2025 fee and levy parameters are constant over the period.
    parts=(cents(total),cents(total*D("0.03")),cents(total*D("0.02")),D("2.13" if small else "10.73"))
    return sum(parts),parts

def main(src,out):
    require(not out.exists(),f"Choose a new output directory. {out} exists.")
    summary=json.loads((src/'summary.json').read_text(encoding="utf8"))
    p=summary["parameters"]
    require(p["start"]=="2025-01-01" and p["months"]==12 and p["step"]==15 and
            not p["faults"] and p['homes']==['GH01','GH02','GH03'],"Expected the clean 2025 three-home 15-minute run.")
    homes=p["homes"]
    rates=list(read(src/'electricity_tariffs.csv'))
    bills={(r["home_id"],r["month_start"][:7]):r for r in read(src/'monthly_bills.csv')}
    specs={(r['home_id'],r["appliance"]):r for r in read(src/'appliances.csv')}
    devices={h:[a for k,a in specs if k==h] for h in homes}
    home_day=defaultdict(Counter)
    other_day=defaultdict(Counter)
    outage=defaultdict(Counter)
    totals=defaultdict(Counter)
    by_day=defaultdict(Counter)
    standby=defaultdict(Counter)
    minutes=defaultdict(Counter)
    hour_wm=defaultdict(Counter)
    hourly=defaultdict(Counter)
    max_wm=Counter()
    timing={}
    month_peak=Counter()
    peak_loads={}
    peak_when={}
    peak_ties=Counter()
    checks=Counter()
    activity_diffs=[]
    idle_wm=defaultdict(Counter)
    people={r['home_id']:int(r['occupants']) for r in read(src/'households.csv')}
    # Stream the sorted CSVs. Each channel is counted once, never added to the main total.
    sensors=groupby(read(src/'sensor_readings.csv'),lambda r:(r['home_id'],r['recorded_at']))
    for row in read(src/'meter_readings.csv'):
        h,t=row['home_id'],row['recorded_at']
        d,hr=t[:10],int(t[11:13])
        month=d[:7]
        wm=int(row['meter_wm'])
        n=int(row['outage_minutes'])
        home_day[h][d]+=wm
        other_day[h][d]+=int(row['other_wm'])
        outage[h][d]+=n
        hour_wm[h][t[:13]]+=wm
        hourly[h,weekday(d)][hr]+=wm
        month_peak[h,month]=max(wm,month_peak[h,month])
        if wm>max_wm[h]:
            max_wm[h]=wm
            peak_when[h]=t
            peak_ties[h]=1
        elif wm==max_wm[h]:
            peak_ties[h]+=1
        key,rows=next(sensors)
        require(key==(h,t),"Mismatched measurement times")
        this={}
        for r in rows:
            a=r['appliance']
            e=int(r['observed_wm'])
            require(a not in this and r['quality_flag']=='OK' and e==int(r['energy_wm']),key)
            this[a]=e
            by_day[h,a][d]+=e
            idle_wm[h,a][d]+=int(r['idle_minutes'])*int(specs[h,a]['idle_w'])
            totals[h][a]+=e
            standby[h,a][d]+=int(r['standby_wm'])
            minutes[h][a]+=int(r['active_minutes'])
            checks['device_intervals']+=1
        require(len(this)==len(devices[h]) and sum(this.values())==int(row['monitored_wm'])
                and sum(this.values())+int(row["other_wm"])==wm,key)
        if t==peak_when[h]:
            peak_loads[h]=dict(this,Other=int(row['other_wm']))
        checks["meter_intervals"]+=1
    require(next(sensors,None) is None and checks['meter_intervals']==105120 and checks['device_intervals']==700800,checks)
    home_rows,apps,months,shapes,day_rows,alerts,peaks,scenarios,seasonal=[],[],[],[],[],[],[],[],[]
    for h in homes:
        days=sorted(home_day[h])
        require(len(days)==365 and len(hour_wm[h])==8760,h)
        total=sum(home_day[h].values())
        non=sum(other_day[h].values())
        winner=totals[h].most_common(1)[0][0]
        standby_day={d:sum(standby[h,a][d] for a in devices[h]) for d in days}
        # Active energy excludes all idle states, including compressor idle.
        leading_active={d:by_day[h,winner][d]-idle_wm[h,winner][d] for d in days}
        allocations=defaultdict(float)
        annual=base=may_diff=D(0)
        scenario_totals=Counter()
        previous=None
        for month in sorted({d[:7] for d in days}):
            selected={d:home_day[h][d] for d in days if d[:7]==month}
            volume=sum(selected.values())
            saved=bills[h,month]
            val,parts=charge(selected,rates,p['lifeline'])
            jan=charge(selected,rates,p['lifeline'],constant=True)[0]
            may=charge(selected,rates,p['lifeline'],may1=True)[0]
            require(val==D(saved['estimated_total_ghs']) and jan==D(saved['january_rates_total_ghs'])
                    and volume==int(saved['meter_wm']), (h,month))
            require(tuple(map(D,[saved[k] for k in ('energy_ghs','lighting_levy_ghs','electrification_levy_ghs','service_ghs')]))==parts,month)
            checks['monthly_bills']+=1
            annual+=val
            base+=jan
            may_diff+=may-val
            for a in devices[h]+['Other']:
                sub=other_day[h] if a=='Other' else by_day[h,a]
                allocations[a]+=sum(sub[d] for d in selected)/volume*float(parts[0])
            changes={}
            for key,series,factor in [('standby',standby_day,D(1)),('leading',leading_active,D('0.10'))]:
                reduced={d:D(x)-factor*series[d] for d,x in selected.items()}
                new=charge(reduced,rates,p['lifeline'])[0]
                require(new<=val,(h,month,key))
                changes[key]=val-new
                scenario_totals[key]+=val-new
            delta=volume_effect=price_effect=None
            if previous:
                delta=val-previous[0]
                volume_effect=jan-previous[1]
                price_effect=delta-volume_effect
            previous=(val,jan)
            months.append(dict(home=h,month=month,kwh=volume/WM,kwh_per_day=volume/WM/len(selected),
                   peak_kw=month_peak[h,month]/15000,estimated_ghs=val,january_rates_ghs=jan,
                   tariff_difference_ghs=val-jan,change_vs_previous_ghs=delta,
                   usage_change_at_january_prices_ghs=volume_effect,tariff_gap_change_ghs=price_effect,
                   leading_10pct_saving_ghs=changes['leading'],standby_ceiling_ghs=changes['standby'],
                   may_first_sensitivity_ghs=may-val))
        require(abs(sum(allocations.values())-sum(float(bills[h,d]['energy_ghs']) for d in sorted({d[:7] for d in days})))<1e-6,h)
        for mode,source,pct in [('leading',leading_active,0.10),('standby',standby_day,1)]:
            scenarios.append(dict(home=h,scenario='10% lower active energy' if mode=='leading' else 'Zero modelled standby',
              target=winner if mode=='leading' else 'All standby',energy_reduction_kwh=sum(source.values())*pct/WM,
              original_ghs=annual,repriced_ghs=annual-scenario_totals[mode],difference_ghs=scenario_totals[mode]))
        available=365*1440-sum(outage[h].values())
        for a,v in totals[h].most_common():
            apps.append(dict(home=h,appliance=a,kwh=v/WM,share_of_meter_pct=100*v/total,
                  active_hours=minutes[h][a]/60,active_pct_of_supplied_time=100*minutes[h][a]/available,
                  standby_kwh=sum(standby[h,a].values())/WM,allocated_energy_ghs=allocations[a],
                  at_peak_kw=peak_loads[h][a]/15000))
        for a,v in sorted(peak_loads[h].items(),key=lambda x:-x[1]):
            peaks.append(dict(home=h,first_peak_start_gmt=peak_when[h],peak_intervals=peak_ties[h],
                    load=a,kw=v/15000,share_pct=100*v/max_wm[h]))
        daymeans={}
        for kind in ('Weekday','Weekend'):
            sub=[d for d in days if weekday(d)==kind]
            daymeans[kind]=mean(home_day[h][d] for d in sub)/WM
            for hour in range(24):
                shapes.append(dict(home=h,day_type=kind,hour_start_gmt=hour,days=len(sub),
                    mean_demand_kw=hourly[h,kind][hour]/(len(sub)*WM)))
        for period in ('Dry','Rainy','Transition'):
            sub=[d for d in days if season(d)==period]
            seasonal.append(dict(home=h,period=period,days=len(sub),mean_kwh_day=mean(home_day[h][d] for d in sub)/WM,
                     ac_kwh_day=mean(by_day[h,'Air Conditioner'][d] for d in sub)/WM,
                     fan_kwh_day=mean(by_day[h,'Fan'][d] for d in sub)/WM))
        # Descriptive upper fence for days of the same season and day type, excluding outages.
        grouped=defaultdict(list)
        for d in days:
            if not outage[h][d]:
                grouped[season(d),weekday(d)].append(home_day[h][d])
        flags=0
        for d in days:
            peers=grouped[season(d),weekday(d)]
            q1,mid,q3=quantiles(peers,n=4,method="inclusive")
            fence=q3+1.5*(q3-q1)
            flagged=not outage[h][d] and home_day[h][d]>fence
            a=max(devices[h],key=lambda name:by_day[h,name][d])
            result=dict(home=h,day=d,day_type=weekday(d),season=season(d),kwh=home_day[h][d]/WM,
                        outage_min=outage[h][d],comparison_days=len(peers),comparison_median_kwh=mid/WM,
                        high_fence_kwh=fence/WM,review='outage excluded' if outage[h][d] else ('high' if flagged else 'within'),
                        top_monitored_device=a,top_kwh=by_day[h,a][d]/WM)
            day_rows.append(result)
            if flagged:
                comparison=[x for x in days if not outage[h][x] and season(x)==season(d) and weekday(x)==weekday(d)]
                for name in devices[h]+['Other']:
                    series=other_day[h] if name=='Other' else by_day[h,name]
                    typical=median(series[x] for x in comparison)
                    activity_diffs.append(dict(home=h,day=d,load=name,kwh=series[d]/WM,
                                               peer_median_kwh=typical/WM,above_median_kwh=(series[d]-typical)/WM))
                alerts.append(result)
                flags+=1
        onehour=max(hour_wm[h].values())/WM
        peak=max_wm[h]/15000
        home_rows.append(dict(home=h,occupants=people[h],kwh=total/WM,avg_day_kwh=total/WM/365,
                   estimated_ghs=annual,january_rates_ghs=base,rate_effect_ghs=annual-base,
                   may_first_change_ghs=may_diff,peak_15min_kw=peak,first_peak_gmt=peak_when[h],
                   peak_hour_kw=onehour,peak_reduction_from_averaging_pct=100*(1-onehour/peak),
                   load_factor_pct=100*total/WM/(8760*peak),monitored_pct=100*(1-non/total),
                   other_kwh=non/WM,other_allocated_energy_ghs=allocations['Other'],
                   standby_kwh=sum(standby_day.values())/WM,outage_hours=sum(outage[h].values())/60,
                   weekday_avg_kwh=daymeans['Weekday'],weekend_avg_kwh=daymeans['Weekend'],
                   weekend_change_pct=100*(daymeans['Weekend']/daymeans['Weekday']-1),high_days=flags))
    require(len(apps)==20 and len(months)==36 and len(day_rows)==1095 and len(peaks)==23,'Unexpected dimensions')
    out.mkdir(parents=True)
    for label,records in [('homes',home_rows),('appliances',apps),('monthly',months),('hourly_profile',shapes),
                          ('daily',day_rows),('peak_contributions',peaks),('scenarios',scenarios),('seasonal',seasonal)]:
        write(out,label,records)
    write(out,'review_days',alerts,list(day_rows[0]))
    write(out,'review_loads',activity_diffs,'home day load kwh peer_median_kwh above_median_kwh'.split())
    print(f"PASS  {checks['meter_intervals']:,} household intervals, {checks['device_intervals']:,} appliance readings, {checks['monthly_bills']} repriced months.")
    print(f"Three homes, {len(day_rows)} days, {len(alerts)} high days to review. Estimates for synthetic households only.")

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot',type=Path,default=BASE.parent/'snapshot')
    p.add_argument('--out',type=Path,default=BASE/'my_results')
    a=p.parse_args()
    main(a.snapshot,a.out)
