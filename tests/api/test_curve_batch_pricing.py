"""Integration tests for ordered, per-item curve batch pricing."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)
from bondforge.market_data import CurveRegistry, build_curve


def _curve_payload(bond_id: str = "CURVE-BATCH-001") -> dict[str, object]:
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
        "curve_id": "USD-2026-12-05",
    }


def _client() -> TestClient:
    registry = CurveRegistry()
    registry.add(
        build_curve(
            curve_id="USD-2026-12-05",
            currency="USD",
            valuation_date=date(2026, 12, 5),
            curve_type=CurveType.ZERO_RATES,
            nodes=[("1Y", "0.04"), ("2Y", "0.045"), ("5Y", "0.05")],
            interpolation=InterpolationMethod.LINEAR_ZERO,
            day_count=DayCountConvention.ACT_365_FIXED,
            compounding=CompoundingFrequency.CONTINUOUS,
        )
    )
    app = create_app(
        calendars=[standard_calendar("CUSTOM")],
        curve_registry=registry,
    )
    return TestClient(app)


def test_curve_batch_preserves_order_and_matches_single_endpoint() -> None:
    client = _client()
    first = _curve_payload("CURVE-BATCH-FIRST")
    second = _curve_payload("CURVE-BATCH-SECOND")

    single = client.post("/v1/pricing/curve", json=first)
    response = client.post(
        "/v1/pricing/curve/batch",
        json={"requests": [first, second]},
    )

    assert single.status_code == 200
    assert response.status_code == 200
    body = response.json()
    assert [item["index"] for item in body["results"]] == [0, 1]
    assert [item["result"]["bond_id"] for item in body["results"]] == [
        "CURVE-BATCH-FIRST",
        "CURVE-BATCH-SECOND",
    ]
    assert body["results"][0]["result"]["dirty_price"] == single.json()["dirty_price"]
    assert body["results"][0]["result"]["clean_price"] == single.json()["clean_price"]
    assert body["results"][0]["result"]["discount_curve_id"] == "USD-2026-12-05"
    assert body["summary"] == {
        "total": 2,
        "succeeded": 2,
        "failed": 0,
        "validation_errors": 0,
        "calculation_errors": 0,
    }


def test_curve_batch_isolates_schema_and_missing_curve_failures() -> None:
    client = _client()
    invalid = _curve_payload("CURVE-BATCH-INVALID")
    invalid_bond = invalid["bond"]
    assert isinstance(invalid_bond, dict)
    invalid_bond["face_value"] = "-1.00"

    missing_curve = _curve_payload("CURVE-BATCH-MISSING")
    missing_curve["curve_id"] = "NOT-REGISTERED"

    valid = _curve_payload("CURVE-BATCH-VALID")
    response = client.post(
        "/v1/pricing/curve/batch",
        json={"requests": [invalid, missing_curve, valid]},
    )

    assert response.status_code == 200
    body = response.json()
    assert [item["status"] for item in body["results"]] == ["FAILED", "FAILED", "SUCCESS"]
    assert body["results"][0]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][1]["error"]["code"] == "CURVE_NOT_FOUND"
    assert body["results"][1]["error"]["category"] == "VALIDATION"
    assert body["summary"] == {
        "total": 3,
        "succeeded": 1,
        "failed": 2,
        "validation_errors": 2,
        "calculation_errors": 0,
    }


def test_curve_batch_isolates_calendar_lookup_failure() -> None:
    client = _client()
    missing_calendar = _curve_payload("CURVE-BATCH-NO-CALENDAR")
    missing_calendar_bond = missing_calendar["bond"]
    assert isinstance(missing_calendar_bond, dict)
    missing_calendar_bond["calendar"] = "US"

    response = client.post(
        "/v1/pricing/curve/batch",
        json={"requests": [missing_calendar, _curve_payload("CURVE-BATCH-VALID")]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["error"]["code"] == "CALENDAR_NOT_FOUND"
    assert body["results"][1]["status"] == "SUCCESS"
    assert body["summary"]["validation_errors"] == 1
    assert body["summary"]["succeeded"] == 1


def test_curve_batch_isolates_extrapolation_failure() -> None:
    client = _client()
    beyond_curve = _curve_payload("CURVE-BATCH-EXTRAPOLATION")
    beyond_curve_bond = beyond_curve["bond"]
    assert isinstance(beyond_curve_bond, dict)
    beyond_curve_bond["maturity_date"] = "2032-01-01"
    beyond_curve["settlement_date"] = "2028-12-05"

    response = client.post(
        "/v1/pricing/curve/batch",
        json={"requests": [beyond_curve, _curve_payload("CURVE-BATCH-VALID")]},
    )

    assert response.status_code == 200
    body = response.json()
    error = body["results"][0]["error"]
    assert error["code"] == "EXTRAPOLATION_ERROR"
    assert error["category"] == "CALCULATION"
    assert body["results"][1]["status"] == "SUCCESS"
    assert body["summary"]["calculation_errors"] == 1
    assert body["summary"]["succeeded"] == 1


def test_curve_batch_isolates_currency_and_valuation_date_failures() -> None:
    client = _client()
    currency_mismatch = _curve_payload("CURVE-BATCH-CURRENCY")
    currency_bond = currency_mismatch["bond"]
    assert isinstance(currency_bond, dict)
    currency_bond["currency"] = "EUR"

    before_valuation = _curve_payload("CURVE-BATCH-BEFORE-VALUATION")
    before_valuation["settlement_date"] = "2026-12-04"

    response = client.post(
        "/v1/pricing/curve/batch",
        json={
            "requests": [
                currency_mismatch,
                before_valuation,
                _curve_payload("CURVE-BATCH-VALID"),
            ]
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][1]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][2]["status"] == "SUCCESS"
    assert body["summary"]["validation_errors"] == 2
    assert body["summary"]["succeeded"] == 1


def test_curve_batch_accepts_non_object_item_as_item_validation_error() -> None:
    response = _client().post(
        "/v1/pricing/curve/batch",
        json={"requests": [None, _curve_payload()]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["status"] == "FAILED"
    assert body["results"][0]["error"]["code"] == "VALIDATION_ERROR"
    assert body["results"][1]["status"] == "SUCCESS"


def test_curve_batch_keeps_decimal_outputs_as_strings() -> None:
    response = _client().post(
        "/v1/pricing/curve/batch",
        json={"requests": [_curve_payload()]},
    )

    assert response.status_code == 200
    result = response.json()["results"][0]["result"]
    assert isinstance(result["clean_price"], str)
    assert isinstance(result["dirty_price"], str)
    assert isinstance(result["accrued_interest"], str)
    assert Decimal(result["dirty_price"]) == (
        Decimal(result["clean_price"]) + Decimal(result["accrued_interest"])
    )


def test_curve_batch_rejects_empty_top_level_batch() -> None:
    response = _client().post("/v1/pricing/curve/batch", json={"requests": []})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_curve_batch_rejects_more_than_maximum_items() -> None:
    response = _client().post(
        "/v1/pricing/curve/batch",
        json={"requests": [None] * 10_001},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_curve_batch_rejects_unknown_top_level_fields() -> None:
    response = _client().post(
        "/v1/pricing/curve/batch",
        json={"requests": [_curve_payload()], "unexpected": True},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
