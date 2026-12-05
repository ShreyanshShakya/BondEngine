"""Independent QuantLib oracle checks for yield-solver recovery."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

ql = pytest.importorskip("QuantLib")

from bondforge.analytics import solve_yield  # noqa: E402
from bondforge.calendars import standard_calendar  # noqa: E402
from bondforge.enums import InstrumentType, SolverStatus  # noqa: E402
from bondforge.instruments import Bond  # noqa: E402

CALENDAR = standard_calendar("CUSTOM", weekend_days=())
ISSUE = date(2025, 1, 15)
MATURITY = date(2029, 1, 15)


def _qdate(value: date):
    return ql.Date(value.day, value.month, value.year)


def _fixed_bond(frequency: int) -> Bond:
    return Bond(
        bond_id=f"QL-SOLVER-{frequency}",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value="1000",
        coupon_rate="0.05",
        issue_date=ISSUE,
        maturity_date=MATURITY,
        coupon_frequency=frequency,
        day_count="ACT_ACT_ICMA",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )


@pytest.mark.parametrize(
    ("coupon_frequency", "ql_frequency"),
    [
        (1, ql.Annual),
        (2, ql.Semiannual),
        (4, ql.Quarterly),
        (12, ql.Monthly),
    ],
)
@pytest.mark.parametrize(
    ("yield_rate", "compounding", "ql_compounding", "ql_compounding_frequency"),
    [
        ("0.045", "ANNUAL", ql.Compounded, ql.Annual),
        ("0.045", "SEMIANNUAL", ql.Compounded, ql.Semiannual),
        ("0.045", "QUARTERLY", ql.Compounded, ql.Quarterly),
        ("0.045", "MONTHLY", ql.Compounded, ql.Monthly),
        ("0.045", "CONTINUOUS", ql.Continuous, ql.Annual),
        ("-0.005", "ANNUAL", ql.Compounded, ql.Annual),
        ("-0.005", "SEMIANNUAL", ql.Compounded, ql.Semiannual),
        ("-0.005", "QUARTERLY", ql.Compounded, ql.Quarterly),
        ("-0.005", "MONTHLY", ql.Compounded, ql.Monthly),
        ("-0.005", "CONTINUOUS", ql.Continuous, ql.Annual),
    ],
)
def test_yield_solver_recovers_quantlib_generated_market_yield(
    coupon_frequency: int,
    ql_frequency: int,
    yield_rate: str,
    compounding: str,
    ql_compounding: int,
    ql_compounding_frequency: int,
) -> None:
    """Use QuantLib-generated dirty prices as an independent solver oracle."""
    instrument = _fixed_bond(coupon_frequency)
    ql_issue = _qdate(ISSUE)
    ql_maturity = _qdate(MATURITY)
    schedule = ql.Schedule(
        ql_issue,
        ql_maturity,
        ql.Period(ql_frequency),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    day_counter = ql.ActualActual(ql.ActualActual.ISMA, schedule)
    reference = ql.FixedRateBond(
        0,
        1000.0,
        schedule,
        [0.05],
        day_counter,
        ql.Unadjusted,
        100.0,
        ql_issue,
    )
    quantlib_dirty_per_100 = reference.dirtyPrice(
        float(yield_rate),
        day_counter,
        ql_compounding,
        ql_compounding_frequency,
        ql_issue,
    )
    market_dirty_price = Decimal(str(quantlib_dirty_per_100 * 10.0))

    result = solve_yield(
        instrument,
        ISSUE,
        market_dirty_price,
        compounding,
        calendar=CALENDAR,
    )

    assert result.status is SolverStatus.CONVERGED
    assert result.converged
    assert float(result.yield_rate) == pytest.approx(float(yield_rate), abs=1e-8)
    assert abs(result.final_residual) <= max(1e-8, float(market_dirty_price) * 1e-10)


def test_zero_coupon_yield_solver_recovers_quantlib_generated_yield() -> None:
    """Validate the zero-coupon solver path against QuantLib's independent price."""
    maturity = date(2028, 1, 15)
    instrument = Bond(
        bond_id="QL-SOLVER-ZERO",
        instrument_type=InstrumentType.ZERO_COUPON,
        face_value="1000",
        coupon_rate="0",
        issue_date=ISSUE,
        maturity_date=maturity,
        coupon_frequency=1,
        day_count="ACT_365_FIXED",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )
    ql_issue = _qdate(ISSUE)
    ql_maturity = _qdate(maturity)
    reference = ql.ZeroCouponBond(
        0,
        ql.NullCalendar(),
        1000.0,
        ql_maturity,
        ql.Unadjusted,
        100.0,
        ql_issue,
    )
    day_counter = ql.Actual365Fixed()
    yield_rate = -0.01
    quantlib_dirty_per_100 = reference.dirtyPrice(
        yield_rate,
        day_counter,
        ql.Compounded,
        ql.Annual,
        ql_issue,
    )
    market_dirty_price = Decimal(str(quantlib_dirty_per_100 * 10.0))

    result = solve_yield(
        instrument,
        ISSUE,
        market_dirty_price,
        "ANNUAL",
        calendar=CALENDAR,
    )

    assert result.status is SolverStatus.CONVERGED
    assert result.converged
    assert float(result.yield_rate) == pytest.approx(yield_rate, abs=1e-8)
