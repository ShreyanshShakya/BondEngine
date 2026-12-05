"""Integration tests for the bond analytics API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bondforge.analytics import calculate_analytics
from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.enums import (
    BusinessDayConvention,
    CalendarCode,
    CompoundingFrequency,
    CouponFrequency,
    DayCountConvention,
    InstrumentType,
)
from bondforge.instruments import Bond


def _create_test_app() -> FastAPI:
    return create_app(calendars=[standard_calendar("CUSTOM")])


def _fixed_rate_bond() -> Bond:
    return Bond(
        bond_id="API-FIXED-001",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        issue_date=date(2024, 1, 1),
        maturity_date=date(2029, 1, 1),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        day_count=DayCountConvention.ACT_365_FIXED,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        calendar=CalendarCode.CUSTOM,
        currency="USD",
    )


def _zero_coupon_bond() -> Bond:
    return Bond(
        bond_id="API-ZERO-001",
        instrument_type=InstrumentType.ZERO_COUPON,
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.00"),
        issue_date=date(2024, 1, 1),
        maturity_date=date(2029, 1, 1),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        day_count=DayCountConvention.ACT_365_FIXED,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        calendar=CalendarCode.CUSTOM,
        currency="USD",
    )


def test_analytics_fixed_rate_bond() -> None:
    """Analytics works for fixed-rate bond."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Check all required fields present
    assert "yield_to_maturity" in body
    assert "macaulay_duration" in body
    assert "modified_duration" in body
    assert "convexity" in body
    assert "dv01" in body
    assert "price_sensitivity" in body

    # Check types - all numeric values as strings
    assert isinstance(body["yield_to_maturity"], str)
    assert isinstance(body["macaulay_duration"], str)
    assert isinstance(body["modified_duration"], str)
    assert isinstance(body["convexity"], str)
    assert isinstance(body["dv01"], str)

    # Check yield_to_maturity matches input
    assert Decimal(body["yield_to_maturity"]) == Decimal("0.0475")

    # Check sensitivity structure
    sensitivity = body["price_sensitivity"]
    assert "base_price" in sensitivity
    assert "shocked_prices" in sensitivity
    assert "price_changes" in sensitivity
    assert "dv01" in sensitivity
    assert "convexity_adjustment" in sensitivity

    # Check all sensitivity values are strings
    assert isinstance(sensitivity["base_price"], str)
    assert isinstance(sensitivity["dv01"], str)
    assert isinstance(sensitivity["convexity_adjustment"], str)
    assert all(isinstance(v, str) for v in sensitivity["shocked_prices"].values())
    assert all(isinstance(v, str) for v in sensitivity["price_changes"].values())

    # Check expected scenarios present
    expected_scenarios = {"PARALLEL_UP_100BP", "PARALLEL_DOWN_100BP", "STEEPENING", "FLATTENING"}
    assert set(sensitivity["shocked_prices"].keys()) == expected_scenarios
    assert set(sensitivity["price_changes"].keys()) == expected_scenarios


def test_analytics_zero_coupon_bond() -> None:
    """Analytics works for zero-coupon bond."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-ZERO-001",
            "instrument_type": "ZERO_COUPON",
            "face_value": "1000.00",
            "coupon_rate": "0.00",
            "issue_date": "2024-01-01",
            "maturity_date": "2029-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "0.045",
        "compounding": "CONTINUOUS",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    assert Decimal(body["yield_to_maturity"]) == Decimal("0.045")
    assert isinstance(body["macaulay_duration"], str)
    assert isinstance(body["modified_duration"], str)
    assert isinstance(body["convexity"], str)
    assert isinstance(body["dv01"], str)

    # For zero-coupon, Macaulay duration should equal time to maturity
    # and modified duration depends on compounding


def test_analytics_ex_coupon_override() -> None:
    """Analytics respects ex_coupon_days override."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
            "ex_coupon_days": 7,  # Bond-level default
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
        "ex_coupon_days": 0,  # Override to 0
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Should succeed with override - exact values depend on core calculation
    assert "yield_to_maturity" in body
    assert "price_sensitivity" in body


def test_analytics_negative_yield() -> None:
    """Analytics handles negative yields with continuous compounding."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.01",
            "issue_date": "2024-01-01",
            "maturity_date": "2029-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "-0.01",
        "compounding": "CONTINUOUS",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    assert Decimal(body["yield_to_maturity"]) == Decimal("-0.01")
    assert isinstance(body["macaulay_duration"], str)
    assert isinstance(body["modified_duration"], str)
    assert isinstance(body["convexity"], str)
    assert isinstance(body["dv01"], str)


def test_analytics_invalid_compounding_domain() -> None:
    """Invalid yield for compounding domain returns 400."""
    app = _create_test_app()
    client = TestClient(app)

    # SEMIANNUAL requires yield > -2, but -2.5 is <= -2
    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "-2.5",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any(
        "greater than -2" in item.get("message", "").lower()
        for item in field_errors
    )


def test_analytics_non_finite_yield() -> None:
    """Non-finite yield returns 400."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "inf",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any("finite" in fe.get("message", "").lower() for fe in field_errors)


