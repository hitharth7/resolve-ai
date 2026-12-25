import argparse
import os
import subprocess
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def compose(*args):
    subprocess.run(["docker", "compose", "-f", str(ROOT / "docker-compose.yml"), "--project-directory",
                    str(ROOT), *args], check=True, timeout=25)


def lease(mode, seconds):
    response = httpx.post("http://127.0.0.1:8001/_lab", json={"mode": mode, "seconds": seconds},
                          headers={"X-Lab-Token": os.getenv("LAB_TOKEN", "local-demo-change-me")},
                          timeout=4, trust_env=False)
    response.raise_for_status()


def run(scenario, seconds):
    if not 5 <= seconds <= 120:
        raise ValueError("Duration must be between 5 and 120 seconds")
    if scenario == "database":
        try:
            compose("stop", "-t", "2", "db")
            time.sleep(seconds)
        finally:
            compose("start", "db")
    elif scenario == "healthy":
        lease("healthy", seconds)
        time.sleep(seconds)
    elif scenario in {"cpu", "errors", "latency"}:
        lease(scenario, seconds)
        try:
            time.sleep(seconds)
        finally:
            lease("healthy", 5)
    else:
        raise ValueError("Unknown lab scenario")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["database", "cpu", "errors", "latency", "healthy"])
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    run(args.scenario, args.seconds)
