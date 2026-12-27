"""Standalone 50-client WebSocket fan-out and replay latency verification script.

Usage (while API + simulator + Redis + PostgreSQL are running):
    python tests/load_test_ws.py --url ws://localhost:8000 --match demo --clients 50 --duration 20
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time


async def run_client(
    client_id: int,
    base_url: str,
    match_id: str,
    duration_s: float,
    results: list[dict],
) -> None:
    import websockets  # type: ignore[import-untyped]

    uri = f"{base_url.rstrip('/')}/ws?matchId={match_id}&since=0"
    seqs: list[int] = []
    latencies_ms: list[float] = []
    errors = 0

    try:
        async with websockets.connect(uri) as ws:
            deadline = time.monotonic() + duration_s
            while time.monotonic() < deadline:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=5.0)
                    recv_ts = time.time()
                    msg = json.loads(raw)
                    if msg.get("type") == "ball":
                        seqs.append(int(msg["seq"]))
                        created = msg.get("created_at")
                        if created:
                            from datetime import datetime

                            evt_ts = datetime.fromisoformat(created.replace("Z", "+00:00")).timestamp()
                            latencies_ms.append(max(0.0, (recv_ts - evt_ts) * 1000.0))
                except TimeoutError:
                    continue
    except Exception:
        errors += 1

    ordered = seqs == sorted(seqs)
    unique_count = len(set(seqs))
    results.append(
        {
            "client_id": client_id,
            "received": unique_count,
            "ordered": ordered,
            "latencies_ms": latencies_ms,
            "errors": errors,
        }
    )


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="ws://localhost:8000")
    parser.add_argument("--match", default="demo")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=float, default=20.0)
    args = parser.parse_args()

    results: list[dict] = []
    tasks = [
        asyncio.create_task(run_client(i, args.url, args.match, args.duration, results))
        for i in range(args.clients)
    ]
    await asyncio.gather(*tasks)

    all_lat = [lat for r in results for lat in r["latencies_ms"]]
    total_errors = sum(r["errors"] for r in results)
    unordered = sum(1 for r in results if not r["ordered"])

    print(f"Clients: {args.clients} | Errors: {total_errors} | Unordered: {unordered}")
    if all_lat:
        all_lat.sort()
        p50 = statistics.median(all_lat)
        p95 = all_lat[int(0.95 * (len(all_lat) - 1))]
        p99 = all_lat[int(0.99 * (len(all_lat) - 1))]
        print(f"Latency (ms) — p50: {p50:.1f} | p95: {p95:.1f} | p99: {p99:.1f} | max: {all_lat[-1]:.1f}")


if __name__ == "__main__":
    asyncio.run(main())
