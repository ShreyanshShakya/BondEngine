"""Non-gating memory-growth measurements for populated CurveRegistry instances.

Run with:
    pytest tests/performance/test_curve_registry_memory.py -v -s
    pytest tests/performance/test_curve_registry_memory.py -v -s --junitxml=registry-memory.xml

The measurements use tracemalloc and report Python-tracked allocation deltas.
They are comparative diagnostics, not total process RSS or production memory
capacity measurements. No machine-dependent memory thresholds are enforced.
"""

from __future__ import annotations

import gc
import tracemalloc
from datetime import date

import pytest

from bondforge.enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)
from bondforge.market_data import CurveRegistry, build_curve


REGISTRY_SIZES = (10, 100, 1_000, 5_000)


def _build_registry(size: int) -> CurveRegistry:
    """Create a registry populated with distinct immutable curve snapshots."""
    registry = CurveRegistry()
    for index in range(size):
        registry.add(
            build_curve(
                curve_id=f"USD-MEMORY-{index:05d}",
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
def test_curve_registry_memory_growth(registry_size: int) -> None:
    """Report retained and peak traced allocations for increasing registry sizes."""
    gc.collect()
    tracemalloc.start()
    try:
        baseline_current, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()

        registry = _build_registry(registry_size)
        assert len(registry.list_curves()) == registry_size

        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
        retained_bytes = current_bytes - baseline_current
        peak_growth_bytes = peak_bytes - baseline_current
        bytes_per_curve = retained_bytes / registry_size

        print(
            "CurveRegistry memory: "
            f"size={registry_size}, "
            f"retained_bytes={retained_bytes}, "
            f"peak_growth_bytes={peak_growth_bytes}, "
            f"retained_bytes_per_curve={bytes_per_curve:.2f}"
        )
        assert retained_bytes > 0
        assert peak_growth_bytes >= retained_bytes
    finally:
        tracemalloc.stop()
