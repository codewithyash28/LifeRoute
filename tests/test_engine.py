import copy
import json
import random
import unittest
from decimal import Decimal as D
from pathlib import Path
from pydantic import ValidationError
from backend.models import Plan
from backend.engine import simulate
from backend.fx import RATES, usd, display

def simple(**kw):
    data={"start_month":"2027-01","duration_months":3,"input_currency":"USD","display_currency":"USD",
          "initial_savings":"200","monthly":{"monthly_support":"100","hourly_wage":"12","weekly_work_hours":"5",
          "weekly_study_hours":"30","monthly_living_cost":"250","scholarship_percent":"50"},
          "tuition_schedule":[{"month":1,"amount":"600"},{"month":3,"amount":"600"}]}
    data.update(kw)
    return data

def run(data): return simulate(Plan.model_validate(data))
def rows(data): return run(data)["baseline"]["timeline"]

class EngineTests(unittest.TestCase):
    def test_independent_hand_calculation(self):
        # wages = 12 * 5 * 52/12 = 260; income 360; living 250.
        # Month 1 tuition 300, net -190, starts 200 => 10.
        # Month 2 net +110 => 120; month 3 net -190 => -70.
        out=run(simple())["baseline"]
        self.assertEqual([r["usd"]["closing_balance"] for r in out["timeline"]],["10.00","120.00","-70.00"])
        self.assertEqual(out["first_deficit_month"],3)
        self.assertEqual(out["first_deficit_label"],"2027-03")
        self.assertEqual(out["summary"]["usd"]["funding_gap"],"70.00")
        self.assertEqual(out["summary"]["usd"]["total_income"],"1080.00")
        self.assertEqual(out["summary"]["usd"]["total_expenses"],"1350.00")
    def test_scholarship_loss_and_independent_fix(self):
        data=simple(scenarios=[{"name":"loss","changes":[{"from_month":2,"lose_scholarship":True}]},
          {"name":"extra work","changes":[{"from_month":2,"weekly_work_hours":"10"}]}])
        before=copy.deepcopy(data)
        out=run(data)
        self.assertEqual(data,before)
        self.assertEqual(out,run(data))
        self.assertEqual(out["scenarios"][0]["summary"]["usd"]["final_balance"],"-370.00")
        self.assertEqual(out["scenarios"][1]["summary"]["usd"]["final_balance"],"450.00")
        self.assertEqual(out["scenarios"][1]["timeline"][2]["usd"]["tuition_discount"],"300.00")
        self.assertEqual(out["baseline"]["summary"]["usd"]["final_balance"],"-70.00")
    def test_zero_not_deficit(self):
        p=simple(initial_savings="190",duration_months=1,tuition_schedule=[{"month":1,"amount":"600"}])
        out=run(p)["baseline"]; self.assertTrue(out["financially_viable"])
        self.assertEqual(out["timeline"][0]["usd"]["closing_balance"],"0.00")
    def test_first_deficit_recovered_later_remains(self):
        p=simple(initial_savings="0",baseline_changes=[{"from_month":2,"monthly_support":"1000"}])
        out=run(p)["baseline"]; self.assertFalse(out["financially_viable"])
        self.assertEqual(out["first_deficit_month"],1)
        self.assertGreater(D(out["summary"]["usd"]["final_balance"]),0)
    def test_time_limits(self):
        out=run(simple(scenarios=[{"name":"overwork","changes":[{"from_month":2,"weekly_work_hours":"50"}]}]))["scenarios"][0]
        self.assertEqual(out["first_time_issue_month"],2)
        self.assertEqual(out["timeline"][1]["weekly_hours"]["work_excess"],"30")
        self.assertEqual(out["timeline"][1]["weekly_hours"]["total_excess"],"20")
        self.assertFalse(out["time_viable"])
        self.assertFalse(out["feasible"])
    def test_payment_plan_preserves_principal(self):
        p=simple(scenarios=[{"name":"split","payment_plan":[{"month":i,"amount":"400"} for i in range(1,4)]}])
        out=run(p); self.assertEqual(out["baseline"]["summary"]["usd"]["gross_tuition"],out["scenarios"][0]["summary"]["usd"]["gross_tuition"])
        self.assertEqual(out["baseline"]["summary"]["usd"]["final_balance"],out["scenarios"][0]["summary"]["usd"]["final_balance"])
    def test_duplicate_due_same_month(self):
        p=simple(tuition_schedule=[{"month":1,"amount":"300"},{"month":1,"amount":"300"}])
        self.assertEqual(rows(p)[0]["usd"]["gross_tuition"],"600.00")
    def test_temporary_change_stops(self):
        p=simple(baseline_changes=[{"from_month":2,"through_month":2,"monthly_support":"200"}])
        self.assertEqual([r["usd"]["support"] for r in rows(p)],["100.00","200.00","100.00"])
    def test_later_patch_precedence(self):
        p=simple(baseline_changes=[{"from_month":1,"monthly_support":"200"},{"from_month":2,"monthly_support":"300"}])
        self.assertEqual([r["usd"]["support"] for r in rows(p)],["200.00","300.00","300.00"])
    def test_loss_removes_cash_grant(self):
        p=simple(monthly={"monthly_grant":"20","scholarship_percent":"100"},scenarios=[{"name":"loss","changes":[{"from_month":2,"lose_scholarship":True}]}])
        out=run(p)["scenarios"][0]
        self.assertEqual(out["timeline"][0]["usd"]["cash_grant"],"20.00")
        self.assertEqual(out["timeline"][1]["usd"]["cash_grant"],"0.00")
        self.assertEqual(out["timeline"][2]["usd"]["net_tuition"],"600.00")
    def test_calendar_rollover(self):
        self.assertEqual([r["label"] for r in rows(simple(start_month="2027-11"))],["2027-11","2027-12","2028-01"])
    def test_display_does_not_change_usd(self):
        a=run(simple())["baseline"]
        for currency in RATES:
            b=run(simple(display_currency=currency))["baseline"]
            self.assertEqual(a["summary"]["usd"],b["summary"]["usd"])
            self.assertEqual(a["first_deficit_month"],b["first_deficit_month"])
    def test_all_currencies_rates(self):
        self.assertEqual(set(RATES),{"AED","USD","EUR","JPY","GBP","CNY","CHF","AUD","CAD","HKD","SGD","INR"})
        self.assertEqual(usd(D("367.25"),"AED"),D("100.00"))
        self.assertEqual(display(D("100"),"AED"),"367.25")
        self.assertEqual(usd(D("100"),"USD"),D("100.00"))
        for currency in RATES:
            self.assertGreater(usd(D("1000"),currency),0)
            self.assertIsInstance(run(simple(input_currency=currency))["baseline"]["timeline"],list)
        self.assertAlmostEqual(float(RATES["JPY"]),173.21/1.0695,places=10)
    def test_exact_half_cent_wage_rounds_up(self):
        p=simple(monthly={"hourly_wage":"0.01","weekly_work_hours":"1.5"},tuition_schedule=[])
        self.assertEqual(rows(p)[0]["usd"]["work_income"],"0.07")
        self.assertEqual(display(D("-0.01"),"USD"),"-0.01")
    def test_empty_plan(self):
        p=simple(initial_savings="0",monthly={},tuition_schedule=[])
        self.assertTrue(run(p)["baseline"]["feasible"])
    def test_random_cashflow_invariants(self):
        rng=random.Random(713)
        for _ in range(100):
            data=simple(initial_savings=str(rng.randrange(2000)),duration_months=12,
                monthly={"monthly_support":str(rng.randrange(1000)),"hourly_wage":str(rng.randrange(40)),
                "weekly_work_hours":str(rng.randrange(25)),"weekly_study_hours":str(rng.randrange(45)),
                "monthly_living_cost":str(rng.randrange(800)),"scholarship_percent":str(rng.randrange(101))},
                tuition_schedule=[{"month":i,"amount":str(rng.randrange(600))} for i in (1,5,9)])
            out=run(data)["baseline"]; t=out["timeline"]; vals=[r["usd"] for r in t]
            for v in vals:
                self.assertEqual(D(v["income"])-D(v["expenses"]),D(v["net"]))
                self.assertEqual(D(v["opening_balance"])+D(v["net"]),D(v["closing_balance"]))
                self.assertEqual(D(v["gross_tuition"])-D(v["tuition_discount"]),D(v["net_tuition"]))
            bal=[D(v["closing_balance"]) for v in vals]
            for last,new in zip(vals,vals[1:]): self.assertEqual(last["closing_balance"],new["opening_balance"])
            expected=next((i+1 for i,b in enumerate(bal) if b<0),None)
            self.assertEqual(out["first_deficit_month"],expected)
            self.assertEqual(D(out["summary"]["usd"]["funding_gap"]),max(D(0),-min(bal)))
    def test_reject_invalid_inputs(self):
        invalid=[
            simple(duration_months=0),simple(duration_months=121),simple(start_month="2027-13"),
            simple(initial_savings="-1"),simple(input_currency="XYZ"),simple(monthly={"hourly_wage":"NaN"}),
            simple(monthly={"monthly_support":"Infinity"}),simple(monthly={"scholarship_percent":"101"}),
            simple(monthly={"weekly_work_hours":"169"}),simple(monthly={"monthly_support":"0.001"}),
            simple(tuition_schedule=[{"month":4,"amount":"1"}]),simple(max_work_hours_week="70",max_total_hours_week="60"),
            simple(scenarios=[{"name":"bad","changes":[{"from_month":3,"through_month":2,"monthly_support":"0"}]}]),
            simple(scenarios=[{"name":"bad","payment_plan":[]}]),
            simple(scenarios=[{"name":"bad","changes":[{"from_month":4,"weekly_work_hours":"20"}]}]),
            simple(scenarios=[{"name":"bad","changes":[{"from_month":1,"lose_scholarship":True,"monthly_grant":"1"}]}]),
            simple(scenarios=[{"name":"Baseline","changes":[{"from_month":1,"weekly_work_hours":"1"}]}]),
            simple(scenarios=[{"name":"x","changes":[{"from_month":1,"weekly_work_hours":"1"}]},
                            {"name":" X ","changes":[{"from_month":1,"weekly_work_hours":"2"}]}]),
            simple(private_name="not collected")
        ]
        for p in invalid:
            with self.subTest(p=p),self.assertRaises(ValidationError): Plan.model_validate(p)
    def test_demo_shows_loss_and_fix(self):
        p=json.loads((Path(__file__).resolve().parents[1]/"examples"/"demo-plan.json").read_text())
        out=run(p)
        self.assertTrue(out["baseline"]["feasible"])
        self.assertEqual(out["scenarios"][0]["first_deficit_month"],7)
        self.assertTrue(out["scenarios"][1]["feasible"])
