"""Run one measured Compose pass per fault using the configured provider."""
import asyncio
import json
import time
from pathlib import Path

import httpx

from chaos_lab.run import compose, lease
from scripts.load import load

ROOT = Path(__file__).resolve().parents[1]


async def check():
    results = []
    async with httpx.AsyncClient(timeout=45, trust_env=False) as client:
        backend = "http://127.0.0.1:8090"
        gateway = "http://127.0.0.1:8080"
        for attempt in range(20):
            try:
                response = await client.get(backend + "/health", timeout=3)
                response.raise_for_status()
                break
            except httpx.HTTPError:
                if attempt == 19:
                    raise
                await asyncio.sleep(1)
        provider = response.json()["provider"]
        for fault, expected in [("database", "database_connectivity"), ("cpu", "cpu_saturation"),
                                ("errors", "application_failure")]:
            print(f"Starting {fault}", flush=True)
            started = time.monotonic()
            try:
                if fault == "database":
                    await asyncio.to_thread(compose, "stop", "-t", "2", "db")
                else:
                    await asyncio.to_thread(lease, fault, 55)
                traffic = await load(14, 3, .25)
                measurement = await client.get(backend + "/metrics", params={"seconds": 10})
                measurement.raise_for_status()
                investigation = await client.post(backend + "/incidents/investigate",
                                                  json={"window_seconds": 10})
                investigation.raise_for_status()
                outcome = investigation.json()
                signals = measurement.json()["signals"]
                cause = outcome["report"]["probable_cause"]
                measured = {"fault": fault, "expected": expected, "actual": cause, "signals": signals,
                            "traffic_statuses": traffic, "tool_calls": len(outcome["trace"]),
                            "incident_id": outcome["id"], "investigation_seconds": outcome["elapsed_seconds"]}
            finally:
                if fault == "database":
                    await asyncio.to_thread(compose, "start", "db")
                else:
                    await asyncio.to_thread(lease, "healthy", 5)
            await asyncio.sleep(11)
            for _ in range(20):
                recovery = await client.get(backend + "/metrics", params={"seconds": 10})
                recovery.raise_for_status()
                observed = recovery.json()
                restored = await client.get(gateway + "/orders")
                recovered = restored.status_code == 200 and observed["status"] == "observed"
                if recovered:
                    break
                await asyncio.sleep(1)
            measured.update(recovered=recovered, recovery_signals=observed["signals"],
                            total_seconds=round(time.monotonic() - started, 2))
            results.append(measured)
            print(json.dumps(measured), flush=True)
            await asyncio.sleep(3)
    complete = all(row["actual"] == row["expected"] and row["recovered"] and row["signals"] for row in results)
    report = {"source": "docker-live", "provider": provider, "passed": complete, "runs": results}
    (ROOT / "evaluation" / "live_results.json").write_text(json.dumps(report, indent=2) + "\n")
    return complete


if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(check()) else 1)
