"""Holiday calendar primitives and business-day adjustment.

Calendar data is injected rather than guessed: callers supply authoritative
holiday dates for US, UK, TARGET, or CUSTOM calendars. All calendars default
to Saturday/Sunday weekends.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .enums import BusinessDayConvention, CalendarCode


@dataclass(frozen=True, slots=True)
class HolidayCalendar:
    """Immutable business-day calendar."""

    code: CalendarCode
    holidays: frozenset[date] = frozenset()
    weekend_days: frozenset[int] = frozenset({5, 6})
    name: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, CalendarCode):
            object.__setattr__(self, "code", CalendarCode(self.code))
        if any(type(day) is not int or day < 0 or day > 6 for day in self.weekend_days):
            raise ValueError("weekend_days must contain weekday numbers from 0 to 6")
        if any(not isinstance(day, date) or isinstance(day, datetime) for day in self.holidays):
            raise TypeError("holidays must contain datetime.date values")

    def is_business_day(self, value: date) -> bool:
        _validate_date(value)
        return value.weekday() not in self.weekend_days and value not in self.holidays

    def following(self, value: date) -> date:
        _validate_date(value)
        result = value
        while not self.is_business_day(result):
            result += timedelta(days=1)
        return result

    def preceding(self, value: date) -> date:
        _validate_date(value)
        result = value
        while not self.is_business_day(result):
            result -= timedelta(days=1)
        return result

    def subtract_business_days(self, value: date, days: int) -> date:
        _validate_date(value)
        if type(days) is not int or days < 0:
            raise ValueError("days must be a non-negative integer")
        result = value
        remaining = days
        while remaining:
            result -= timedelta(days=1)
            if self.is_business_day(result):
                remaining -= 1
        return result


def _validate_date(value: date) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError("value must be datetime.date, not datetime")


def standard_calendar(
    code: CalendarCode | str,
    *,
    holidays: Iterable[date] = (),
    weekend_days: Iterable[int] = (5, 6),
) -> HolidayCalendar:
    """Create a named calendar with caller-supplied authoritative holidays.

    The package deliberately does not ship an incomplete holiday table. A
    weekend-only calendar is useful for tests, but production callers should
    provide the relevant official holiday set.
    """
    selected = code if isinstance(code, CalendarCode) else CalendarCode(code)
    if selected is CalendarCode.CUSTOM:
        name = "Custom"
    else:
        name = {
            CalendarCode.US: "United States",
            CalendarCode.UK: "United Kingdom",
            CalendarCode.TARGET: "TARGET",
        }[selected]
    return HolidayCalendar(
        code=selected,
        holidays=frozenset(holidays),
        weekend_days=frozenset(weekend_days),
        name=name,
    )


def adjust_business_day(
    value: date,
    convention: BusinessDayConvention | str,
    calendar: HolidayCalendar,
) -> date:
    """Apply Following, Modified Following, or Preceding."""
    _validate_date(value)
    if not isinstance(calendar, HolidayCalendar):
        raise TypeError("calendar must be a HolidayCalendar")
    try:
        selected = (
            convention
            if isinstance(convention, BusinessDayConvention)
            else BusinessDayConvention(convention)
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(f"unsupported business-day convention: {convention!r}") from exc

    if calendar.is_business_day(value):
        return value
    if selected is BusinessDayConvention.PRECEDING:
        return calendar.preceding(value)
    following = calendar.following(value)
    if selected is BusinessDayConvention.MODIFIED_FOLLOWING and following.month != value.month:
        return calendar.preceding(value)
    return following
