"""Numerical-boundary regression tests for pricing, solving, analytics and curves."""

from datetime import UTC, date, datetime

import pytest

from bondforge.analytics import calculate_analytics, solve_yield
from bondforge.calendars import standard_calendar
from bondforge.enums import CurveType, InstrumentType, SolverStatus
from bondforge.exceptions import CalculationError
from bondforge.instruments import Bond
from bondforge.market_data import CurveValidationError, build_curve
from bondforge.pricing import price_bond

CALENDAR = standard_calendar("CUSTOM")
ISSUE = date(2025, 1, 1)


def zero_bond(*, face_value: str = "1000", maturity: date = date(2027, 1, 1)) -> Bond:
    return Bond(
        bond_id="NUMERICAL-ZERO",
        instrument_type=InstrumentType.ZERO_COUPON,
        face_value=face_value,
        coupon_rate="0",
        issue_date=ISSUE,
        maturity_date=maturity,
        coupon_frequency=1,
        day_count="ACT_365_FIXED",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )


@pytest.mark.parametrize(
    ("yield_rate", "compounding"),
    [
        ("-1", "ANNUAL"),
        ("-2", "SEMIANNUAL"),
        ("-4", "QUARTERLY"),
        ("-12", "MONTHLY"),
    ],
)
def test_periodic_compounding_rejects_exact_lower_domain_boundary(
    yield_rate: str, compounding: str
) -> None:
    with pytest.raises(ValueError, match="yield_rate must be greater"):
        price_bond(
            zero_bond(),
            ISSUE,
            yield_rate,
            compounding,
            calendar=CALENDAR,
        )


def test_near_domain_negative_periodic_yield_prices_when_result_is_representable() -> None:
    result = price_bond(
        zero_bond(),
        ISSUE,
        "-0.95",
        "ANNUAL",
        calendar=CALENDAR,
    )
    assert result.unrounded_dirty_price.is_finite()
    assert result.unrounded_dirty_price > 0


def test_periodic_discount_factor_overflow_is_reported_as_calculation_error() -> None:
    long_bond = zero_bond(maturity=date(2125, 1, 1))
    with pytest.raises(CalculationError, match="discount factor overflow"):
        price_bond(
            long_bond,
            ISSUE,
            "-0.9999",
            "ANNUAL",
            calendar=CALENDAR,
        )


def test_continuous_discount_factor_underflow_is_reported_as_calculation_error() -> None:
    long_bond = zero_bond(maturity=date(2125, 1, 1))
    with pytest.raises(CalculationError, match="overflow/underflow"):
        price_bond(
            long_bond,
            ISSUE,
            "10",
            "CONTINUOUS",
            calendar=CALENDAR,
        )


def test_solver_recovers_yield_close_to_periodic_domain_boundary() -> None:
    instrument = zero_bond()
    market = price_bond(
        instrument,
        ISSUE,
        "-0.95",
        "ANNUAL",
        calendar=CALENDAR,
    ).unrounded_dirty_price
    result = solve_yield(
        instrument,
        ISSUE,
        market,
        "ANNUAL",
        calendar=CALENDAR,
    )
    assert result.status is SolverStatus.CONVERGED
    assert result.converged
    assert float(result.yield_rate) == pytest.approx(-0.95, abs=1e-8)


def test_long_dated_analytics_remain_finite_inside_supported_domain() -> None:
    instrument = zero_bond(maturity=date(2075, 1, 1))
    result = calculate_analytics(
        instrument,
        ISSUE,
        "0.03",
        "CONTINUOUS",
        calendar=CALENDAR,
    )
    assert result.macaulay_duration == pytest.approx(18262 / 365, abs=1e-10)
    assert result.modified_duration == pytest.approx(result.macaulay_duration)
    assert result.convexity > 0
    assert result.dv01.is_finite()
    assert result.dv01 < 0


def test_price_scales_linearly_across_face_value_magnitudes() -> None:
    small = price_bond(
        zero_bond(face_value="1000"),
        ISSUE,
        "0.04",
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    large = price_bond(
        zero_bond(face_value="1000000000000"),
        ISSUE,
        "0.04",
        "SEMIANNUAL",
        calendar=CALENDAR,
    )
    assert float(large.unrounded_dirty_price / small.unrounded_dirty_price) == pytest.approx(
        1_000_000_000.0,
        rel=1e-12,
    )


@pytest.mark.parametrize("rate", ["-0.9999", "10"])
def test_zero_rate_curve_rejects_quotes_that_overflow_or_underflow_discount_factors(
    rate: str,
) -> None:
    with pytest.raises(CurveValidationError):
        build_curve(
            curve_id="EXTREME-ZERO-RATE",
            currency="USD",
            valuation_date=ISSUE,
            curve_type=CurveType.ZERO_RATES,
            nodes=[("1Y", rate), ("100Y", rate)],
            day_count="ACT_365_FIXED",
            interpolation="LINEAR_ZERO",
            compounding="ANNUAL" if rate.startswith("-") else "CONTINUOUS",
            source="NUMERICAL-TEST",
            timestamp=datetime(2025, 1, 1, tzinfo=UTC),
        )
