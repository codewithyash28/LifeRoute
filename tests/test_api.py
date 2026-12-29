import json
import unittest
from pathlib import Path
import httpx
from backend.main import app

class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test")
        self.plan=json.loads((Path(__file__).resolve().parents[1]/"examples/demo-plan.json").read_text())
    async def asyncTearDown(self): await self.client.aclose()
    async def test_health_and_openapi(self):
        r=await self.client.get("/health"); self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["status"],"ok")
        r=await self.client.get("/openapi.json")
        self.assertIn("/v1/simulate",r.json()["paths"])
    async def test_api_repeat_and_scenarios(self):
        a=await self.client.post("/v1/simulate",json=self.plan); self.assertEqual(a.status_code,200)
        b=await self.client.post("/v1/simulate",json=self.plan); self.assertEqual(a.json(),b.json())
        result=a.json(); self.assertEqual(len(result["baseline"]["timeline"]),12)
        self.assertEqual(result["scenarios"][0]["first_deficit_month"],7)
        self.assertTrue(result["scenarios"][1]["feasible"])
    async def test_rates(self):
        r=await self.client.get("/v1/exchange-rates"); d=r.json()
        self.assertEqual(len(d["units_per_usd"]),12)
        self.assertEqual(d["units_per_usd"]["AED"],"3.6725")
        self.assertEqual(d["reference_date"],"2026-12-24")
    async def test_universities_not_fabricated(self):
        r=await self.client.get("/v1/universities")
        self.assertEqual(r.json()["universities"],[])
        self.assertEqual(r.json()["status"],"awaiting_team_verified_dataset")
    async def test_validation_no_input_echo(self):
        self.plan["initial_savings"]="private-text"
        r=await self.client.post("/v1/simulate",json=self.plan)
        self.assertEqual(r.status_code,422); self.assertNotIn("private-text",r.text)
    async def test_malformed_json(self):
        r=await self.client.post("/v1/simulate",content="{",headers={"Content-Type":"application/json"})
        self.assertEqual(r.status_code,422)
    async def test_body_limit(self):
        r=await self.client.post("/v1/simulate",content=b"X"*262145)
        self.assertEqual(r.status_code,413)
    async def test_cors_local_allowed_other_denied(self):
        headers={"Origin":"http://localhost:5173","Access-Control-Request-Method":"POST"}
        r=await self.client.options("/v1/simulate",headers=headers)
        self.assertEqual(r.status_code,200); self.assertEqual(r.headers["access-control-allow-origin"],headers["Origin"])
        headers["Origin"]="https://untrusted.example"
        r=await self.client.options("/v1/simulate",headers=headers)
        self.assertEqual(r.status_code,400); self.assertNotIn("access-control-allow-origin",r.headers)
