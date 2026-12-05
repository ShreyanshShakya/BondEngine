"""Tests for the application factory."""

from __future__ import annotations

from fastapi.testclient import TestClient

from bondforge import __version__
from bondforge.api.app import create_app
from bondforge.api.dependencies import CalendarProvider
from bondforge.calendars import standard_calendar
from bondforge.enums import CalendarCode
from bondforge.market_data.registry import CurveRegistry


def test_app_creation() -> None:
    """Application factory creates a FastAPI app."""
    app = create_app()
    assert app is not None
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200


def test_independent_instances() -> None:
    """Separate app instances are independent."""
    app1 = create_app()
    app2 = create_app()
    assert app1 is not app2
    # State should not be shared
    assert app1.state.calendar_provider is not app2.state.calendar_provider
    assert app1.state.curve_registry is not app2.state.curve_registry


def test_custom_calendar_injection() -> None:
    """Custom calendars are injected and accessible."""
    calendar = standard_calendar("CUSTOM")
    app = create_app(calendars=[calendar])
    provider = app.state.calendar_provider
    retrieved = provider.get(CalendarCode.CUSTOM)
    assert retrieved is calendar


def test_duplicate_calendar_rejected() -> None:
    """Duplicate calendar codes are rejected."""
    calendar = standard_calendar("CUSTOM")
    import pytest

    with pytest.raises(ValueError, match="Duplicate calendar code"):
        CalendarProvider([calendar, calendar])


def test_curve_registry_injection() -> None:
    """Curve registry can be injected."""
    registry = CurveRegistry()
    app = create_app(curve_registry=registry)
    assert app.state.curve_registry is registry


def test_default_curve_registry_created() -> None:
    """Default curve registry is created when none supplied."""
    app = create_app()
    assert isinstance(app.state.curve_registry, CurveRegistry)


def test_independent_curve_registries() -> None:
    """Independent apps get independent registries."""
    app1 = create_app()
    app2 = create_app()
    assert app1.state.curve_registry is not app2.state.curve_registry


def test_openapi_metadata() -> None:
    """OpenAPI metadata is configured."""
    app = create_app()
    assert app.title == "BondForge API"
    assert "fixed-income" in app.description.lower()
    assert app.version == __version__


def test_health_router_registered() -> None:
    """Health router is registered."""
    app = create_app()
    # Check that health endpoint is accessible
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
