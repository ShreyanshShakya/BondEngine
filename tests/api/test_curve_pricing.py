"""Integration tests for the curve-based pricing API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.enums import (
    BusinessDayConvention,
    CalendarCode,
    CompoundingFrequency,
    CouponFrequency,
    CurveType,
    DayCountConvention,
    InstrumentType,
    InterpolationMethod,
)
from bondforge.instruments import Bond
from bondforge.market_data import CurveRegistry, build_curve
from bondforge.pricing import price_bond_from_curve


def _fixed_rate_bond_payload() -> dict[str, object]:
    return {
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
        "curve_id": "USD-2026-12-05",
    }


def _create_test_curve(curve_registry: CurveRegistry) -> None:
    """Create a test curve in the registry."""
    curve = build_curve(
        curve_id="USD-2026-12-05",
        currency="USD",
        valuation_date=date(2026, 12, 5),
        curve_type=CurveType.ZERO_RATES,
        nodes=[("1Y", "0.04"), ("2Y", "0.045"), ("5Y", "0.05")],
        interpolation=InterpolationMethod.LINEAR_ZERO,
        day_count=DayCountConvention.ACT_365_FIXED,
        compounding=CompoundingFrequency.CONTINUOUS,
    )
    curve_registry.add(curve)


def test_fixed_rate_curve_pricing_returns_string_money_and_invariant(
    client: TestClient,
) -> None:
    """Curve-based pricing returns string money and preserves invariant."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    response = client.post("/v1/pricing/curve", json=_fixed_rate_bond_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["bond_id"] == "API-FIXED-001"
    assert body["currency"] == "USD"
    assert body["pricing_method"] == "CURVE_BASED"
    assert body["discount_curve_id"] == "USD-2026-12-05"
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


def test_curve_pricing_matches_core_engine(
    client: TestClient,
) -> None:
    """API curve pricing matches direct core engine call."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    payload = _fixed_rate_bond_payload()
    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code == 200
    actual = response.json()

    # Direct core call
    bond = Bond(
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
    expected = price_bond_from_curve(
        bond=bond,
        settlement_date=date(2026, 12, 5),
        discount_curve_id="USD-2026-12-05",
        curve_registry=curve_registry,
        calendar=standard_calendar("CUSTOM"),
    )

    assert Decimal(actual["clean_price"]) == expected.clean_price
    assert Decimal(actual["dirty_price"]) == expected.dirty_price
    assert Decimal(actual["accrued_interest"]) == expected.accrued_interest
    assert actual["discount_curve_id"] == "USD-2026-12-05"
    assert actual["pricing_method"] == "CURVE_BASED"
    assert len(actual["cash_flows"]) == len(expected.cash_flows)
    for api_cf, core_cf in zip(actual["cash_flows"], expected.cash_flows, strict=True):
        assert api_cf["payment_date"] == core_cf.payment_date.isoformat()
        assert Decimal(api_cf["coupon_amount"]) == core_cf.coupon_amount
        assert Decimal(api_cf["principal_amount"]) == core_cf.principal_amount
        assert Decimal(api_cf["total_amount"]) == core_cf.total_amount


def test_zero_coupon_curve_pricing(client: TestClient) -> None:
    """Zero-coupon bonds work with curve pricing."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    payload = _fixed_rate_bond_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond["bond_id"] = "API-ZERO-001"
    bond["instrument_type"] = "ZERO_COUPON"
    bond["coupon_rate"] = "0"

    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["bond_id"] == "API-ZERO-001"
    assert body["pricing_method"] == "CURVE_BASED"
    assert body["discount_curve_id"] == "USD-2026-12-05"
    assert all(Decimal(item["coupon_amount"]) == 0 for item in body["cash_flows"])


def test_missing_curve_returns_404(client: TestClient) -> None:
    """Missing curve returns 404 with CURVE_NOT_FOUND."""
    curve_registry = CurveRegistry()  # Empty registry

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    payload = _fixed_rate_bond_payload()
    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "CURVE_NOT_FOUND"


def test_currency_mismatch_returns_400(client: TestClient) -> None:
    """Currency mismatch between bond and curve returns 400."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    payload = _fixed_rate_bond_payload()
    bond = payload["bond"]
    assert isinstance(bond, dict)
    bond["currency"] = "EUR"  # Curve is USD

    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] in ("VALIDATION_ERROR", "INVALID_CURRENCY", "UNSUPPORTED_CURRENCY")


def test_settlement_before_curve_valuation_returns_400(client: TestClient) -> None:
    """Settlement before curve valuation date returns 400."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    payload = _fixed_rate_bond_payload()
    payload["settlement_date"] = "2026-12-04"  # Before curve valuation date 2026-12-05

    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code in (400, 422)
    error = response.json()["error"]
    assert error["code"] in ("VALIDATION_ERROR", "EXTRAPOLATION_ERROR")


def test_extrapolation_rejected_returns_422(client: TestClient) -> None:
    """Extrapolation beyond curve range returns 422."""
    curve_registry = CurveRegistry()
    _create_test_curve(curve_registry)

    app = create_app(calendars=[standard_calendar("CUSTOM")], curve_registry=curve_registry)
    client = TestClient(app)

    # Use a bond that matures after the curve's max pillar (5Y)
    # Curve valuation: 2026-12-05, max pillar 5Y = 2031-12-05
    # Bond matures 2032-01-01 (beyond curve range)
    payload = {
        "bond": {
            "bond_id": "API-FIXED-002",
            "instrument_type": "FIXED_RATE",
            "face_value": "1000.00",
            "coupon_rate": "0.05",
            "issue_date": "2024-01-01",
            "maturity_date": "2032-01-01",  # Beyond curve's 5Y max pillar
            "coupon_frequency": 2,
            "day_count": "ACT_365_FIXED",
            "business_day_convention": "FOLLOWING",
            "calendar": "CUSTOM",
            "currency": "USD",
        },
        "settlement_date": "2028-12-05",  # Settlement within bond life,
        # cash flows extend beyond curve
        "curve_id": "USD-2026-12-05",
    }

    response = client.post("/v1/pricing/curve", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "EXTRAPOLATION_ERROR"


def test_curve_pricing_preserves_5b_behavior(client: TestClient) -> None:
    """Existing /v1/pricing endpoint unchanged."""
    yield_payload = {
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
        "yield_rate": "0.04",
        "compounding": "SEMIANNUAL",
    }
    response = client.post("/v1/pricing", json=yield_payload)
    assert response.status_code == 200
    body = response.json()
    assert body["pricing_method"] == "YIELD_BASED"
    assert body["discount_curve_id"] is None
