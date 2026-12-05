"""Tests for environment-configured application calendar bootstrap."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.enums import CalendarCode


def _pricing_payload() -> dict[str, object]:
    return {
        "bond": {
            "bond_id": "DOCKER-BOOTSTRAP-001",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "issue_date": "2024-01-01",
            "maturity_date": "2029-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "0.04",
        "compounding": "SEMIANNUAL",
    }


def test_default_app_bootstraps_custom_weekend_only_calendar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A default app is usable for CUSTOM-calendar requests without extra wiring."""
    monkeypatch.delenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", raising=False)
    app = create_app()

    assert CalendarCode.CUSTOM in app.state.calendar_provider
    response = TestClient(app).post("/v1/pricing", json=_pricing_payload())

    assert response.status_code == 200
    assert response.json()["bond_id"] == "DOCKER-BOOTSTRAP-001"


def test_environment_can_configure_multiple_weekend_only_calendars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Comma-separated calendar codes are bootstrapped from the environment."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "us, UK, TARGET")
    provider = create_app().state.calendar_provider

    assert len(provider) == 3
    assert CalendarCode.US in provider
    assert CalendarCode.UK in provider
    assert CalendarCode.TARGET in provider


def test_empty_environment_value_disables_default_calendar_bootstrap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An explicitly empty setting disables environment bootstrap."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "")
    assert len(create_app().state.calendar_provider) == 0


def test_explicit_calendar_iterable_overrides_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Explicit injection remains authoritative, including an empty iterable."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "US")

    provider = create_app(calendars=[]).state.calendar_provider

    assert len(provider) == 0


def test_invalid_environment_calendar_fails_fast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unknown calendar codes fail application creation with a clear message."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "NOT_A_CALENDAR")

    with pytest.raises(ValueError, match="Invalid calendar code"):
        create_app()


def test_duplicate_environment_calendar_fails_fast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Duplicate calendar codes are rejected by the immutable provider."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "CUSTOM,CUSTOM")

    with pytest.raises(ValueError, match="Duplicate calendar code"):
        create_app()
