from datetime import date

import pytest

from bondforge.calendars import HolidayCalendar, adjust_business_day, standard_calendar
from bondforge.enums import BusinessDayConvention, CalendarCode


def test_weekends_are_not_business_days() -> None:
    calendar = standard_calendar(CalendarCode.CUSTOM)
    assert not calendar.is_business_day(date(2026, 12, 5))
    assert not calendar.is_business_day(date(2026, 12, 6))
    assert calendar.is_business_day(date(2026, 12, 7))


def test_injected_holiday_is_not_business_day() -> None:
    holiday = date(2026, 12, 25)
    calendar = standard_calendar("US", holidays=[holiday])
    assert not calendar.is_business_day(holiday)


def test_following_and_preceding() -> None:
    calendar = standard_calendar("CUSTOM", holidays=[date(2026, 12, 25)])
    assert calendar.following(date(2026, 12, 25)) == date(2026, 12, 28)
    assert calendar.preceding(date(2026, 12, 25)) == date(2026, 12, 24)


def test_modified_following_falls_back_across_month_end() -> None:
    calendar = standard_calendar("CUSTOM")
    assert adjust_business_day(
        date(2027, 7, 31), BusinessDayConvention.MODIFIED_FOLLOWING, calendar
    ) == date(2027, 7, 30)


def test_modified_following_uses_following_within_month() -> None:
    calendar = standard_calendar("CUSTOM")
    assert adjust_business_day(
        date(2026, 7, 30), BusinessDayConvention.MODIFIED_FOLLOWING, calendar
    ) == date(2026, 7, 30)


def test_subtract_business_days_skips_weekends_and_holidays() -> None:
    calendar = standard_calendar("CUSTOM", holidays=[date(2026, 12, 25)])
    assert calendar.subtract_business_days(date(2026, 12, 28), 1) == date(2026, 12, 24)
    assert calendar.subtract_business_days(date(2026, 12, 28), 2) == date(2026, 12, 23)


def test_invalid_weekend_day_rejected() -> None:
    with pytest.raises(ValueError):
        HolidayCalendar(CalendarCode.CUSTOM, weekend_days=frozenset({7}))
