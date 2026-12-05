"""QuantLib 1.44 reference checks for Phase 4 risk measures."""

from datetime import date

import pytest

ql = pytest.importorskip("QuantLib")

from bondforge.analytics import calculate_analytics  # noqa: E402
from bondforge.calendars import standard_calendar  # noqa: E402
from bondforge.instruments import Bond  # noqa: E402


def qdate(value: date):
    return ql.Date(value.day, value.month, value.year)


def test_fixed_rate_duration_and_convexity_match_quantlib():
    issue = date(2025, 1, 15)
    maturity = date(2027, 1, 15)
    settlement = issue
    yield_rate = 0.05
    instrument = Bond(
        bond_id="QL-ANALYTICS",
        instrument_type="FIXED_RATE",
        face_value="1000",
        coupon_rate="0.05",
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=2,
        day_count="ACT_ACT_ICMA",
        business_day_convention="FOLLOWING",
        calendar="CUSTOM",
        currency="USD",
    )
    ours = calculate_analytics(
        instrument,
        settlement,
        str(yield_rate),
        "SEMIANNUAL",
        calendar=standard_calendar("CUSTOM"),
    )

    ql.Settings.instance().evaluationDate = qdate(issue)
    schedule = ql.Schedule(
        qdate(issue),
        qdate(maturity),
        ql.Period(ql.Semiannual),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    day_counter = ql.ActualActual(ql.ActualActual.ISMA)
    reference = ql.FixedRateBond(
        0,
        1000.0,
        schedule,
        [0.05],
        day_counter,
        ql.Unadjusted,
        100.0,
        qdate(issue),
    )
    ql_macaulay = ql.BondFunctions.duration(
        reference,
        yield_rate,
        day_counter,
        ql.Compounded,
        ql.Semiannual,
        ql.Duration.Macaulay,
        False,
        qdate(settlement),
        qdate(settlement),
    )
    ql_convexity = ql.BondFunctions.convexity(
        reference,
        yield_rate,
        day_counter,
        ql.Compounded,
        ql.Semiannual,
        False,
        qdate(settlement),
        qdate(settlement),
    )
    assert ours.macaulay_duration == pytest.approx(ql_macaulay, abs=1e-8)
    assert ours.convexity == pytest.approx(ql_convexity, abs=1e-8)
