"""End-to-end API workflow tests spanning pricing, solving, analytics and batches."""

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
import bondforge.market_data as market_data


VALUATION_DATE = "2026-12-05"


def _bond_payload(bond_id: str = "E2E-FIXED-001") -> dict[str, object]:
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
        "settlement_date": VALUATION_DATE,
    }


def _yield_payload(bond_id: str = "E2E-FIXED-001") -> dict[str, object]:
    return {
        **_bond_payload(bond_id),
        "yield_rate": "0.0475",
        "compounding": "SEMIANNUAL",
    }


def _curve_payload(bond_id: str = "E2E-CURVE-001") -> dict[str, object]:
    return {
        **_bond_payload(bond_id),
        "curve_id": "USD-E2E-CURVE",
    }


def _client(*, with_curve: bool = False) -> TestClient:
    registry = market_data.CurveRegistry()
    if with_curve:
        registry.add(
            market_data.build_curve(
                curve_id="USD-E2E-CURVE",
                currency="USD",
                valuation_date=date.fromisoformat(VALUATION_DATE),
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


def test_yield_pricing_to_yield_solver_to_analytics_workflow() -> None:
    """A price produced by the API can be solved back to yield and analyzed."""
    client = _client()
    pricing = client.post("/v1/pricing", json=_yield_payload())
    assert pricing.status_code == 200
    priced = pricing.json()

    assert Decimal(priced["dirty_price"]) == (
        Decimal(priced["clean_price"]) + Decimal(priced["accrued_interest"])
    )

    solve_payload = {
        **_bond_payload(),
        "market_dirty_price": priced["dirty_price"],
        "compounding": "SEMIANNUAL",
    }
    solved_response = client.post("/v1/yield/solve", json=solve_payload)
    assert solved_response.status_code == 200
    solved = solved_response.json()
    assert solved["converged"] is True
    assert solved["status"] == "CONVERGED"
    assert abs(Decimal(solved["yield_rate"]) - Decimal("0.0475")) < Decimal("1e-5")

    analytics_payload = {
        **_bond_payload(),
        "yield_rate": solved["yield_rate"],
        "compounding": "SEMIANNUAL",
    }
    analytics_response = client.post("/v1/analytics", json=analytics_payload)
    assert analytics_response.status_code == 200
    analytics = analytics_response.json()

    assert Decimal(analytics["yield_to_maturity"]) == Decimal(solved["yield_rate"])
    assert abs(
        Decimal(analytics["price_sensitivity"]["base_price"])
        - Decimal(priced["dirty_price"])
    ) < Decimal("1e-6")
    assert Decimal(analytics["modified_duration"]) > 0
    assert Decimal(analytics["convexity"]) > 0
    assert isinstance(analytics["dv01"], str)


def test_curve_registration_to_single_and_batch_curve_pricing_workflow() -> None:
    """A registered curve drives equivalent single and ordered batch API pricing."""
    client = _client(with_curve=True)
    single_payload = _curve_payload("E2E-CURVE-SINGLE")
    single_response = client.post("/v1/pricing/curve", json=single_payload)
    assert single_response.status_code == 200
    single = single_response.json()

    batch_response = client.post(
        "/v1/pricing/curve/batch",
        json={
            "requests": [
                _curve_payload("E2E-CURVE-FIRST"),
                _curve_payload("E2E-CURVE-SECOND"),
            ]
        },
    )
    assert batch_response.status_code == 200
    batch = batch_response.json()

    assert [item["index"] for item in batch["results"]] == [0, 1]
    assert [item["status"] for item in batch["results"]] == ["SUCCESS", "SUCCESS"]
    for item in batch["results"]:
        result = item["result"]
        assert result["pricing_method"] == "CURVE_BASED"
        assert result["discount_curve_id"] == "USD-E2E-CURVE"
        assert result["dirty_price"] == single["dirty_price"]
        assert result["clean_price"] == single["clean_price"]
        assert Decimal(result["dirty_price"]) == (
            Decimal(result["clean_price"]) + Decimal(result["accrued_interest"])
        )
    assert batch["summary"] == {
        "total": 2,
        "succeeded": 2,
        "failed": 0,
        "validation_errors": 0,
        "calculation_errors": 0,
    }


def test_mixed_validity_batch_workflows_preserve_order_and_isolate_failures() -> None:
    """Both batch endpoints retain successful items around independent failures."""
    client = _client(with_curve=True)

    invalid_yield = _yield_payload("E2E-YIELD-INVALID")
    invalid_bond = invalid_yield["bond"]
    assert isinstance(invalid_bond, dict)
    invalid_bond["face_value"] = "-1.00"

    yield_response = client.post(
        "/v1/pricing/batch",
        json={
            "requests": [
                _yield_payload("E2E-YIELD-FIRST"),
                invalid_yield,
                _yield_payload("E2E-YIELD-LAST"),
            ]
        },
    )
    assert yield_response.status_code == 200
    yield_batch = yield_response.json()
    assert [item["index"] for item in yield_batch["results"]] == [0, 1, 2]
    assert [item["status"] for item in yield_batch["results"]] == [
        "SUCCESS",
        "FAILED",
        "SUCCESS",
    ]
    assert yield_batch["results"][1]["error"]["code"] == "VALIDATION_ERROR"
    assert yield_batch["summary"] == {
        "total": 3,
        "succeeded": 2,
        "failed": 1,
        "validation_errors": 1,
        "calculation_errors": 0,
    }

    missing_curve = _curve_payload("E2E-CURVE-MISSING")
    missing_curve["curve_id"] = "UNREGISTERED-CURVE"
    curve_response = client.post(
        "/v1/pricing/curve/batch",
        json={
            "requests": [
                _curve_payload("E2E-CURVE-FIRST"),
                missing_curve,
                _curve_payload("E2E-CURVE-LAST"),
            ]
        },
    )
    assert curve_response.status_code == 200
    curve_batch = curve_response.json()
    assert [item["index"] for item in curve_batch["results"]] == [0, 1, 2]
    assert [item["status"] for item in curve_batch["results"]] == [
        "SUCCESS",
        "FAILED",
        "SUCCESS",
    ]
    assert curve_batch["results"][1]["error"]["code"] == "CURVE_NOT_FOUND"
    assert curve_batch["summary"] == {
        "total": 3,
        "succeeded": 2,
        "failed": 1,
        "validation_errors": 1,
        "calculation_errors": 0,
    }