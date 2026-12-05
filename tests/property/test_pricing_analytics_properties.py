"""Hypothesis properties for yield pricing and risk analytics."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from bondforge.analytics import calculate_analytics, solve_yield
from bondforge.calendars import standard_calendar
from bondforge.enums import InstrumentType, SolverStatus
from bondforge.instruments import Bond
from bondforge.pricing import price_bond

CALENDAR = standard_calendar("CUSTOM")
SETTLEMENT = date(2025, 1, 15)
MATURITY = date(2030, 1, 15)


def _bond(face_value: int, coupon_rate: Decimal) -> Bond:
    return Bond(
        bond_id="PROPERTY-BOND",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value=Decimal(face_value),
        coupon_rate=coupon_rate,
        issue_date=SETTLEMENT,
        maturity_date=MATURITY,
        coupon_frequency=2,
        day_count="ACT_365_FIXED",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )


@settings(max_examples=60, deadline=None)
@given(
    face_value=st.integers(min_value=100, max_value=100_000),
    coupon_rate=st.decimals(
        min_value=Decimal("0.001"),
        max_value=Decimal("0.15"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
    lower_yield=st.decimals(
        min_value=Decimal("-0.005"),
        max_value=Decimal("0.15"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
    yield_spread=st.decimals(
        min_value=Decimal("0.001"),
        max_value=Decimal("0.10"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_positive_cashflow_price_is_strictly_decreasing_in_yield(
    face_value: int,
    coupon_rate: Decimal,
    lower_yield: Decimal,
    yield_spread: Decimal,
) -> None:
    """For positive cash flows, increasing yield strictly decreases dirty price."""
    instrument = _bond(face_value, coupon_rate)
    low = price_bond(instrument, SETTLEMENT, lower_yield, "SEMIANNUAL", calendar=CALENDAR)
    high = price_bond(
        instrument,
        SETTLEMENT,
        lower_yield + yield_spread,
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    assert high.unrounded_dirty_price < low.unrounded_dirty_price


@settings(max_examples=60, deadline=None)
@given(
    face_value=st.integers(min_value=100, max_value=100_000),
    coupon_rate=st.decimals(
        min_value=Decimal("0.001"),
        max_value=Decimal("0.15"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
    yield_rate=st.decimals(
        min_value=Decimal("-0.005"),
        max_value=Decimal("0.20"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_reported_dirty_clean_accrued_identity_and_principal_conservation(
    face_value: int,
    coupon_rate: Decimal,
    yield_rate: Decimal,
) -> None:
    """Reported accounting identity and principal repayment hold for generated bonds."""
    instrument = _bond(face_value, coupon_rate)
    result = price_bond(instrument, SETTLEMENT, yield_rate, "SEMIANNUAL", calendar=CALENDAR)

    assert result.dirty_price == result.clean_price + result.accrued_interest
    assert sum((flow.principal_amount for flow in result.cash_flows), Decimal(0)) == Decimal(
        face_value
    )
    principal_flows = [flow for flow in result.cash_flows if flow.principal_amount > 0]
    assert len(principal_flows) == 1
    assert principal_flows[0].payment_date == MATURITY


@settings(max_examples=40, deadline=None)
@given(
    face_value=st.integers(min_value=100, max_value=50_000),
    coupon_rate=st.decimals(
        min_value=Decimal("0.005"),
        max_value=Decimal("0.12"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
    yield_rate=st.decimals(
        min_value=Decimal("0.001"),
        max_value=Decimal("0.15"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_yield_solver_round_trips_generated_price(
    face_value: int,
    coupon_rate: Decimal,
    yield_rate: Decimal,
) -> None:
    """A generated in-domain yield is recovered from its own unrounded dirty price."""
    instrument = _bond(face_value, coupon_rate)
    market_price = price_bond(
        instrument, SETTLEMENT, yield_rate, "SEMIANNUAL", calendar=CALENDAR
    ).unrounded_dirty_price

    solved = solve_yield(instrument, SETTLEMENT, market_price, "SEMIANNUAL", calendar=CALENDAR)

    assert solved.status is SolverStatus.CONVERGED
    assert solved.converged
    assert float(solved.yield_rate) == pytest.approx(float(yield_rate), abs=1e-8)


@settings(max_examples=40, deadline=None)
@given(
    face_value=st.integers(min_value=100, max_value=50_000),
    coupon_rate=st.decimals(
        min_value=Decimal("0.005"),
        max_value=Decimal("0.12"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
    yield_rate=st.decimals(
        min_value=Decimal("0.001"),
        max_value=Decimal("0.15"),
        places=3,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_positive_cashflow_bond_analytics_have_expected_signs(
    face_value: int,
    coupon_rate: Decimal,
    yield_rate: Decimal,
) -> None:
    """Duration and convexity are positive; signed DV01 is negative."""
    result = calculate_analytics(
        _bond(face_value, coupon_rate),
        SETTLEMENT,
        yield_rate,
        "SEMIANNUAL",
        calendar=CALENDAR,
    )

    assert result.macaulay_duration > 0
    assert result.modified_duration > 0
    assert result.convexity > 0
    assert result.dv01 < 0
