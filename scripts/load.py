import argparse
import asyncio
import time

import httpx


async def load(seconds, workers, interval):
    deadline = time.monotonic() + seconds
    counts = {}
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8080", timeout=3, trust_env=False,
                                 limits=httpx.Limits(max_connections=workers)) as client:
        async def worker(index):
            step = index
            while time.monotonic() < deadline:
                try:
                    response = await client.get("/orders" if step % 4 else "/users")
                    code = str(response.status_code)
                except httpx.HTTPError:
                    code = "transport_failure"
                counts[code] = counts.get(code, 0) + 1
                await asyncio.sleep(interval)
                step += 1
        await asyncio.gather(*(worker(index) for index in range(workers)))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=45)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--interval", type=float, default=.25)
    args = parser.parse_args()
    if not (1 <= args.seconds <= 300 and 1 <= args.workers <= 12 and .1 <= args.interval <= 10):
        parser.error("Load bounds are 1–300 seconds, 1–12 workers, and 0.1–10 seconds between requests")
    print(asyncio.run(load(args.seconds, args.workers, args.interval)))
