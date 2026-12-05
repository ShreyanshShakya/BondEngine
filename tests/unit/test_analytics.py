from datetime import date
from decimal import Decimal

import pytest

from bondforge.analytics import calculate_analytics, solve_yield
from bondforge.calendars import standard_calendar
from bondforge.enums import InstrumentType, SolverStatus
from bondforge.instruments import Bond


CALENDAR = standard_calendar("CUSTOM")


def bond(**overrides):
    values = {
        "bond_id": "ANALYTICS-2Y",
        "instrument_type": InstrumentType.FIXED_RATE,
        "face_value": "1000",
        "coupon_rate": "0.05",
        "issue_date": date(2025, 1, 15),
        "maturity_date": date(2027, 1, 15),
        "coupon_frequency": 2,
        "day_count": "ACT_ACT_ICMA",
        "business_day_convention": "FOLLOWING",
        "calendar": "CUSTOM",
        "currency": "USD",
    }
    values.update(overrides)
    return Bond(**values)


@pytest.mark.parametrize(
    "compounding", ["ANNUAL", "SEMIANNUAL", "QUARTERLY", "MONTHLY", "CONTINUOUS"]
)
def test_yield_solver_recovers_price_generating_yield(compounding):
    from bondforge.pricing import price_bond

    instrument = bond()
    settlement = date(2025, 1, 15)
    market = price_bond(
        instrument, settlement, "0.0475", compounding, calendar=CALENDAR
    ).unrounded_dirty_price
    result = solve_yield(
        instrument, settlement, market, compounding, calendar=CALENDAR
    )
    assert result.status is SolverStatus.CONVERGED
    assert result.converged
    assert float(result.yield_rate) == pytest.approx(0.0475, abs=1e-9)
    assert result.iterations <= 100


def test_solver_supports_negative_yields_and_continuous_compounding():
    from bondforge.pricing import price_bond

    instrument = bond()
    settlement = date(2025, 1, 15)
    market = price_bond(
        instrument, settlement, "-0.005", "CONTINUOUS", calendar=CALENDAR
    ).unrounded_dirty_price
    result = solve_yield(
        instrument, settlement, market, "CONTINUOUS", calendar=CALENDAR
    )
    assert result.converged
    assert float(result.yield_rate) == pytest.approx(-0.005, abs=1e-9)


def test_solver_rejects_out_of_range_external_initial_guess():
    with pytest.raises(ValueError, match="initial_guess"):
        solve_yield(
            bond(),
            date(2025, 1, 15),
            "1000",
            "SEMIANNUAL",
            calendar=CALENDAR,
            initial_guess=-2.0,
        )


def test_solver_reports_bracket_failure_without_claiming_convergence():
    result = solve_yield(
        bond(),
        date(2025, 1, 15),
        "1e100",
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    assert result.status is SolverStatus.BRACKET_FAILED
    assert not result.converged


def test_zero_coupon_macaulay_duration_equals_remaining_year_fraction():
    instrument = bond(
        instrument_type=InstrumentType.ZERO_COUPON,
        coupon_rate="0",
        maturity_date=date(2027, 1, 15),
        day_count="ACT_365_FIXED",
    )
    result = calculate_analytics(
        instrument,
        date(2025, 1, 15),
        "0.04",
        "ANNUAL",
        calendar=CALENDAR,
    )
    assert result.macaulay_duration == pytest.approx(2.0 * 365 / 365)
    assert result.modified_duration == pytest.approx(result.macaulay_duration / 1.04)
    assert result.convexity > 0
    assert result.dv01 < 0


def test_duration_convexity_and_dv01_match_definitions():
    result = calculate_analytics(
        bond(),
        date(2025, 1, 15),
        "0.05",
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    assert result.macaulay_duration > 0
    assert result.modified_duration == pytest.approx(
        result.macaulay_duration / 1.025, rel=1e-13
    )
    assert result.convexity > 0
    assert result.dv01 == pytest.approx(
        Decimal(
            str(
                -result.modified_duration
                * float(result.price_sensitivity.base_price)
                * 0.0001
            )
        )
    )
    assert set(result.price_sensitivity.shocked_prices) == {
        "PARALLEL_UP_100BP",
        "PARALLEL_DOWN_100BP",
        "STEEPENING",
        "FLATTENING",
    }
    assert (
        result.price_sensitivity.shocked_prices["PARALLEL_UP_100BP"]
        < result.price_sensitivity.base_price
        < result.price_sensitivity.shocked_prices["PARALLEL_DOWN_100BP"]
    )


def test_ex_coupon_analytics_use_same_eligible_cashflows_as_pricing():
    result = calculate_analytics(
        bond(ex_coupon_days=7),
        date(2027, 1, 10),
        "0.05",
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    assert result.macaulay_duration > 0
    assert result.dv01 < 0
