"""Calendar provider for API-level calendar management."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from types import MappingProxyType
from typing import Final, cast

from fastapi import Request

from bondforge.api.errors import CalendarNotFoundError
from bondforge.calendars import HolidayCalendar
from bondforge.enums import CalendarCode
from bondforge.market_data import CurveRegistry

__all__ = [
    "CalendarProvider",
    "CurveRegistry",
    "get_calendar_provider",
    "get_curve_registry",
]


class CalendarProvider:
    """Immutable calendar provider for API-level calendar lookups.

    Calendars are registered at construction time and cannot be modified
    afterwards. This ensures thread-safety without locks.
    """

    def __init__(self, calendars: Iterable[HolidayCalendar]) -> None:
        """Initialize the calendar provider.

        Args:
            calendars: Iterable of HolidayCalendar instances to register.

        Raises:
            ValueError: If duplicate calendar codes are provided.
            TypeError: If any calendar is not a HolidayCalendar instance.
        """
        calendar_map: dict[str, HolidayCalendar] = {}

        for calendar in calendars:
            if not isinstance(calendar, HolidayCalendar):
                raise TypeError(f"Expected HolidayCalendar, got {type(calendar).__name__}")
            code = calendar.code.value
            if code in calendar_map:
                raise ValueError(f"Duplicate calendar code: {code}")
            calendar_map[code] = calendar

        # Use MappingProxyType to ensure genuine immutability
        self._calendars: Final[MappingProxyType[str, HolidayCalendar]] = MappingProxyType(
            calendar_map
        )

    def get(self, code: CalendarCode) -> HolidayCalendar:
        """Retrieve a calendar by its code.

        Args:
            code: The calendar code to look up.

        Returns:
            The registered HolidayCalendar.

        Raises:
            CalendarNotFoundError: If the calendar code is not registered.
        """
        calendar = self._calendars.get(code.value)
        if calendar is None:
            raise CalendarNotFoundError(code.value)
        return calendar

    def __contains__(self, code: CalendarCode) -> bool:
        """Check if a calendar code is registered."""
        return code.value in self._calendars

    def __iter__(self) -> Iterator[str]:
        """Iterate over registered calendar codes."""
        return iter(self._calendars.keys())

    def __len__(self) -> int:
        """Return the number of registered calendars."""
        return len(self._calendars)


def get_calendar_provider(request: Request) -> CalendarProvider:
    """FastAPI dependency to get the calendar provider from app state."""
    return cast(CalendarProvider, request.app.state.calendar_provider)


def get_curve_registry(request: Request) -> CurveRegistry:
    """FastAPI dependency to get the curve registry from app state."""
    return cast(CurveRegistry, request.app.state.curve_registry)
