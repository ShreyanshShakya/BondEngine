"""Non-gating benchmark for the curve batch pricing HTTP path."""

from __future__ import annotations

from datetime import date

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


def _payload(index: int) -> dict[str, object]:
    return {
        "bond": {
            "bond_id": f"CURVE-BENCH-{index:03d}",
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
        "curve_id": "USD-2026-12-05",
    }


def test_curve_batch_25_item_benchmark(benchmark: BenchmarkFixture) -> None:
    """Record a non-gating latency baseline for a representative 25-item batch."""
    registry = CurveRegistry()
    registry.add(
        build_curve(
            curve_id="USD-2026-12-05",
            currency="USD",
            valuation_date=date(2026, 12, 5),
            curve_type=CurveType.ZERO_RATES,
            nodes=[("1Y", "0.04"), ("2Y", "0.045"), ("5Y", "0.05")],
            interpolation=InterpolationMethod.LINEAR_ZERO,
            day_count=DayCountConvention.ACT_365_FIXED,
            compounding=CompoundingFrequency.CONTINUOUS,
        )
    )
    client = TestClient(
        create_app(
            calendars=[standard_calendar("CUSTOM")],
            curve_registry=registry,
        )
    )
    payload = {"requests": [_payload(index) for index in range(25)]}

    def execute_batch() -> None:
        response = client.post("/v1/pricing/curve/batch", json=payload)
        assert response.status_code == 200
        assert response.json()["summary"]["succeeded"] == 25

    benchmark(execute_batch)
