"""Optional schedule date comparisons against QuantLib."""

from datetime import date

import pytest

ql = pytest.importorskip("QuantLib")

from bondforge.calendars import standard_calendar
from bondforge.enums import DayCountConvention, GenerationMode
from bondforge.schedule import generate_coupon_schedule


@pytest.mark.parametrize(
    ("issue", "maturity", "frequency", "mode"),
    [
        (date(2025, 1, 15), date(2027, 1, 15), 2, GenerationMode.BACKWARD),
        (date(2025, 1, 31), date(2027, 1, 31), 4, GenerationMode.BACKWARD),
        (date(2025, 1, 15), date(2027, 1, 15), 4, GenerationMode.FORWARD),
    ],
)
def test_regular_schedule_dates_match_quantlib(issue, maturity, frequency, mode) -> None:
    ql_frequency = {1: ql.Period.Annual, 2: ql.Period.Semiannual, 4: ql.Period.Quarterly, 12: ql.Period.Monthly}[frequency]
    ql_mode = ql.DateGeneration.Backward if mode is GenerationMode.BACKWARD else ql.DateGeneration.Forward
    ql_schedule = ql.Schedule(
        ql.Date(issue.day, issue.month, issue.year),
        ql.Date(maturity.day, maturity.month, maturity.year),
        ql.Period(ql_frequency),
        ql.NullCalendar(),
        ql.Unadjusted,
        ql.Unadjusted,
        ql_mode,
        False,
    )
    expected = [date(item.year(), item.month(), item.dayOfMonth()) for item in ql_schedule]
    schedule = generate_coupon_schedule(
        bond_id="QL-REF",
        issue_date=issue,
        maturity_date=maturity,
        frequency=frequency,
        coupon_rate="0.05",
        face_value="1000",
        day_count=DayCountConvention.ACT_360,
        calendar=standard_calendar("CUSTOM"),
        generation_mode=mode,
    )
    actual = [schedule.contractual_periods[0].accrual_start_date] + [
        period.accrual_end_date for period in schedule.contractual_periods
    ]
    assert actual == expected