def test_analytics_invalid_settlement_dates() -> None:
    """Invalid settlement dates return 400."""
    app = _create_test_app()
    client = TestClient(app)

    # Settlement before issue date
    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "settlement_date": "2023-12-31",
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any("before issue date" in fe.get("message", "").lower() for fe in field_errors)


def test_analytics_settlement_on_maturity() -> None:
    """Settlement on maturity date returns 400."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "settlement_date": "2029-01-01",
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any("before maturity date" in fe.get("message", "").lower() for fe in field_errors)


def test_analytics_missing_calendar() -> None:
    """Missing calendar returns 404."""
    app = create_app(calendars=[])
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "issue_date": "2024-01-01",
            "maturity_date": "2029-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",  # Valid code but not registered
            "currency": "USD",
        },
        "settlement_date": "2026-12-05",
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "CALENDAR_NOT_FOUND"


def test_analytics_api_core_parity() -> None:
    """API analytics result matches direct core call."""
    app = _create_test_app()
    client = TestClient(app)

    bond = _fixed_rate_bond()
    calendar = standard_calendar("CUSTOM")

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    api_response = client.post("/v1/analytics", json=payload)
    assert api_response.status_code == 200
    api_body = api_response.json()

    # Call core directly
    core_result = calculate_analytics(
        bond=bond,
        settlement_date=date(2026, 12, 5),
        yield_rate=Decimal("0.0475"),
        compounding=CompoundingFrequency.SEMIANNUAL,
        calendar=calendar,
    )

    # Compare all fields
    assert Decimal(api_body["yield_to_maturity"]) == core_result.yield_to_maturity
    assert float(api_body["macaulay_duration"]) == core_result.macaulay_duration
    assert float(api_body["modified_duration"]) == core_result.modified_duration
    assert float(api_body["convexity"]) == core_result.convexity
    assert Decimal(api_body["dv01"]) == core_result.dv01

    # Compare sensitivity
    api_sens = api_body["price_sensitivity"]
    core_sens = core_result.price_sensitivity
    assert Decimal(api_sens["base_price"]) == core_sens.base_price
    assert Decimal(api_sens["dv01"]) == core_sens.dv01
    assert Decimal(api_sens["convexity_adjustment"]) == core_sens.convexity_adjustment
    for scenario in ["PARALLEL_UP_100BP", "PARALLEL_DOWN_100BP", "STEEPENING", "FLATTENING"]:
        assert Decimal(api_sens["shocked_prices"][scenario]) == core_sens.shocked_prices[scenario]
        assert Decimal(api_sens["price_changes"][scenario]) == core_sens.price_changes[scenario]


def test_analytics_sensitivity_scenario_completeness() -> None:
    """All four sensitivity scenarios are present and complete."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    sensitivity = body["price_sensitivity"]
    scenarios = {"PARALLEL_UP_100BP", "PARALLEL_DOWN_100BP", "STEEPENING", "FLATTENING"}

    # All scenarios present in both shocked_prices and price_changes
    assert set(sensitivity["shocked_prices"].keys()) == scenarios
    assert set(sensitivity["price_changes"].keys()) == scenarios

    # All values are strings and finite
    for scenario in scenarios:
        shocked = Decimal(sensitivity["shocked_prices"][scenario])
        change = Decimal(sensitivity["price_changes"][scenario])
        assert shocked.is_finite()
        assert change.is_finite()
        # Price change should equal shocked - base
        base = Decimal(sensitivity["base_price"])
        assert change == (shocked - base)


def test_analytics_decimal_string_serialization() -> None:
    """All numeric values are serialized as strings."""
    app = _create_test_app()
    client = TestClient(app)

    payload = {
        "bond": {
            "bond_id": "API-FIXED-001",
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
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/analytics", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Top-level numeric fields as strings
    assert isinstance(body["yield_to_maturity"], str)
    assert isinstance(body["macaulay_duration"], str)
    assert isinstance(body["modified_duration"], str)
    assert isinstance(body["convexity"], str)
    assert isinstance(body["dv01"], str)

    # Sensitivity fields as strings
    sensitivity = body["price_sensitivity"]
    assert isinstance(sensitivity["base_price"], str)
    assert isinstance(sensitivity["dv01"], str)
    assert isinstance(sensitivity["convexity_adjustment"], str)
    assert all(isinstance(v, str) for v in sensitivity["shocked_prices"].values())
    assert all(isinstance(v, str) for v in sensitivity["price_changes"].values())
