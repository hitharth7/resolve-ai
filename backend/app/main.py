import json
import os
import time
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.graph import Budget, Gemini, Mock, investigate
from agent.tools import Tools
from anomaly_detection.features import features, threshold
from backend.app.topology import topology
from services.telemetry.store import Store

app = FastAPI(title="ResolveAI")
ROOT = Path(__file__).resolve().parents[2]


def store():
    if not os.getenv("STORE_DSN"):
        raise HTTPException(503, "Telemetry store is not configured")
    return Store()


@app.exception_handler(psycopg.Error)
async def database_error(request: Request, exc: psycopg.Error):
    return JSONResponse({"detail": "Telemetry storage is temporarily unavailable"}, status_code=503)


@app.get("/health")
def health():
    with store().connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "provider": os.getenv("LLM_PROVIDER", "gemini")}


@app.get("/services")
def services():
    now = time.time()
    rows = store().window("samples", now - 15, now, 1)
    current = rows[-1] if rows else {}
    gateway_status = current.get("gateway_status")
    gateway = gateway_status < 500 if gateway_status else False if current.get("gateway_probe_error") else None
    health = {"db": current.get("database_ok"), "demo": current.get("demo_reachable"), "gateway": gateway}
    return [{"id": service, "requires": links, "healthy": health[service]}
            for service, links in topology.root.items()]


Window = Annotated[int, Query(ge=10, le=300)]


def read_window(seconds):
    now = time.time()
    start = now - seconds
    data = store()
    baseline_path = ROOT / "evaluation" / "healthy_baseline.json"
    baseline = None
    if baseline_path.exists():
        saved = json.loads(baseline_path.read_text())
        baseline = [row for row in saved["windows"] if row["end"] <= start]
    return Tools(data.window("samples", start, now), data.window("events", start, now, 6000),
                 start, now, baseline=baseline)


def indicator(toolset):
    frame = features(toolset.samples, toolset.events, toolset.start, toolset.end)
    recent = frame.tail(2)
    alarms = sorted({name for _, row in recent.iterrows() for name in threshold(row)})
    series = frame.astype(object).where(frame.notna(), None).to_dict("records")
    return {"source": "docker-live", "windows": series, "signals": alarms,
            "status": "alert" if alarms else "observed" if recent["samples"].sum() else "missing"}


@app.get("/metrics")
def metrics(seconds: Window = 90):
    return indicator(read_window(seconds))


class Investigation(BaseModel):
    window_seconds: int = Field(default=60, ge=10, le=300)
    budget: Budget = Field(default_factory=Budget)


@app.post("/incidents/investigate", status_code=201)
async def start(body: Investigation):
    import asyncio
    toolset = await asyncio.to_thread(read_window, body.window_seconds)
    observation = indicator(toolset)
    provider_name = os.getenv("LLM_PROVIDER", "gemini")
    if provider_name not in {"mock", "gemini"}:
        raise HTTPException(503, "Unsupported LLM provider")
    provider = Mock() if provider_name == "mock" else Gemini()
    result = await investigate({key: observation[key] for key in ("source", "signals", "status")},
                               toolset, provider, body.budget)
    await asyncio.to_thread(store().save, result)
    return result


@app.get("/incidents")
def incidents():
    return [{key: item[key] for key in ("id", "started", "provider", "report")} for item in store().incidents()]


@app.get("/incidents/{incident_id}")
def detail(incident_id: UUID):
    result = store().incident(incident_id.hex)
    if result is None:
        raise HTTPException(404, "Incident not found")
    return result


@app.get("/incidents/{incident_id}/evidence")
def evidence(incident_id: UUID):
    return detail(incident_id)["evidence"]


@app.get("/incidents/{incident_id}/trace")
def trace(incident_id: UUID):
    return detail(incident_id)["trace"]


@app.post("/incidents/{incident_id}/approve-action")
def approve(incident_id: UUID):
    detail(incident_id)
    raise HTTPException(409, "This incident has no executable actions. Remediation requires operator review.")


@app.get("/evaluation/results")
def results():
    path = ROOT / "evaluation" / "results.json"
    return json.loads(path.read_text()) if path.exists() else {"status": "no results"}


@app.get("/evaluation/live")
def live_results():
    path = ROOT / "evaluation" / "live_results.json"
    return json.loads(path.read_text()) if path.exists() else {"status": "no results"}
