import asyncio
import logging
import hmac
import json
import os
import threading
import time
from collections import deque
from uuid import uuid4

import psutil
import psycopg
from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI()
logs = deque(maxlen=6000)
process = psutil.Process()
process.cpu_percent()
lease = {"mode": "healthy", "until": 0.0}
cpu_worker = None
logger = logging.getLogger("uvicorn.error")


def mode():
    return lease["mode"] if time.monotonic() < lease["until"] else "healthy"


def connect():
    return psycopg.connect(os.environ["DEMO_DSN"], connect_timeout=2,
                           options="-c statement_timeout=1000")


def db_probe():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False


@app.middleware("http")
async def record(request: Request, call_next):
    if request.url.path.startswith("/_"):
        return await call_next(request)
    start = time.perf_counter()
    inbound = request.headers.get("X-Request-ID", "")
    request_id = inbound if len(inbound) == 32 and all(c in "0123456789abcdef" for c in inbound) else uuid4().hex
    request.state.signal = None
    try:
        response = await call_next(request)
    except Exception:
        request.state.signal = "unhandled_application_error"
        from fastapi.responses import JSONResponse
        response = JSONResponse({"detail": "Internal application error"}, 500)
    response.headers["X-Request-ID"] = request_id
    event = {"id": uuid4().hex, "timestamp": time.time(), "service": "demo",
             "request_id": request_id, "path": request.url.path, "status": response.status_code,
             "latency_ms": round((time.perf_counter()-start)*1000, 2), "signal": request.state.signal}
    logs.append(event)
    logger.info(json.dumps(event))
    return response


@app.get("/health")
def health():
    if not db_probe():
        raise HTTPException(503, "Database connection unavailable")
    return {"status": "ok"}


async def apply_fault(request: Request):
    active = mode()
    if active == "latency":
        await asyncio.sleep(0.7)
    if active == "errors":
        request.state.signal = "application_operation_failed"
        raise HTTPException(500, "Application operation failed")


def query(request, statement, params=()):
    try:
        with connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS orders (id bigserial PRIMARY KEY, item text NOT NULL)")
            return conn.execute(statement, params).fetchall()
    except psycopg.Error as exc:
        request.state.signal = "database_connection_failed" if isinstance(exc, psycopg.OperationalError) else "database_query_failed"
        raise HTTPException(503, "Database operation unavailable") from exc


@app.get("/users")
async def users(request: Request):
    await apply_fault(request)
    return [{"id": 1, "name": "Demo account"}]


@app.get("/orders")
async def orders(request: Request):
    await apply_fault(request)
    return await asyncio.to_thread(query, request, "SELECT id, item FROM orders ORDER BY id DESC LIMIT 25")


class Order(BaseModel):
    item: str = Field(min_length=1, max_length=80)


@app.post("/orders", status_code=201)
async def create_order(body: Order, request: Request):
    await apply_fault(request)
    [(order_id,)] = await asyncio.to_thread(query, request, "INSERT INTO orders(item) VALUES (%s) RETURNING id", (body.item,))
    return {"id": order_id, "item": body.item}


@app.get("/_telemetry")
def telemetry():
    return {"timestamp": time.time(), "cpu_pct": process.cpu_percent(),
            "rss_mib": process.memory_info().rss / 2**20,
            "database_ok": db_probe(), "logs": list(logs.copy())}


class Fault(BaseModel):
    mode: Literal["healthy", "cpu", "errors", "latency"]
    seconds: int = Field(default=30, ge=5, le=120)


def burn_cpu():
    while mode() == "cpu":
        time.sleep(0.002)
        end = time.perf_counter() + 0.02
        while time.perf_counter() < end:
            pass


@app.post("/_lab")
async def fault(body: Fault, x_lab_token: str = Header(default="")):
    global cpu_worker
    token = os.environ.get("LAB_TOKEN")
    if not token or not hmac.compare_digest(x_lab_token, token):
        raise HTTPException(403, "Invalid lab token")
    lease.update(mode=body.mode, until=time.monotonic() + body.seconds)
    if body.mode == "cpu" and (cpu_worker is None or not cpu_worker.is_alive()):
        cpu_worker = threading.Thread(target=burn_cpu, daemon=True)
        cpu_worker.start()
    return {"mode": mode(), "seconds": body.seconds}
