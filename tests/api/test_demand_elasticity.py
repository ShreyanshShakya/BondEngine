"""Integration tests for caller-configured demand elasticity analytics."""

from __future__ import annotations

from decimal import Decimal

from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar


def _payload() -> dict[str, object]:
    return {
        "bond": {
            "bond_id": "OUT-OF-SAMPLE-BOND-ALPHA",
            "instrument_type": "FIXED_RATE",
            "face_value": "1375.25",
            "coupon_rate": "0.0635",
            "issue_date": "2023-03-17",
            "maturity_date": "2031-09-17",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "0.05275",
        "compounding": "SEMIANNUAL",
    }


def test_analytics_accepts_runtime_demand_parameters_and_returns_dynamic_result() -> None:
    client = TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))
    payload = _payload()
    payload["demand_elasticity"] = {
        "reference_price": "101.35",
        "reference_quantity": "37.25",
        "elasticity": "-2.4",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    result = response.json()["demand_elasticity"]
    assert result["reference_price"] == "101.35"
    assert result["reference_quantity"] == "37.25"
    assert result["elasticity"] == "-2.4"

    current_price = Decimal(result["current_price"])
    reference_price = Decimal(result["reference_price"])
    reference_quantity = Decimal(result["reference_quantity"])
    elasticity = Decimal(result["elasticity"])
    expected_quantity = reference_quantity * (current_price / reference_price) ** elasticity
    assert Decimal(result["implied_quantity"]) == expected_quantity
    assert Decimal(result["revenue_at_current"]) == current_price * expected_quantity


def test_analytics_demand_model_is_opt_in() -> None:
    client = TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))
    response = client.post("/v1/analytics", json=_payload())
    assert response.status_code == 200
    assert response.json()["demand_elasticity"] is None


def test_analytics_rejects_non_negative_elasticity() -> None:
    client = TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))
    payload = _payload()
    payload["demand_elasticity"] = {
        "reference_price": "100",
        "reference_quantity": "1",
        "elasticity": "0",
    }
    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_analytics_uses_documented_defaults_when_demand_object_is_enabled() -> None:
    client = TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))
    payload = _payload()
    payload["demand_elasticity"] = {}
    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    result = response.json()["demand_elasticity"]
    assert result["reference_price"] == "100"
    assert result["reference_quantity"] == "1"
    assert result["elasticity"] == "-1"
