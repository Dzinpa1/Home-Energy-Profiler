"""Run from the project folder with python -m unittest discover -s tests -v."""
from dataclasses import replace
from datetime import date
from decimal import Decimal as D
import io
import unittest
from contextlib import redirect_stdout
import sensor_simulator as sim

JAN = date(2025, 1, 1)
UNIT = 60000

class Tests(unittest.TestCase):
    def test_kettle(self):
        value = sim.record_device("Electric Kettle", [2000]*3 + [0]*12, 0, 15, 15, None)
        self.assertEqual(value[0], 3)
        self.assertEqual(value[4]/UNIT, 0.1)
        self.assertEqual(value[4]/15, 400)

    def test_idle_distinctions(self):
        record = lambda name: sim.record_device(name,[0]*15,0,15,15,None)
        self.assertEqual(record("Refrigerator")[2:5], (0,"Compressor idle",60))
        self.assertEqual(record("TV")[2:5], (15,"Standby",15))
        self.assertEqual(record("Fan")[2:5], (0,"Off",0))

    def test_partial_and_full_outage(self):
        full = sim.record_device("TV", [0]*15,0,15,0,None)
        self.assertEqual(full[:5], (0,0,0,"Supply interrupted",0))
        partial = sim.record_device("TV",[90]*5 + [0]*10,0,15,8,None)
        self.assertEqual(partial[:5],(5,3,3,"Operating",453))

    def test_lifeline_exclusive(self):
        self.assertEqual(sim.price({JAN:30*UNIT},True)[:2],("Lifeline",D("20.29")))
        self.assertEqual(sim.price({JAN:30*UNIT})[0],"Residential")
        self.assertEqual(sim.price({JAN:31*UNIT},True)[:2],("Residential",D("47.51")))

    def test_charges(self):
        self.assertEqual(sim.price({JAN:200*UNIT}),
                         ("Residential",D("306.54"),D("9.20"),D("6.13"),D("10.73"),D("332.60")))
        self.assertEqual(sim.price({date(2025,12,1):200*UNIT})[1],D("364.49"))
        self.assertEqual(sim.price({JAN:300*UNIT})[1],D("459.80"))
        self.assertEqual(sim.price({JAN:301*UNIT})[1],D("461.83"))

    def test_may_split_with_single_monthly_block(self):
        day2,day3=date(2025,5,2),date(2025,5,3)
        expected = sim.money(290*D("1.532683")+10*D("1.758743")+10*D("2.323892"))
        self.assertEqual(sim.price({day3:20*UNIT,day2:290*UNIT})[1],expected)
        self.assertEqual(sim.schedule(date(2025,6,30))[2],"1.758743")
        self.assertEqual(sim.schedule(date(2025,7,1))[2],"1.801867")
        self.assertEqual(sim.schedule(date(2025,10,1))[2],"1.822442")

    def test_scope(self):
        for bad in [sim.Config(months=13),sim.Config(start=date(2025,1,2)),
                    sim.Config(step=7),sim.Config(homes=("GH01","GH01")),sim.Config(start=date(2026,1,1))]:
            with self.assertRaises(ValueError):
                bad.validate()

    def test_resolution_and_noise_invariance(self):
        def sample(config):
            sink=sim.Sink()
            with redirect_stdout(io.StringIO()):
                return sim.generate(config,sink)["homes"]["GH03"]
        base=sim.Config(months=1,homes=("GH03",))
        original=sample(base)
        noisy=sample(replace(base,faults=True))
        hourly=sample(replace(base,step=60))
        self.assertGreater(noisy["flagged_sensor_intervals"],0)
        self.assertEqual(original["flagged_sensor_intervals"],0)
        for key in ("meter_kwh","monitored_kwh","other_kwh","estimated_total_ghs","outage_minutes"):
            self.assertEqual(original[key],hourly[key])
            self.assertEqual(original[key],noisy[key])
        self.assertLessEqual(hourly["peak_interval_kw"], original["peak_interval_kw"])

if __name__ == "__main__":
    unittest.main()
