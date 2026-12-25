import logging
import os
import time
from collections import deque

import httpx
import psycopg

from services.telemetry.store import Store

log = logging.getLogger(__name__)


def collect():
    store = Store()
    seen = set()
    order = deque()
    with httpx.Client(timeout=3, trust_env=False) as client:
        while True:
            timestamp = time.time()
            sample = {"timestamp": timestamp, "source": "docker-live"}
            events = []
            start = time.perf_counter()
            try:
                response = client.get(os.environ["GATEWAY_URL"] + "/orders")
                sample.update(gateway_status=response.status_code, gateway_ms=round((time.perf_counter()-start)*1000, 2))
                events.append({"id": f"gateway-{timestamp}", "timestamp": timestamp, "service": "gateway",
                               "path": "/orders", "status": response.status_code, "latency_ms": sample["gateway_ms"],
                               "request_id": response.headers.get("X-Request-ID")})
            except httpx.HTTPError:
                sample["gateway_probe_error"] = True
            try:
                response = client.get(os.environ["DEMO_URL"] + "/_telemetry")
                response.raise_for_status()
                data = response.json()
                sample.update({key: data[key] for key in ("cpu_pct", "rss_mib", "database_ok")}, demo_reachable=True)
                events.extend(row for row in data["logs"] if row["id"] not in seen)
            except httpx.HTTPError:
                sample["demo_reachable"] = False
            try:
                store.initialize()
                store.record(sample, events)
                for event in events:
                    order.append(event["id"])
                    seen.add(event["id"])
                while len(order) > 12000:
                    seen.remove(order.popleft())
            except psycopg.Error:
                log.exception("Telemetry write failed")
            time.sleep(max(0, 2 - (time.time() - timestamp)))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    collect()
