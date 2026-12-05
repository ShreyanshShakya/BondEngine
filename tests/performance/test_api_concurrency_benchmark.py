"""Non-gating concurrent API throughput benchmarks for Phase 8.7.

Run with:
    pytest tests/performance/test_api_concurrency_benchmark.py -v --benchmark-only
    pytest tests/performance/test_api_concurrency_benchmark.py -v --benchmark-only \
        --benchmark-json=concurrency-results.json

Each benchmark submits independent requests through a shared in-process FastAPI
TestClient using a bounded thread pool. Benchmark duration can be used to derive
aggregate requests per second. This does not model network latency, multiple
worker processes, or production deployment capacity.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from time import perf_counter

from fastapi.testclient import TestClient
import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)
from bondforge.market_data import CurveRegistry, build_curve


CONCURRENCY_LEVELS = (1, 2, 4, 8)
REQUESTS_PER_RUN = 32


def _bond_and_settlement_payload(index: int) -> dict[str, object]:
    """Return fields shared by yield- and curve-based pricing requests."""
    return {
        "bond": {
            "bond_id": f"CONCURRENT-BOND-{index:03d}",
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


def _yield_payload(index: int) -> dict[str, object]:
    return {
        **_bond_and_settlement_payload(index),
        "yield_rate": "0.04",
        "compounding": "SEMIANNUAL",
    }


def _curve_payload(index: int) -> dict[str, object]:
    return {
        **_bond_and_settlement_payload(index),
        "curve_id": "USD-CONCURRENT-CURVE",
    }


def _yield_client() -> TestClient:
    return TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))


def _curve_client() -> TestClient:
    registry = CurveRegistry()
    registry.add(
        build_curve(
            curve_id="USD-CONCURRENT-CURVE",
            currency="USD",
            valuation_date=date(2026, 12, 5),
            curve_type=CurveType.ZERO_RATES,
            nodes=[("1Y", "0.04"), ("2Y", "0.045"), ("5Y", "0.05")],
            interpolation=InterpolationMethod.LINEAR_ZERO,
            day_count=DayCountConvention.ACT_365_FIXED,
            compounding=CompoundingFrequency.CONTINUOUS,
        )
    )
    return TestClient(
        create_app(
            calendars=[standard_calendar("CUSTOM")],
            curve_registry=registry,
        )
    )


def _run_concurrent_requests(
    client: TestClient,
    *,
    endpoint: str,
    payloads: list[dict[str, object]],
    concurrency: int,
) -> float:
    """Submit a fixed request set concurrently and return elapsed wall time."""
    started = perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        responses = list(
            executor.map(
                lambda payload: client.post(endpoint, json=payload),
                payloads,
            )
        )
    elapsed = perf_counter() - started

    assert len(responses) == len(payloads)
    failures = [
        f"{response.status_code}: {response.text}"
        for response in responses
        if response.status_code != 200
    ]
    assert not failures, f"Unexpected API responses for {endpoint}: {failures[:3]}"
    return elapsed


@pytest.mark.parametrize("concurrency", CONCURRENCY_LEVELS)
def test_yield_api_concurrency_throughput_benchmark(
    benchmark: BenchmarkFixture,
    concurrency: int,
) -> None:
    """Measure aggregate yield-pricing throughput at increasing concurrency."""
    client = _yield_client()
    payloads = [_yield_payload(index) for index in range(REQUESTS_PER_RUN)]

    def execute() -> float:
        return _run_concurrent_requests(
            client,
            endpoint="/v1/pricing",
            payloads=payloads,
            concurrency=concurrency,
        )

    benchmark.extra_info["endpoint"] = "/v1/pricing"
    benchmark.extra_info["concurrency"] = concurrency
    benchmark.extra_info["requests_per_run"] = REQUESTS_PER_RUN
    benchmark.pedantic(execute, rounds=5, iterations=1, warmup_rounds=1)


@pytest.mark.parametrize("concurrency", CONCURRENCY_LEVELS)
def test_curve_api_concurrency_throughput_benchmark(
    benchmark: BenchmarkFixture,
    concurrency: int,
) -> None:
    """Measure aggregate curve-pricing throughput at increasing concurrency."""
    client = _curve_client()
    payloads = [_curve_payload(index) for index in range(REQUESTS_PER_RUN)]

    def execute() -> float:
        return _run_concurrent_requests(
            client,
            endpoint="/v1/pricing/curve",
            payloads=payloads,
            concurrency=concurrency,
        )

    benchmark.extra_info["endpoint"] = "/v1/pricing/curve"
    benchmark.extra_info["concurrency"] = concurrency
    benchmark.extra_info["requests_per_run"] = REQUESTS_PER_RUN
    benchmark.pedantic(execute, rounds=5, iterations=1, warmup_rounds=1)
