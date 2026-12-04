from datetime import date  # noqa: I001

import pytest

from bondforge.calendars import standard_calendar
from bondforge.enums import CompoundingFrequency, InstrumentType
from bondforge.instruments import Bond
from bondforge.pricing import price_bond


ql = pytest.importorskip("QuantLib")
CALENDAR = standard_calendar("CUSTOM")


def test_fixed_rate_dirty_price_matches_quantlib():
    issue = date(2025, 1, 15)
    maturity = date(2027, 1, 15)
    settlement = date(2025, 4, 15)
    bond = Bond(
        bond_id="QL-FIXED",
        instrument_type=InstrumentType.FIXED_RATE,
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
    result = price_bond(
        bond, settlement, "0.06", CompoundingFrequency.SEMIANNUAL, calendar=CALENDAR
    )

    ql_issue = ql.Date(issue.day, issue.month, issue.year)
    ql_maturity = ql.Date(maturity.day, maturity.month, maturity.year)
    ql_settlement = ql.Date(settlement.day, settlement.month, settlement.year)
    ql_calendar = ql.NullCalendar()
    ql_schedule = ql.Schedule(
        ql_issue,
        ql_maturity,
        ql.Period(ql.Semiannual),
        ql_calendar,
        ql.Unadjusted,
        ql.Unadjusted,
        ql.DateGeneration.Backward,
        False,
    )
    day_counter = ql.ActualActual(ql.ActualActual.ISMA)
    reference = ql.FixedRateBond(
        0,
        1000.0,
        ql_schedule,
        [0.05],
        day_counter,
        ql.Unadjusted,
        100.0,
        ql_issue,
    )
    ql_dirty_per_100 = reference.dirtyPrice(
        0.06, day_counter, ql.Compounded, ql.Semiannual, ql_settlement
    )
    bondforge_dirty_per_100 = float(result.dirty_price) / 10.0
    assert bondforge_dirty_per_100 == pytest.approx(ql_dirty_per_100, abs=0.01)


def test_zero_coupon_dirty_price_matches_quantlib():
    issue = date(2025, 1, 15)
    maturity = date(2027, 1, 15)
    settlement = date(2025, 4, 15)
    bond = Bond(
        bond_id="QL-ZERO",
        instrument_type=InstrumentType.ZERO_COUPON,
        face_value="1000",
        coupon_rate="0",
        issue_date=issue,
        maturity_date=maturity,
        coupon_frequency=1,
        day_count="ACT_365_FIXED",
        business_day_convention="UNADJUSTED",
        calendar="CUSTOM",
        currency="USD",
    )
    result = price_bond(
        bond, settlement, "0.04", CompoundingFrequency.ANNUAL, calendar=CALENDAR
    )

    ql_issue = ql.Date(issue.day, issue.month, issue.year)
    ql_maturity = ql.Date(maturity.day, maturity.month, maturity.year)
    ql_settlement = ql.Date(settlement.day, settlement.month, settlement.year)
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
    ql_dirty_per_100 = reference.dirtyPrice(
        0.04, day_counter, ql.Compounded, ql.Annual, ql_settlement
    )
    bondforge_dirty_per_100 = float(result.dirty_price) / 10.0
    assert bondforge_dirty_per_100 == pytest.approx(ql_dirty_per_100, abs=0.01)
