"""Non-gating API batch-size scaling benchmarks for Phase 8.7.

Run with:
    pytest tests/performance -v --benchmark-only
    pytest tests/performance -v --benchmark-only --benchmark-json=benchmark-results.json

These benchmarks measure the in-process FastAPI/TestClient path. They are
repeatable regression baselines, not production-network load tests or SLOs.
"""

from __future__ import annotations

from datetime import date

import pytest

from fastapi.testclient import TestClient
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


BATCH_SIZES = (1, 25, 100, 500, 1_000)


def _bond_payload(index: int) -> dict[str, object]:
    return {
        "bond": {
            "bond_id": f"PERF-{index:04d}",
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
        **_bond_payload(index),
        "yield_rate": "0.04",
        "compounding": "SEMIANNUAL",
    }


def _curve_payload(index: int) -> dict[str, object]:
    return {
        **_bond_payload(index),
        "curve_id": "USD-PERF-CURVE",
    }


def _yield_client() -> TestClient:
    return TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))


def _curve_client() -> TestClient:
    registry = CurveRegistry()
    registry.add(
        build_curve(
            curve_id="USD-PERF-CURVE",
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


@pytest.mark.parametrize("batch_size", BATCH_SIZES)
def test_yield_batch_size_scaling_benchmark(
    benchmark: BenchmarkFixture,
    batch_size: int,
) -> None:
    """Measure yield-based batch endpoint latency across increasing batch sizes."""
    client = _yield_client()
    payload = {"requests": [_yield_payload(index) for index in range(batch_size)]}

    def execute_batch() -> None:
        response = client.post("/v1/pricing/batch", json=payload)
        assert response.status_code == 200
        summary = response.json()["summary"]
        assert summary["total"] == batch_size
        assert summary["succeeded"] == batch_size
        assert summary["failed"] == 0

    benchmark.pedantic(execute_batch, rounds=5, iterations=1, warmup_rounds=1)


@pytest.mark.parametrize("batch_size", BATCH_SIZES)
def test_curve_batch_size_scaling_benchmark(
    benchmark: BenchmarkFixture,
    batch_size: int,
) -> None:
    """Measure curve-based batch endpoint latency across increasing batch sizes."""
    client = _curve_client()
    payload = {"requests": [_curve_payload(index) for index in range(batch_size)]}

    def execute_batch() -> None:
        response = client.post("/v1/pricing/curve/batch", json=payload)
        assert response.status_code == 200
        summary = response.json()["summary"]
        assert summary["total"] == batch_size
        assert summary["succeeded"] == batch_size
        assert summary["failed"] == 0

    benchmark.pedantic(execute_batch, rounds=5, iterations=1, warmup_rounds=1)
