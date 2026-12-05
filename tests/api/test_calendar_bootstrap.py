"""Tests for environment-configured application calendar bootstrap."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.enums import CalendarCode


def _pricing_payload() -> dict[str, Any]:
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
    monkeypatch.delenv("BONDFORGE_OFFICIAL_CALENDARS", raising=False)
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
    monkeypatch.setenv("BONDFORGE_OFFICIAL_CALENDARS", "")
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


def test_default_app_supports_yield_solver_analytics_and_batch_pricing() -> None:
    """Bootstrapped calendar enables the non-curve financial API paths."""
    client = TestClient(create_app())
    pricing_payload = _pricing_payload()

    pricing_response = client.post("/v1/pricing", json=pricing_payload)
    assert pricing_response.status_code == 200
    dirty_price = pricing_response.json()["dirty_price"]

    solver_payload = {
        "bond": pricing_payload["bond"],
        "settlement_date": pricing_payload["settlement_date"],
        "market_dirty_price": dirty_price,
        "compounding": pricing_payload["compounding"],
    }
    solver_response = client.post("/v1/yield/solve", json=solver_payload)
    assert solver_response.status_code == 200
    assert solver_response.json()["converged"] is True

    analytics_payload = {
        "bond": pricing_payload["bond"],
        "settlement_date": pricing_payload["settlement_date"],
        "yield_rate": pricing_payload["yield_rate"],
        "compounding": pricing_payload["compounding"],
    }
    analytics_response = client.post("/v1/analytics", json=analytics_payload)
    assert analytics_response.status_code == 200

    batch_response = client.post(
        "/v1/pricing/batch",
        json={"requests": [pricing_payload, pricing_payload]},
    )
    assert batch_response.status_code == 200
    assert batch_response.json()["summary"]["succeeded"] == 2


def test_default_app_resolves_calendar_before_missing_curve() -> None:
    """Curve pricing reaches curve lookup instead of failing calendar resolution."""
    client = TestClient(create_app())
    curve_payload = _pricing_payload()
    curve_payload.pop("yield_rate")
    curve_payload.pop("compounding")
    curve_payload["curve_id"] = "MISSING-CURVE"

    response = client.post("/v1/pricing/curve", json=curve_payload)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CURVE_NOT_FOUND"



def test_environment_can_bootstrap_official_market_calendars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Official datasets can be selected explicitly without weekend-only aliases."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "CUSTOM")
    monkeypatch.setenv("BONDFORGE_OFFICIAL_CALENDARS", "US, UK, TARGET")

    provider = create_app().state.calendar_provider

    assert len(provider) == 4
    assert provider.get(CalendarCode.US).holidays
    assert provider.get(CalendarCode.UK).holidays
    assert provider.get(CalendarCode.TARGET).holidays


def test_explicit_calendar_injection_overrides_both_environment_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Explicit injection bypasses both weekend-only and official bootstrap."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "CUSTOM")
    monkeypatch.setenv("BONDFORGE_OFFICIAL_CALENDARS", "US")

    provider = create_app(calendars=[]).state.calendar_provider

    assert len(provider) == 0


def test_official_bootstrap_rejects_custom_calendar_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CUSTOM requires explicit caller-provided dates, not an official dataset."""
    monkeypatch.setenv("BONDFORGE_OFFICIAL_CALENDARS", "CUSTOM")

    with pytest.raises(ValueError, match="Invalid official calendar code"):
        create_app()


def test_same_calendar_cannot_be_bootstrapped_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The provider rejects a code selected as both weekend-only and official."""
    monkeypatch.setenv("BONDFORGE_WEEKEND_ONLY_CALENDARS", "US")
    monkeypatch.setenv("BONDFORGE_OFFICIAL_CALENDARS", "US")

    with pytest.raises(ValueError, match="Duplicate calendar code"):
        create_app()



def test_official_calendar_api_rejects_dates_outside_dataset_coverage() -> None:
    """A request beyond bundled dates returns a documented client error."""
    from bondforge.calendars import official_calendar

    client = TestClient(create_app(calendars=[official_calendar("US")]))
    payload = _pricing_payload()
    payload["bond"]["calendar"] = "US"
    payload["bond"]["issue_date"] = "2026-01-01"
    payload["bond"]["maturity_date"] = "2028-01-03"
    payload["settlement_date"] = "2027-01-04"

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "CALENDAR_DATA_OUT_OF_RANGE"
