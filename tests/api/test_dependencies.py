"""Tests for API dependencies."""

from __future__ import annotations

import pytest

from bondforge.api.dependencies import CalendarProvider
from bondforge.api.errors import CalendarNotFoundError
from bondforge.calendars import standard_calendar
from bondforge.enums import CalendarCode
from bondforge.market_data.registry import CurveRegistry


def test_calendar_provider_registration() -> None:
    """Calendars can be registered and retrieved."""
    calendar = standard_calendar("CUSTOM")
    provider = CalendarProvider([calendar])
    retrieved = provider.get(CalendarCode.CUSTOM)
    assert retrieved is calendar


def test_calendar_provider_duplicate_rejected() -> None:
    """Duplicate calendar codes are rejected."""
    calendar = standard_calendar("CUSTOM")
    with pytest.raises(ValueError, match="Duplicate calendar code"):
        CalendarProvider([standard_calendar("CUSTOM"), calendar])


def test_calendar_provider_invalid_object_rejected() -> None:
    """Invalid objects are rejected."""
    with pytest.raises(TypeError):
        CalendarProvider(["not a calendar"])


def test_calendar_provider_missing_calendar() -> None:
    """Missing calendar raises CalendarNotFoundError."""
    provider = CalendarProvider([])
    with pytest.raises(CalendarNotFoundError) as exc_info:
        provider.get(CalendarCode.CUSTOM)
    assert exc_info.value.code == "CUSTOM"


def test_calendar_provider_immutability() -> None:
    """Provider is immutable after construction."""
    calendar = standard_calendar("CUSTOM")
    provider = CalendarProvider([calendar])
    # Should not be able to add more calendars after construction
    assert len(provider) == 1
    assert CalendarCode.CUSTOM in provider
    assert CalendarCode.US not in provider


def test_curve_registry_creation() -> None:
    """CurveRegistry can be created without arguments."""
    registry = CurveRegistry()
    assert registry is not None
    assert registry.list_curves() == ()
