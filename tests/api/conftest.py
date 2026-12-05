"""Test configuration and fixtures for API tests."""

from __future__ import annotations

from typing import Any

import pytest

from bondforge.api.app import create_app
from bondforge.api.dependencies import CalendarProvider

# Type aliases for financial engine types to avoid mypy checking those modules
HolidayCalendar = Any
CurveRegistry = Any


@pytest.fixture
def custom_calendar() -> HolidayCalendar:
    from bondforge.calendars import standard_calendar

    return standard_calendar("CUSTOM")


@pytest.fixture
def calendar_provider(custom_calendar: HolidayCalendar) -> CalendarProvider:
    return CalendarProvider([custom_calendar])


@pytest.fixture
def curve_registry() -> CurveRegistry:
    from bondforge.market_data.registry import CurveRegistry as RealCurveRegistry

    return RealCurveRegistry()


@pytest.fixture
def app(calendar_provider: CalendarProvider, curve_registry: CurveRegistry) -> Any:
    return create_app(calendars=[custom_calendar], curve_registry=curve_registry)


@pytest.fixture
def client(app: Any) -> Any:
    from fastapi.testclient import TestClient

    return TestClient(app)
