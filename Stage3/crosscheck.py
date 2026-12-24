"""Read-only MySQL cross-check. Use the full default simulation as the active run."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import csv
import sensor_simulator as sim
loc=Path(__file__).resolve().parent
def read(name):
    with open(loc/'results'/(name+'.csv')) as f:
        return list(csv.DictReader(f))
def mapped(name, keys):
    return {tuple(i[k] for k in keys.split()):i for i in read(name)}
def match(v,w,tol=.000002):
    if v is None: assert w==''
    else: assert abs(float(v)-float(w))<tol, (v,w)
h=mapped('homes','home')
maps=[h,None,mapped('hourly_profile','home day_type hour_start_gmt'),mapped('appliances','home appliance'),h,mapped('monthly','home month'),mapped('peak_contributions','home first_peak_start_gmt load'),mapped('seasonal','home period')]
with sim.connect(False) as conn, conn.cursor() as c:
    print("MySQL",conn.server_info)
    c.execute("SELECT run_id FROM active_run WHERE slot_id=1")
    if c.fetchone()[0]!=sim.Config().run_id:
        raise ValueError("Select the original full-year config first.")
    if not __debug__:
        raise ValueError("Run without the -O option to enable validation.")
    cc=0
    for n,stmt in enumerate((loc/'stage3.sql').read_text().split(';')):
        if not stmt.strip(): continue
        c.execute(stmt)
        if not c.with_rows: continue
        rows=c.fetchall()
        print(chr(65+cc),len(rows),'rows', rows[:1],flush=True)
        assert len(rows)==[3,6,144,20,3,36,23,9][cc]
        for r in rows:
            k=(r[0],)
            if cc in (0,4):
                ref=h[k]
                names=('kwh avg_day_kwh monitored_pct other_kwh peak_15min_kw load_factor_pct outage_hours' if cc==0 else 'estimated_ghs january_rates_ghs rate_effect_ghs')
                for i,f in enumerate(names.split()):match(r[i+1],ref[f],.00006)
            if cc==1:match(r[3],h[k][r[1].lower()+'_avg_kwh'])
            if cc==2:match(r[3],maps[cc][(r[0],r[1],str(r[2]))]['mean_demand_kw'])
            if cc==3:
                ref=maps[cc][r[:2]]
                for i,f in enumerate('kwh share_of_meter_pct standby_kwh allocated_energy_ghs'.split()):match(r[i+2],ref[f],.0051 if i==3 else .000002)
                assert r[-1]==0
            if cc==5:
                ref=maps[cc][(r[0],str(r[1])[:7])]
                for i,f in enumerate('kwh estimated_ghs change_vs_previous_ghs usage_change_at_january_prices_ghs tariff_gap_change_ghs'.split()):match(r[i+2],ref[f])
            if cc==6:match(r[3],maps[cc][(r[0],str(r[1]),r[2])]['kw'])
            if cc==7:match(r[3],maps[cc][r[:2]]['mean_kwh_day'])
        cc+=1
    assert cc==8
    print('PASS. SQL and Python match for the selected checks across eight result sets.')
