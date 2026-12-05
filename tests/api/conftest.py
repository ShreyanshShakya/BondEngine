"""Typed fixtures for API tests."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from bondforge.api.app import create_app
from bondforge.api.dependencies import CalendarProvider
from bondforge.calendars import HolidayCalendar, standard_calendar
from bondforge.market_data import CurveRegistry


@pytest.fixture
def custom_calendar() -> HolidayCalendar:
    return standard_calendar("CUSTOM")


@pytest.fixture
def calendar_provider(custom_calendar: HolidayCalendar) -> CalendarProvider:
    return CalendarProvider([custom_calendar])


@pytest.fixture
def curve_registry() -> CurveRegistry:
    return CurveRegistry()


@pytest.fixture
def app(custom_calendar: HolidayCalendar, curve_registry: CurveRegistry) -> FastAPI:
    return create_app(calendars=[custom_calendar], curve_registry=curve_registry)


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)
