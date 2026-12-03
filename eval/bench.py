"""Declared-workload latency benchmark for the plan and topology endpoints.

Usage: P43_API_URL=http://127.0.0.1:8243 P43_API_KEY=<operator key> python3 eval/bench.py
Workload: 300 plan requests with unique Idempotency-Keys at concurrency 8, then 300 topology reads at concurrency 8.
Results are written to eval/results.json. Numbers are local to the machine that ran them.
"""

from __future__ import annotations

import asyncio
import json
import os
import platform
import statistics
import time
import uuid
from pathlib import Path

import httpx

BASE = os.environ.get("P43_API_URL", "http://127.0.0.1:8243")
KEY = os.environ["P43_API_KEY"]
CONCURRENCY = 8
REQUESTS = 300
OUT = Path(__file__).resolve().parent / "results.json"
DIGEST = "sha256:" + "b" * 64
BODY = {
    "spec": {
        "schema_version": "v1", "service": "bench-api", "namespace": "p43-staging",
        "image": f"registry.example.test/p43/bench@{DIGEST}", "replicas": 2,
        "resources": {"cpu_request_m": 250, "cpu_limit_m": 500, "memory_request_mi": 256, "memory_limit_mi": 512},
        "probes": {"readiness_path": "/health/ready", "liveness_path": "/health/live", "period_seconds": 10},
        "scaling": {"min_replicas": 2, "max_replicas": 6, "cpu_target_percent": 70, "pdb_min_available": 1},
        "env": [{"name": "DB_PASSWORD", "secret_ref": "agent-db/password"}],
        "deadline_ms": 2000,
    },
    "purpose": "Benchmark the planning endpoint",
    "correlation_id": "bench-001",
}


def percentile(samples: list[float], pct: float) -> float:
    ordered = sorted(samples)
    index = min(len(ordered) - 1, max(0, round(pct / 100 * len(ordered)) - 1))
    return ordered[index]


async def run(client: httpx.AsyncClient, make_request, total: int) -> dict:
    semaphore = asyncio.Semaphore(CONCURRENCY)
    latencies: list[float] = []
    failures = 0

    async def one(index: int) -> None:
        nonlocal failures
        async with semaphore:
            started = time.perf_counter()
            response = await make_request(client, index)
            latencies.append((time.perf_counter() - started) * 1000)
            if response.status_code >= 400:
                failures += 1

    started = time.perf_counter()
    await asyncio.gather(*(one(i) for i in range(total)))
    elapsed = time.perf_counter() - started
    return {
        "requests": total,
        "concurrency": CONCURRENCY,
        "failures": failures,
        "p50_ms": round(percentile(latencies, 50), 2),
        "p95_ms": round(percentile(latencies, 95), 2),
        "p99_ms": round(percentile(latencies, 99), 2),
        "mean_ms": round(statistics.fmean(latencies), 2),
        "throughput_rps": round(total / elapsed, 1),
    }


async def main() -> None:
    headers = {"X-API-Key": KEY}
    async with httpx.AsyncClient(base_url=BASE, headers=headers, timeout=10) as client:
        async def plan(http, index):
            return await http.post("/api/v1/deployments/plans", json=BODY, headers={"Idempotency-Key": f"bench-{uuid.uuid4()}"})

        async def topology(http, index):
            return await http.get("/api/v1/topology")

        results = {
            "workload": "300 plan POSTs with unique keys, then 300 topology GETs; concurrency 8",
            "plan_create": await run(client, plan, REQUESTS),
            "topology_read": await run(client, topology, REQUESTS),
        }
    results["environment"] = {
        "machine": platform.machine(),
        "system": platform.system(),
        "python": platform.python_version(),
        "api": "uvicorn, one worker, native on 127.0.0.1:8243",
        "database": "native PostgreSQL 17 on 127.0.0.1:55467 (compose uses 16)",
        "note": "Local laptop run. Not a production capacity claim.",
    }
    OUT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
