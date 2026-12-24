"""Compare the supplied 15-minute run to a separate hourly run, and validate monthly_summary.csv."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

def read(path):
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)

def verify(condition, message):
    if not condition:
        raise ValueError(message)

def check(root, hourly):
    src = root / 'snapshot'
    for t in ['meter_readings','sensor_readings']:
        k = ('meter_wm','monitored_wm','other_wm','outage_minutes','occupied_minutes') if t.startswith("meter") else ('energy_wm','observed_wm','active_minutes','idle_minutes','standby_wm')
        def key(row):
            return (row['home_id'], row['recorded_at'][:13],row.get('appliance'))
        grouped = defaultdict(lambda: [0]*(len(k)+1))
        for row in read(src/(t+'.csv')):
            parts=grouped[key(row)]
            for i,field in enumerate(k):
                parts[i]+=int(row[field])
            parts[-1]+=1
        n=len(grouped)
        for row in read(hourly/(t+'.csv')):
            verify(grouped.pop(key(row))==[int(row[f]) for f in k]+[4], (t,key(row),k))
        verify(not grouped,t)
        print('PASS', t, n, 'hourly groups match sums of four quarters')
    bills = {}
    for row in read(src/'monthly_bills.csv'):
        row.pop("run_id")
        bills[(row["home_id"],row["month_start"])]=row
    unmatched = set(bills)
    verify(len(unmatched)==36, 'Expected 36 monthly bills')
    for row in read(hourly/'monthly_bills.csv'):
        row.pop("run_id")
        key=row["home_id"],row["month_start"]
        verify(key in unmatched and row==bills[key],row)
        unmatched.remove(key)
    verify(not unmatched, "Missing hourly-run bills")
    stats=defaultdict(lambda:[0,0,0,0,''])
    for row in read(src/'meter_readings.csv'):
        key=row['home_id'],row['recorded_at'][:7]+'-01'
        a=stats[key]
        for i,f in enumerate(('monitored_wm','other_wm','outage_minutes')):
            a[i]+=int(row[f])
        if int(row['meter_wm'])>a[3]:
            a[3]=int(row['meter_wm'])
            a[4]=row['recorded_at']
    for row in read(root/'monthly_summary.csv'):
        key=row['home_id'],row['month_start']
        a,b,t,p,s=stats.pop(key)
        r=bills.pop(key)
        verify(a+b==int(r["meter_wm"]),key)
        expect=[(a+b)/60000,a/60000,b/60000,100*a/(a+b),p/15000]
        for i,f in enumerate(('household_kwh','monitored_kwh','unmonitored_kwh','coverage_pct','peak_15min_kw')):
            verify(abs(float(row[f])-expect[i])<= (0.0050001 if i==3 else .00000051), (key, f))
        verify(row['first_peak_gmt']==s and int(row['outage_minutes'])==t, key)
        for f,g in zip(('energy_ghs','public_lighting_ghs','electrification_ghs','service_ghs','estimated_total_ghs','same_usage_at_january_rates_ghs'),
                       ('energy_ghs','lighting_levy_ghs','electrification_levy_ghs','service_ghs','estimated_total_ghs','january_rates_total_ghs')):
            verify(row[f]==r[g],(key,f))
        verify(abs(float(row['tariff_difference_ghs'])-float(r['estimated_total_ghs'])+float(r['january_rates_total_ghs']))<.0001,key)
    verify(not stats and not bills,'Missing monthly results')
    print("PASS All 36 monthly summaries and estimates match.")
if __name__=='__main__':
    check(Path(sys.argv[1]),Path(sys.argv[2]))
