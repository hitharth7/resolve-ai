"""Capture observed, threshold-clean windows after an operator confirms normal load."""
import argparse
import json
from pathlib import Path

import httpx

from anomaly_detection.features import threshold

ROOT = Path(__file__).resolve().parents[1]


def capture(seconds):
    with httpx.Client(timeout=6, trust_env=False) as client:
        response = client.get("http://127.0.0.1:8090/metrics", params={"seconds": seconds})
        response.raise_for_status()
    measurement = response.json()
    measured = [row for row in measurement["windows"] if row["samples"] >= 3 and row["requests"] >= 2]
    if measurement["source"] != "docker-live" or len(measured) < 10:
        raise ValueError("At least ten complete Docker windows are required under normal traffic")
    for row in measured:
        numeric = {key: value if value is not None else float("nan") for key, value in row.items()}
        if threshold(numeric):
            raise ValueError("Select a period without threshold violations")
    path = ROOT / "evaluation" / "healthy_baseline.json"
    path.write_text(json.dumps({"source": "docker-live", "windows": measured}, indent=2) + "\n")
    print(f"Captured {len(measured)} healthy windows at {path.relative_to(ROOT)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, choices=range(100, 301, 10), default=120)
    args = parser.parse_args()
    capture(args.seconds)
