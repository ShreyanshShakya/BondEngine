from datetime import date  # noqa: I001

import pytest

from bondforge.enums import CurveType
from bondforge.market_data import build_curve


ql = pytest.importorskip("QuantLib")
VALUATION = date(2025, 1, 1)
PILLAR_DATES = [
    ql.Date(1, 1, 2025),
    ql.Date(1, 1, 2026),
    ql.Date(1, 1, 2027),
    ql.Date(1, 1, 2030),
]
DAY_COUNTER = ql.Actual365Fixed()
CALENDAR = ql.NullCalendar()


def test_linear_zero_interpolation_matches_quantlib():
    rates = [0.03, 0.03, 0.035, 0.04]
    curve = build_curve(
        curve_id="QL-ZERO-LINEAR",
        currency="USD",
        valuation_date=VALUATION,
        curve_type=CurveType.ZERO_RATES,
        nodes=[("1Y", "0.03"), ("2Y", "0.035"), ("5Y", "0.04")],
        day_count="ACT_365_FIXED",
        interpolation="LINEAR_ZERO",
        compounding="CONTINUOUS",
    )
    reference = ql.ZeroCurve(
        PILLAR_DATES,
        rates,
        DAY_COUNTER,
        CALENDAR,
        ql.Linear(),
        ql.Continuous,
        ql.Annual,
    )
    assert curve.discount_factor(1.5) == pytest.approx(reference.discount(1.5), abs=1e-12)


def test_log_linear_discount_interpolation_matches_quantlib():
    dfs = [1.0, 0.97, 0.93, 0.82]
    curve = build_curve(
        curve_id="QL-DF-LOG",
        currency="USD",
        valuation_date=VALUATION,
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "0.97"), ("2Y", "0.93"), ("5Y", "0.82")],
        day_count="ACT_365_FIXED",
        interpolation="LOG_LINEAR_DF",
    )
    reference = ql.DiscountCurve(PILLAR_DATES, dfs, DAY_COUNTER, CALENDAR)
    assert curve.discount_factor(1.5) == pytest.approx(reference.discount(1.5), abs=1e-12)


def test_linear_discount_interpolation_matches_quantlib():
    dfs = [1.0, 0.97, 0.93, 0.82]
    curve = build_curve(
        curve_id="QL-DF-LINEAR",
        currency="USD",
        valuation_date=VALUATION,
        curve_type=CurveType.DISCOUNT_FACTORS,
        nodes=[("1Y", "0.97"), ("2Y", "0.93"), ("5Y", "0.82")],
        day_count="ACT_365_FIXED",
        interpolation="LINEAR_DF",
    )
    times = [DAY_COUNTER.yearFraction(PILLAR_DATES[0], pillar) for pillar in PILLAR_DATES]
    reference = ql.LinearInterpolation(times, dfs)
    assert curve.discount_factor(1.5) == pytest.approx(reference(1.5), abs=1e-12)


def test_cubic_zero_interpolation_matches_quantlib():
    rates = [0.03, 0.03, 0.035, 0.04]
    curve = build_curve(
        curve_id="QL-ZERO-CUBIC",
        currency="USD",
        valuation_date=VALUATION,
        curve_type=CurveType.ZERO_RATES,
        nodes=[("1Y", "0.03"), ("2Y", "0.035"), ("5Y", "0.04")],
        day_count="ACT_365_FIXED",
        interpolation="CUBIC_SPLINE",
        compounding="CONTINUOUS",
    )
    times = [DAY_COUNTER.yearFraction(PILLAR_DATES[0], pillar) for pillar in PILLAR_DATES]
    reference = ql.CubicInterpolation(
        times,
        rates,
        ql.CubicInterpolation.Spline,
        False,
        ql.CubicInterpolation.SecondDerivative,
        0.0,
        ql.CubicInterpolation.SecondDerivative,
        0.0,
    )
    reference_df = __import__("math").exp(-reference(1.5) * 1.5)
    assert curve.discount_factor(1.5) == pytest.approx(reference_df, abs=1e-10)
