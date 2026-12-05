"""Holiday calendar primitives and business-day adjustment.

Weekend-only calendars remain available for development and custom injection.
The official_calendar factory loads bounded, source-attributed market datasets.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from importlib.resources import files
from typing import Any

from .enums import BusinessDayConvention, CalendarCode


class CalendarDataRangeError(ValueError):
    """Raised when a date falls outside a bundled calendar dataset's coverage."""


@dataclass(frozen=True, slots=True)
class HolidayCalendar:
    """Immutable business-day calendar."""

    code: CalendarCode
    holidays: frozenset[date] = frozenset()
    weekend_days: frozenset[int] = frozenset({5, 6})
    name: str | None = None
    valid_from: date | None = None
    valid_through: date | None = None
    data_source: str | None = None
    data_version: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.code, CalendarCode):
            object.__setattr__(self, "code", CalendarCode(self.code))
        if any(type(day) is not int or day < 0 or day > 6 for day in self.weekend_days):
            raise ValueError("weekend_days must contain weekday numbers from 0 to 6")
        if any(not isinstance(day, date) or isinstance(day, datetime) for day in self.holidays):
            raise TypeError("holidays must contain datetime.date values")
        if (self.valid_from is None) != (self.valid_through is None):
            raise ValueError("valid_from and valid_through must be provided together")
        if self.valid_from is not None and self.valid_through is not None:
            _validate_date(self.valid_from)
            _validate_date(self.valid_through)
            if self.valid_from > self.valid_through:
                raise ValueError("valid_from must not be after valid_through")

    def is_business_day(self, value: date) -> bool:
        _validate_date(value)
        if self.valid_from is not None and self.valid_through is not None:
            if not self.valid_from <= value <= self.valid_through:
                raise CalendarDataRangeError(
                    f"{self.code.value} calendar data covers {self.valid_from} through "
                    f"{self.valid_through}; requested {value} is outside that range"
                )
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



def official_calendar(code: CalendarCode | str) -> HolidayCalendar:
    """Load a bundled, versioned official/market holiday calendar.

    Supported datasets are deliberately date-bounded. Requests outside the
    published coverage raise CalendarDataRangeError instead of silently
    treating an unknown holiday as a business day.
    """
    selected = code if isinstance(code, CalendarCode) else CalendarCode(code)
    if selected is CalendarCode.CUSTOM:
        raise ValueError("CUSTOM has no bundled official holiday dataset")

    resource = files("bondforge").joinpath(
        "resources", "holidays", f"{selected.value.lower()}.json"
    )
    payload: Any = json.loads(resource.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"Invalid holiday dataset for {selected.value}: root must be an object")
    if payload.get("schema_version") != 1 or payload.get("calendar_code") != selected.value:
        raise ValueError(f"Invalid holiday dataset identity for {selected.value}")

    try:
        valid_from = date.fromisoformat(payload["valid_from"])
        valid_through = date.fromisoformat(payload["valid_through"])
        holiday_values = payload["holidays"]
        source = payload["source"]
        version = payload["dataset_version"]
        name = payload["calendar_name"]
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid holiday dataset metadata for {selected.value}") from exc
    if not isinstance(holiday_values, list) or not all(
        isinstance(item, str) for item in holiday_values
    ):
        raise ValueError(f"Invalid holiday dates for {selected.value}")
    if not isinstance(source, dict) or not isinstance(source.get("name"), str):
        raise ValueError(f"Invalid source attribution for {selected.value}")
    if not isinstance(source.get("url"), str) or not isinstance(version, str):
        raise ValueError(f"Invalid source/version metadata for {selected.value}")

    try:
        holidays = tuple(date.fromisoformat(item) for item in holiday_values)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO holiday date for {selected.value}") from exc
    if tuple(sorted(set(holidays))) != holidays:
        raise ValueError(f"Holiday dates for {selected.value} must be unique and sorted")
    if any(day < valid_from or day > valid_through for day in holidays):
        raise ValueError(f"Holiday dates for {selected.value} fall outside dataset coverage")

    return HolidayCalendar(
        code=selected,
        holidays=frozenset(holidays),
        name=name,
        valid_from=valid_from,
        valid_through=valid_through,
        data_source=source["url"],
        data_version=version,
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
