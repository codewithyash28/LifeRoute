"""LifeRoute's single web and API entry point."""
import json
import os
from pathlib import Path
from urllib.request import Request as HTTPRequest, urlopen
from fastapi import HTTPException
from fastapi.responses import FileResponse
from backend.main import app
from planner import Request, solve

ROOT = Path(__file__).resolve().parent


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/planner.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "planner.js", media_type="application/javascript")


@app.get("/style.css", include_in_schema=False)
def styles():
    return FileResponse(ROOT / "style.css", media_type="text/css")


@app.post("/v1/plan")
def plan(req: Request):
    try:
        return solve(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def insights(req, result):
    active = result["active"]
    facts = []
    if req.mode == "loss":
        facts.append("Scholarship loss removes both tuition discounts and recurring grants from the event month.")
    if req.mode == "job":
        facts.append("Work income stops at the selected month. Extra shifts are excluded in this scenario.")
    if req.mode == "split" or (result["fix"] and result["fix"]["split"]):
        facts.append("Installments move tuition to later months. Confirm the timing, fees and waiver terms with your university.")
    if not active["time_viable"]:
        facts.append("The weekly schedule exceeds your limit. Review existing commitments before considering more work.")
    if not active["financially_viable"]:
        facts.append("Every month needs a nonnegative closing balance. A later surplus cannot pay an earlier bill.")
    if result["status"] == "repair":
        facts.append("The proposed adjustment starts in the first month and passes every cash and time check.")
    if result["status"] == "no_solution":
        facts.append("No tested option closes the gap. Ask the university about other funding or payment dates.")
    if active["feasible"]:
        facts.append("The current assumptions cover each monthly bill and keep weekly commitments within your limits.")
    return facts


@app.post("/v1/explain")
def explain(req: Request):
    facts = insights(req, plan(req))
    fallback = {"source":"Local explanation · AI unavailable", "text":" ".join(facts)}
    key, model = os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_MODEL")
    if not key or not model:
        return fallback
    # The model can select and order verified statements, never invent figures.
    prompt = ("Pick the most helpful order for these verified student planning statements. "
              "Return all zero-based indices as a JSON array, most actionable first. " + json.dumps(facts))
    body = {"contents":[{"parts":[{"text":prompt}]}],
            "generationConfig":{"responseMimeType":"application/json","temperature":0}}
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        request = HTTPRequest(url, data=json.dumps(body).encode(),
                              headers={"x-goog-api-key":key,"Content-Type":"application/json"})
        with urlopen(request, timeout=5) as response:
            raw = json.load(response)["candidates"][0]["content"]["parts"][0]["text"]
        order = json.loads(raw)
        if isinstance(order,list) and all(type(i) is int for i in order) and sorted(order)==list(range(len(facts))):
            return {"source":"Gemini · verified statements","text":" ".join(facts[i] for i in order)}
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return fallback
