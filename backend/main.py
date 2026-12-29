from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send
from .models import Plan
from .engine import simulate
from .fx import rate_metadata, DATA_DIR, SNAPSHOT
import json,os

class BodyLimit:
    def __init__(self,app:ASGIApp,limit:int=262144): self.app,self.limit=app,limit
    async def __call__(self,scope:Scope,receive:Receive,send:Send):
        if scope["type"]!="http" or scope["method"] not in {"POST","PUT","PATCH"}:
            await self.app(scope,receive,send); return
        body=bytearray()
        while True:
            event=await receive()
            if event["type"]=="http.disconnect": return
            if event["type"]!="http.request": continue
            chunk=event.get("body",b"")
            if len(body)+len(chunk)>self.limit:
                await JSONResponse({"detail":"Request body exceeds 256 KiB"},status_code=413)(scope,receive,send); return
            body.extend(chunk)
            if not event.get("more_body",False): break
        consumed=False
        async def replay():
            nonlocal consumed
            if not consumed:
                consumed=True
                return {"type":"http.request","body":bytes(body),"more_body":False}
            return await receive()
        await self.app(scope,replay,send)

app=FastAPI(title="LifeRoute API",version="1.0.0",description="Deterministic cashflow/workload simulator; no storage.")
app.add_middleware(BodyLimit)
origins=[o.strip() for o in os.getenv("LIFEROUTE_CORS_ORIGINS",
 "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000").split(",")
 if o.strip() and o.strip()!="*"]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=["GET","POST"],allow_headers=["Content-Type"],allow_credentials=False)
@app.exception_handler(RequestValidationError)
async def validation_error(request:Request,exc:RequestValidationError):
    return JSONResponse(status_code=422,content={"detail":[
        {"loc":list(e["loc"]),"type":e["type"],"msg":e["msg"]} for e in exc.errors()]})
@app.get("/health")
def health(): return {"status":"ok","version":"1.0.0","fx_reference_date":SNAPSHOT["reference_date"]}
@app.get("/v1/exchange-rates")
def exchange_rates(): return rate_metadata()
@app.get("/v1/universities")
def universities():
    with (DATA_DIR/"universities.json").open(encoding="utf-8") as f: return json.load(f)
@app.post("/v1/simulate")
def run_simulation(plan:Plan): return simulate(plan)
