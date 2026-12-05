"""Non-gating mixed pricing, analytics, and yield-solver workload benchmarks.

Run with:
    pytest tests/performance/test_mixed_api_workload_benchmark.py -v --benchmark-only
    pytest tests/performance/test_mixed_api_workload_benchmark.py -v --benchmark-only \
        --benchmark-json=mixed-workload-results.json

Requests are issued through an in-process FastAPI TestClient. This is a
repeatable application-path baseline, not a network-level or production load
test. No machine-dependent performance thresholds are enforced.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import pytest
from fastapi.testclient import TestClient
from pytest_benchmark.fixture import BenchmarkFixture

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar


CONCURRENCY_LEVELS = (1, 2, 4, 8)
REQUESTS_PER_RUN = 30


def _bond_payload() -> dict[str, object]:
    return {
        "bond": {
            "bond_id": "MIXED-PERF-001",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "issue_date": "2024-01-01",
            "maturity_date": "2029-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
    }


def _build_workload(client: TestClient) -> list[tuple[str, dict[str, object]]]:
    """Build equal-sized pricing, analytics, and yield-solver request groups."""
    base = _bond_payload()
    pricing_payload = {
        **base,
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }
    pricing_response = client.post("/v1/pricing", json=pricing_payload)
    assert pricing_response.status_code == 200
    market_dirty_price = pricing_response.json()["dirty_price"]

    analytics_payload = {
        **base,
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }
    solver_payload = {
        **base,
        "market_dirty_price": market_dirty_price,
        "compounding": "SEMIANNUAL",
    }

    workload: list[tuple[str, dict[str, object]]] = []
    for _ in range(REQUESTS_PER_RUN // 3):
        workload.extend(
            [
                ("/v1/pricing", pricing_payload),
                ("/v1/analytics", analytics_payload),
                ("/v1/yield/solve", solver_payload),
            ]
        )
    return workload


def _execute_mixed_workload(
    client: TestClient,
    workload: list[tuple[str, dict[str, object]]],
    concurrency: int,
) -> float:
    """Run a fixed mixed endpoint workload and return aggregate elapsed time."""
    started = perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        responses = list(
            executor.map(
                lambda request: client.post(request[0], json=request[1]),
                workload,
            )
        )
    elapsed = perf_counter() - started

    assert len(responses) == len(workload)
    assert all(response.status_code == 200 for response in responses)
    solver_responses = [
        response.json()
        for (endpoint, _), response in zip(workload, responses, strict=True)
        if endpoint == "/v1/yield/solve"
    ]
    assert all(result["converged"] for result in solver_responses)
    return elapsed


@pytest.mark.parametrize("concurrency", CONCURRENCY_LEVELS)
def test_mixed_api_workload_throughput_benchmark(
    benchmark: BenchmarkFixture,
    concurrency: int,
) -> None:
    """Measure mixed pricing, analytics, and yield-solving throughput."""
    client = TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))
    workload = _build_workload(client)

    benchmark.extra_info["workload"] = {
        "pricing": REQUESTS_PER_RUN // 3,
        "analytics": REQUESTS_PER_RUN // 3,
        "yield_solver": REQUESTS_PER_RUN // 3,
    }
    benchmark.extra_info["concurrency"] = concurrency
    benchmark.extra_info["requests_per_run"] = REQUESTS_PER_RUN
    benchmark.pedantic(
        lambda: _execute_mixed_workload(client, workload, concurrency),
        rounds=5,
        iterations=1,
        warmup_rounds=1,
    )
