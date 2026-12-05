"""Integration tests for ordered, per-item batch pricing."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar


def _pricing_payload(bond_id: str = "BATCH-001") -> dict[str, object]:
    return {
        "bond": {
            "bond_id": bond_id,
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


def _client() -> TestClient:
    return TestClient(create_app(calendars=[standard_calendar("CUSTOM")]))


def test_batch_pricing_preserves_order_and_matches_single_endpoint() -> None:
    client = _client()
    first = _pricing_payload("BATCH-FIRST")
    second = _pricing_payload("BATCH-SECOND")

    single = client.post("/v1/pricing", json=first)
    response = client.post("/v1/pricing/batch", json={"requests": [first, second]})

    assert single.status_code == 200
    assert response.status_code == 200
    body = response.json()
    assert [item["index"] for item in body["results"]] == [0, 1]
    assert [item["result"]["bond_id"] for item in body["results"]] == [
        "BATCH-FIRST",
        "BATCH-SECOND",
    ]
    assert body["results"][0]["result"]["dirty_price"] == single.json()["dirty_price"]
    assert body["results"][0]["result"]["clean_price"] == single.json()["clean_price"]
    assert body["summary"] == {
        "total": 2,
        "succeeded": 2,
        "failed": 0,
        "validation_errors": 0,
        "calculation_errors": 0,
    }


def test_batch_pricing_isolates_schema_validation_failure() -> None:
    client = _client()
    valid = _pricing_payload("BATCH-VALID")
    invalid = _pricing_payload("BATCH-INVALID")
    invalid_bond = invalid["bond"]
    assert isinstance(invalid_bond, dict)
    invalid_bond["face_value"] = "-1.00"

    response = client.post("/v1/pricing/batch", json={"requests": [valid, invalid, valid]})

    assert response.status_code == 200
    body = response.json()
    assert [item["status"] for item in body["results"]] == ["SUCCESS", "FAILED", "SUCCESS"]
    assert body["results"][1]["index"] == 1
    assert body["results"][1]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][1]["error"]["field_errors"]
    assert body["summary"] == {
        "total": 3,
        "succeeded": 2,
        "failed": 1,
        "validation_errors": 1,
        "calculation_errors": 0,
    }


def test_batch_pricing_isolates_runtime_calendar_failure() -> None:
    client = _client()
    valid = _pricing_payload("BATCH-VALID")
    missing_calendar = _pricing_payload("BATCH-NO-CALENDAR")
    missing_calendar_bond = missing_calendar["bond"]
    assert isinstance(missing_calendar_bond, dict)
    missing_calendar_bond["calendar"] = "US"

    response = client.post(
        "/v1/pricing/batch",
        json={"requests": [missing_calendar, valid]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["error"]["code"] == "CALENDAR_NOT_FOUND"
    assert body["results"][1]["status"] == "SUCCESS"
    assert body["summary"]["validation_errors"] == 1
    assert body["summary"]["succeeded"] == 1


def test_batch_pricing_accepts_non_object_item_as_item_validation_error() -> None:
    client = _client()
    valid = _pricing_payload("BATCH-VALID")

    response = client.post("/v1/pricing/batch", json={"requests": [None, valid]})

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["status"] == "FAILED"
    assert body["results"][0]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][1]["status"] == "SUCCESS"


def test_batch_pricing_rejects_empty_top_level_batch() -> None:
    response = _client().post("/v1/pricing/batch", json={"requests": []})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_batch_pricing_keeps_decimal_outputs_as_strings() -> None:
    response = _client().post(
        "/v1/pricing/batch",
        json={"requests": [_pricing_payload()]},
    )

    assert response.status_code == 200
    result = response.json()["results"][0]["result"]
    assert isinstance(result["clean_price"], str)
    assert isinstance(result["dirty_price"], str)
    assert isinstance(result["accrued_interest"], str)
    assert Decimal(result["dirty_price"]) == (
        Decimal(result["clean_price"]) + Decimal(result["accrued_interest"])
    )


def test_batch_pricing_rejects_more_than_maximum_items() -> None:
    response = _client().post(
        "/v1/pricing/batch",
        json={"requests": [None] * 10_001},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_batch_pricing_rejects_unknown_top_level_fields() -> None:
    response = _client().post(
        "/v1/pricing/batch",
        json={"requests": [_pricing_payload()], "unexpected": True},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_batch_pricing_classifies_response_validation_error_as_internal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Validation errors raised after input validation are internal failures."""
    from pydantic import ValidationError

    import bondforge.api.services.pricing as pricing_service

    def raise_response_validation_error(*args: object, **kwargs: object) -> None:
        raise ValidationError.from_exception_data(
            "PricingResponse",
            [
                {
                    "type": "missing",
                    "loc": ("dirty_price",),
                    "input": {},
                }
            ],
        )

    monkeypatch.setattr(pricing_service, "calculate_pricing", raise_response_validation_error)
    response = _client().post(
        "/v1/pricing/batch",
        json={"requests": [_pricing_payload()]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["status"] == "FAILED"
    assert body["results"][0]["error"]["code"] == "INTERNAL_ERROR"
    assert body["results"][0]["error"]["message"] == "An unexpected error occurred"
    assert body["summary"] == {
        "total": 1,
        "succeeded": 0,
        "failed": 1,
        "validation_errors": 0,
        "calculation_errors": 1,
    }
