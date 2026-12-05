"""Integration tests for the yield-based pricing API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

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
from bondforge.pricing import price_bond


def _fixed_rate_payload() -> dict[str, object]:
    return {
        "bond": {
            "bond_id": "API-FIXED-001",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "issue_date": "2024-01-01",
            "maturity_date": "2026-01-01",
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2025-01-01",
        "yield_rate": "0.04",
        "compounding": "SEMIANNUAL",
    }


def test_fixed_rate_pricing_returns_string_money_and_invariant(client: TestClient) -> None:
    response = client.post("/v1/pricing", json=_fixed_rate_payload())

    assert response.status_code == 200
    body = response.json()
    assert body["bond_id"] == "API-FIXED-001"
    assert body["currency"] == "USD"
    assert body["pricing_method"] == "YIELD_BASED"
    assert isinstance(body["clean_price"], str)
    assert isinstance(body["dirty_price"], str)
    assert isinstance(body["accrued_interest"], str)
    assert Decimal(body["dirty_price"]) == (
        Decimal(body["clean_price"]) + Decimal(body["accrued_interest"])
    )
    assert body["cash_flows"]
    for cash_flow in body["cash_flows"]:
        for field in (
            "coupon_amount",
            "principal_amount",
            "total_amount",
            "year_fraction",
        ):
            assert isinstance(cash_flow[field], str)


def test_api_result_matches_core_pricing_engine(client: TestClient) -> None:
    payload = _fixed_rate_payload()
    response = client.post("/v1/pricing", json=payload)
    assert response.status_code == 200
    actual = response.json()

    bond = Bond(
        bond_id="API-FIXED-001",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.05"),
        issue_date=date(2024, 1, 1),
        maturity_date=date(2026, 1, 1),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        day_count=DayCountConvention.ACT_365_FIXED,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        calendar=CalendarCode.CUSTOM,
        currency="USD",
    )
    expected = price_bond(
        bond=bond,
        settlement_date=date(2025, 1, 1),
        yield_rate=Decimal("0.04"),
        compounding=CompoundingFrequency.SEMIANNUAL,
        calendar=standard_calendar("CUSTOM"),
    )

    assert Decimal(actual["clean_price"]) == expected.clean_price
    assert Decimal(actual["dirty_price"]) == expected.dirty_price
    assert Decimal(actual["accrued_interest"]) == expected.accrued_interest
    assert len(actual["cash_flows"]) == len(expected.cash_flows)
    for api_cash_flow, core_cash_flow in zip(
        actual["cash_flows"], expected.cash_flows, strict=True
    ):
        assert api_cash_flow["payment_date"] == core_cash_flow.payment_date.isoformat()
        assert Decimal(api_cash_flow["coupon_amount"]) == core_cash_flow.coupon_amount
        assert Decimal(api_cash_flow["principal_amount"]) == core_cash_flow.principal_amount
        assert Decimal(api_cash_flow["total_amount"]) == core_cash_flow.total_amount


def test_zero_coupon_pricing_is_supported(client: TestClient) -> None:
    payload = _fixed_rate_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond["bond_id"] = "API-ZERO-001"
    bond["instrument_type"] = "ZERO_COUPON"
    bond["coupon_rate"] = "0"

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["bond_id"] == "API-ZERO-001"
    assert body["cash_flows"]
    assert all(Decimal(item["coupon_amount"]) == 0 for item in body["cash_flows"])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("face_value", "NaN"),
        ("face_value", "Infinity"),
        ("coupon_rate", "NaN"),
    ],
)
def test_non_finite_bond_decimals_are_rejected(client: TestClient, field: str, value: str) -> None:
    payload = _fixed_rate_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond[field] = value

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_yield_is_rejected(client: TestClient, value: str) -> None:
    payload = _fixed_rate_payload()
    payload["yield_rate"] = value

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("compounding", "yield_rate"),
    [
        ("ANNUAL", "-1"),
        ("SEMIANNUAL", "-2"),
        ("QUARTERLY", "-4"),
        ("MONTHLY", "-12"),
    ],
)
def test_yield_compounding_domain_is_enforced(
    client: TestClient, compounding: str, yield_rate: str
) -> None:
    payload = _fixed_rate_payload()
    payload["compounding"] = compounding
    payload["yield_rate"] = yield_rate

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert any(item["field"] == "yield_rate" for item in error["details"]["field_errors"])


@pytest.mark.parametrize("field", ["bond", "request"])
def test_ex_coupon_days_are_limited_to_core_domain(client: TestClient, field: str) -> None:
    payload = _fixed_rate_payload()
    if field == "bond":
        bond = payload["bond"]
        assert isinstance(bond, dict)
        bond["ex_coupon_days"] = 31
    else:
        payload["ex_coupon_days"] = 31

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_missing_calendar_is_reported_as_not_found(client: TestClient) -> None:
    payload = _fixed_rate_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond["calendar"] = "US"

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CALENDAR_NOT_FOUND"


def test_coupon_rate_must_match_instrument_type(client: TestClient) -> None:
    payload = _fixed_rate_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond["coupon_rate"] = "0"

    response = client.post("/v1/pricing", json=payload)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
