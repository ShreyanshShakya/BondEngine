"""API dependencies package."""

from .dependencies_impl import (
    CalendarProvider,
    CurveRegistry,
    get_calendar_provider,
    get_curve_registry,
)

__all__ = [
    "CalendarProvider",
    "CurveRegistry",
    "get_calendar_provider",
    "get_curve_registry",
]
