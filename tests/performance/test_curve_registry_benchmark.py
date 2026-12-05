"""Non-gating CurveRegistry lookup and snapshot-scaling benchmarks.

Run with:
    pytest tests/performance/test_curve_registry_benchmark.py -v --benchmark-only
    pytest tests/performance/test_curve_registry_benchmark.py -v --benchmark-only \
        --benchmark-json=registry-results.json

The benchmarks isolate in-memory registry operations. They do not measure
network access, persistence, or multi-process coordination, and introduce no
machine-dependent performance thresholds.
"""

from __future__ import annotations

from datetime import date

import pytest
from pytest_benchmark.fixture import BenchmarkFixture

from bondforge.enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)
from bondforge.market_data import CurveRegistry, build_curve


REGISTRY_SIZES = (10, 100, 1_000, 5_000)


def _build_registry(size: int) -> CurveRegistry:
    """Create a registry populated with distinct curve IDs."""
    registry = CurveRegistry()
    for index in range(size):
        registry.add(
            build_curve(
                curve_id=f"USD-REGISTRY-{index:05d}",
                currency="USD",
                valuation_date=date(2026, 12, 5),
                curve_type=CurveType.ZERO_RATES,
                nodes=[("1Y", "0.04"), ("2Y", "0.045"), ("5Y", "0.05")],
                interpolation=InterpolationMethod.LINEAR_ZERO,
                day_count=DayCountConvention.ACT_365_FIXED,
                compounding=CompoundingFrequency.CONTINUOUS,
            )
        )
    return registry


@pytest.mark.parametrize("registry_size", REGISTRY_SIZES)
def test_curve_registry_get_lookup_benchmark(
    benchmark: BenchmarkFixture,
    registry_size: int,
) -> None:
    """Measure successful ID lookup as the registry grows."""
    registry = _build_registry(registry_size)
    target_curve_id = f"USD-REGISTRY-{registry_size - 1:05d}"

    assert registry.get(target_curve_id).identity.curve_id == target_curve_id
    benchmark.extra_info["registry_size"] = registry_size
    benchmark.extra_info["operation"] = "get"
    benchmark.pedantic(
        lambda: registry.get(target_curve_id),
        rounds=10,
        iterations=1,
        warmup_rounds=1,
    )


@pytest.mark.parametrize("registry_size", REGISTRY_SIZES)
def test_curve_registry_list_snapshot_benchmark(
    benchmark: BenchmarkFixture,
    registry_size: int,
) -> None:
    """Measure immutable identity snapshot creation as the registry grows."""
    registry = _build_registry(registry_size)

    assert len(registry.list_curves()) == registry_size
    benchmark.extra_info["registry_size"] = registry_size
    benchmark.extra_info["operation"] = "list_curves"
    benchmark.pedantic(
        registry.list_curves,
        rounds=10,
        iterations=1,
        warmup_rounds=1,
    )

