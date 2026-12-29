import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from app import app
from planner import Request, solve, installments

class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.plan = json.loads((Path(__file__).parents[1]/"examples/demo-plan.json").read_text())
        self.plan["scenarios"] = []
        self.payload = dict(plan=self.plan,mode="loss",event=7,allow_split=True,cut_limit="100")

    def calculate(self):
        return solve(Request.model_validate(self.payload))

    def test_demo_timing(self):
        r = self.calculate()
        self.assertTrue(r["baseline"]["feasible"])
        self.assertEqual(r["active"]["first_deficit_label"],"2027-07")
        self.assertTrue(r["fix"]["split"])
        self.assertTrue(r["fix"]["projection"]["feasible"])
        self.assertEqual(r["fix"]["extra"],"0")

    def test_installments_preserve_input_cents(self):
        self.plan["tuition_schedule"]=[{"month":11,"amount":"7.01"},{"month":12,"amount":"2.01"}]
        items=installments(Request.model_validate(self.payload).plan)
        self.assertEqual([str(p.amount) for p in items],["3.51","5.51"])

    def test_inr_display_keeps_same_choice(self):
        a=self.calculate()
        self.plan["display_currency"]="INR"
        b=self.calculate()
        self.assertEqual(a["active"]["summary"]["usd"],b["active"]["summary"]["usd"])
        self.assertEqual(a["fix"]["cut"],b["fix"]["cut"])
        self.assertNotEqual(a["active"]["summary"]["display"],b["active"]["summary"]["display"])

    def test_smallest_cut_and_half_hour_mix(self):
        self.plan.update(input_currency="USD",display_currency="USD",initial_savings=0,
            tuition_schedule=[],monthly=dict(monthly_other_cost="22",hourly_wage="6"))
        self.payload.update(mode="base",cut_limit=10)
        r=self.calculate()
        self.assertEqual((r["fix"]["extra"],r["fix"]["cut"]),("0.5","9.00"))
        self.assertTrue(r["fix"]["projection"]["feasible"])

    def test_overload_and_no_solution(self):
        self.plan["max_total_hours_week"]=40
        self.assertEqual(self.calculate()["status"],"overload")
        self.plan["max_total_hours_week"]=47
        self.payload.update(allow_split=False,cut_limit=0)
        self.assertEqual(self.calculate()["status"],"no_solution")

    def test_job_loss_and_limits(self):
        self.payload.update(mode="job",event=1,allow_split=False)
        r=self.calculate()
        self.assertEqual(r["active"]["timeline"][0]["usd"]["work_income"],"0.00")
        self.assertIsNone(r["fix"])

    def test_invalid_cut(self):
        self.payload.update(cut_limit=251)
        self.assertEqual(self.client.post("/v1/plan",json=self.payload).status_code,422)

    def test_server_and_offline_explanation(self):
        self.assertEqual(self.client.get("/").status_code,200)
        with patch.dict(os.environ,{"GEMINI_API_KEY":""}):
            r=self.client.post("/v1/explain",json=self.payload).json()
            self.assertIn("unavailable",r["source"])

    def test_model_order_and_invalid_output(self):
        with patch.dict(os.environ,{"GEMINI_API_KEY":"mock","GEMINI_MODEL":"mock"}),patch("app.urlopen") as call:
            for output,expected in [("[3,2,1,0]","Gemini"),("[999]","Local"),("fake fees","Local")]:
                response=MagicMock()
                response.read.return_value=json.dumps({"candidates":[{"content":{"parts":[{"text":output}]}}]})
                call.return_value.__enter__.return_value=response
                r=self.client.post("/v1/explain",json=self.payload).json()
                self.assertTrue(r["source"].startswith(expected))
                self.assertNotIn("fake fees",r["text"])
                self.assertNotIn(b"2200",call.call_args.args[0].data)
