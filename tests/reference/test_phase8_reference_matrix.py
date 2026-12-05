"""Expanded QuantLib reference matrices for pricing, curves, and analytics."""

from __future__ import annotations

from datetime import date

import pytest

ql = pytest.importorskip("QuantLib")

from bondforge.analytics import calculate_analytics  # noqa: E402
from bondforge.calendars import standard_calendar  # noqa: E402
from bondforge.enums import CurveType, InstrumentType  # noqa: E402
from bondforge.instruments import Bond  # noqa: E402
from bondforge.market_data import CurveRegistry, build_curve  # noqa: E402
from bondforge.pricing import price_bond, price_bond_from_curve  # noqa: E402


CALENDAR = standard_calendar("CUSTOM")
ISSUE = date(2025, 1, 15)
MATURITY = date(2029, 1, 15)


def _qdate(value: date):
    return ql.Date(value.day, value.month, value.year)


def _fixed_bond(
    *,
    coupon_rate: str = "0.05",
    frequency: int = 2,
    day_count: str = "ACT_365_FIXED",
) -> Bond:
    return Bond(
        bond_id="QL-MATRIX",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value="1000",
        coupon_rate=coupon_rate,
        issue_date=ISSUE,
        maturity_date=MATURITY,
        coupon_frequency=frequency,
        day_count=day_count,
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
        ("0.025", "ANNUAL", ql.Compounded, ql.Annual),
        ("0.055", "SEMIANNUAL", ql.Compounded, ql.Semiannual),
        ("0.045", "CONTINUOUS", ql.Continuous, ql.Annual),
    ],
)
def test_fixed_rate_dirty_price_matches_quantlib_reference_matrix(
    coupon_frequency: int,
    ql_frequency: int,
    yield_rate: str,
    compounding: str,
    ql_compounding: int,
    ql_compounding_frequency: int,
) -> None:
    instrument = _fixed_bond(frequency=coupon_frequency)
    ours = price_bond(
        instrument,
        ISSUE,
        yield_rate,
        compounding,
        calendar=CALENDAR,
    )

    ql_schedule = ql.Schedule(
        _qdate(ISSUE),
        _qdate(MATURITY),
        ql.Period(ql_frequency),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    day_counter = ql.Actual365Fixed()
    reference = ql.FixedRateBond(
        0,
        1000.0,
        ql_schedule,
        [float(instrument.coupon_rate)],
        day_counter,
        ql.Unadjusted,
        100.0,
        _qdate(ISSUE),
    )
    expected_per_100 = reference.dirtyPrice(
        float(yield_rate),
        day_counter,
        ql_compounding,
        ql_compounding_frequency,
        _qdate(ISSUE),
    )
    assert float(ours.dirty_price) / 10.0 == pytest.approx(expected_per_100, abs=0.01)


@pytest.mark.parametrize(
    ("yield_rate", "compounding", "ql_compounding", "ql_frequency"),
    [
        ("0.025", "ANNUAL", ql.Compounded, ql.Annual),
        ("0.055", "SEMIANNUAL", ql.Compounded, ql.Semiannual),
        ("0.045", "CONTINUOUS", ql.Continuous, ql.Annual),
    ],
)
def test_duration_and_convexity_match_quantlib_reference_matrix(
    yield_rate: str,
    compounding: str,
    ql_compounding: int,
    ql_frequency: int,
) -> None:
    instrument = _fixed_bond(frequency=2)
    ours = calculate_analytics(
        instrument,
        ISSUE,
        yield_rate,
        compounding,
        calendar=CALENDAR,
    )

    ql.Settings.instance().evaluationDate = _qdate(ISSUE)
    schedule = ql.Schedule(
        _qdate(ISSUE),
        _qdate(MATURITY),
        ql.Period(ql.Semiannual),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    day_counter = ql.Actual365Fixed()
    reference = ql.FixedRateBond(
        0,
        1000.0,
        schedule,
        [0.05],
        day_counter,
        ql.Unadjusted,
        100.0,
        _qdate(ISSUE),
    )
    expected_duration = ql.BondFunctions.duration(
        reference,
        float(yield_rate),
        day_counter,
        ql_compounding,
        ql_frequency,
        ql.Duration.Macaulay,
        _qdate(ISSUE),
    )
    expected_convexity = ql.BondFunctions.convexity(
        reference,
        float(yield_rate),
        day_counter,
        ql_compounding,
        ql_frequency,
        _qdate(ISSUE),
    )

    assert ours.macaulay_duration == pytest.approx(expected_duration, abs=1e-8)
    assert ours.convexity == pytest.approx(expected_convexity, abs=1e-8)


def test_curve_based_zero_coupon_price_matches_quantlib_discount_curve() -> None:
    valuation = date(2025, 1, 1)
    settlement = date(2025, 7, 1)
    maturity = date(2027, 1, 1)
    instrument = Bond(
        bond_id="QL-CURVE-ZERO",
        instrument_type=InstrumentType.ZERO_COUPON,
        face_value="1000",
        coupon_rate="0",
        issue_date=valuation,
        maturity_date=maturity,
        coupon_frequency=1,
        day_count="ACT_365_FIXED",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )
    curve = build_curve(
        curve_id="QL-DF-REFERENCE",
        currency="USD",
        valuation_date=valuation,
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "0.97"), ("3Y", "0.90")],
        day_count="ACT_365_FIXED",
        interpolation="LOG_LINEAR_DF",
    )
    registry = CurveRegistry()
    registry.add(curve)
    ours = price_bond_from_curve(
        instrument,
        settlement,
        "QL-DF-REFERENCE",
        curve_registry=registry,
        calendar=CALENDAR,
    )

    reference = ql.DiscountCurve(
        [
            _qdate(valuation),
            ql.Date(1, 1, 2026),
            ql.Date(1, 1, 2028),
        ],
        [1.0, 0.97, 0.90],
        ql.Actual365Fixed(),
        ql.NullCalendar(),
    )
    expected = (
        1000.0
        * reference.discount(_qdate(maturity))
        / reference.discount(_qdate(settlement))
    )
    assert float(ours.dirty_price) == pytest.approx(expected, abs=0.01)
