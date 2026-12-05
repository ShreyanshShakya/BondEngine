"""Integration tests for the yield solver API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from bondforge.api.errors import APIValidationError, register_exception_handlers

from bondforge.analytics import solve_yield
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
from bondforge.pricing import price_bond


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
        "compounding": "SEMIANNUAL",
        "yield_rate": "0.04",
    }


def _create_test_app() -> FastAPI:
    return create_app(calendars=[standard_calendar("CUSTOM")])


def _price_bond_core(
    bond: Bond, settlement_date: date, yield_rate: str, compounding: CompoundingFrequency
) -> Decimal:
    """Price a bond using core engine to get a market price for testing."""
    calendar = standard_calendar("CUSTOM")
    result = price_bond(
        bond=bond,
        settlement_date=settlement_date,
        yield_rate=Decimal(yield_rate),
        compounding=compounding,
        calendar=calendar,
    )
    return result.dirty_price  # type: ignore[no-any-return]


def test_yield_solver_fixed_rate_bond() -> None:
    """Yield solver works for fixed-rate bond with known yield."""
    app = _create_test_app()
    client = TestClient(app)

    # First, price a bond at a known yield to get the market dirty price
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
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "0.0475", CompoundingFrequency.SEMIANNUAL
    )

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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "SEMIANNUAL",
        "abs_tolerance": 1e-10,
        "rel_tolerance": 1e-12,
        "max_iterations": 100,
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Solver should recover the yield within tight tolerance
    assert abs(Decimal(body["yield_rate"]) - Decimal("0.0475")) < Decimal("1e-5")
    assert body["compounding"] == "SEMIANNUAL"
    assert body["converged"] is True
    assert body["status"] == "CONVERGED"
    assert isinstance(body["iterations"], int)
    assert body["iterations"] >= 0
    assert Decimal(body["final_residual"]) < Decimal("1e-8")


def test_yield_solver_zero_coupon_bond() -> None:
    """Yield solver works for zero-coupon bond."""
    app = _create_test_app()
    client = TestClient(app)

    bond = Bond(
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
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "0.045", CompoundingFrequency.CONTINUOUS
    )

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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "CONTINUOUS",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Solver should recover the yield within tight tolerance
    assert abs(Decimal(body["yield_rate"]) - Decimal("0.045")) < Decimal("1e-5")
    assert body["compounding"] == "CONTINUOUS"
    assert body["converged"] is True
    assert body["status"] == "CONVERGED"


def test_yield_solver_negative_yield() -> None:
    """Yield solver handles negative yields where mathematically valid (continuous compounding)."""
    app = _create_test_app()
    client = TestClient(app)

    bond = Bond(
        bond_id="API-NEG-001",
        instrument_type=InstrumentType.FIXED_RATE,
        face_value=Decimal("1000.00"),
        coupon_rate=Decimal("0.01"),
        issue_date=date(2024, 1, 1),
        maturity_date=date(2029, 1, 1),
        coupon_frequency=CouponFrequency.SEMIANNUAL,
        day_count=DayCountConvention.ACT_365_FIXED,
        business_day_convention=BusinessDayConvention.FOLLOWING,
        calendar=CalendarCode.CUSTOM,
        currency="USD",
    )
    # Price at a negative yield with continuous compounding
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "-0.01", CompoundingFrequency.CONTINUOUS
    )

    payload = {
        "bond": {
            "bond_id": "API-NEG-001",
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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "CONTINUOUS",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 200
    body = response.json()

    # Solver should recover the yield within tight tolerance
    assert abs(Decimal(body["yield_rate"]) - Decimal("-0.01")) < Decimal("1e-5")
    assert body["compounding"] == "CONTINUOUS"
    assert body["converged"] is True
    assert body["status"] == "CONVERGED"


def test_yield_solver_invalid_market_price() -> None:
    """Invalid market dirty price returns 400."""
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
        "market_dirty_price": "-100.00",  # Negative price
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "positive" in error["message"].lower()


def test_yield_solver_invalid_initial_guess() -> None:
    """Invalid initial guess returns 400."""
    app = _create_test_app()
    client = TestClient(app)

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
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "0.0475", CompoundingFrequency.SEMIANNUAL
    )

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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "SEMIANNUAL",
        "initial_guess": 100.0,  # Way outside bounds [-1.999..., 10]
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    # Check field_errors for the specific validation message
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any(
        "initial_guess" in fe.get("field", "") or "bounds" in fe.get("message", "").lower()
        for fe in field_errors
    )


def test_yield_solver_invalid_abs_tolerance() -> None:
    """Invalid absolute tolerance returns 400."""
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
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
        "abs_tolerance": 1e-5,  # > 1e-6
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"


def test_yield_solver_invalid_rel_tolerance() -> None:
    """Invalid relative tolerance returns 400."""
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
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
        "rel_tolerance": 1e-7,  # > 1e-8
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"


def test_yield_solver_invalid_max_iterations() -> None:
    """Invalid max iterations returns 400."""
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
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
        "max_iterations": 5,  # < 10
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"


def test_yield_solver_settlement_before_issue_date() -> None:
    """Settlement before issue date returns 400."""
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
        "settlement_date": "2023-12-31",  # Before issue date
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any("before issue date" in fe.get("message", "").lower() for fe in field_errors)


def test_yield_solver_settlement_on_or_after_maturity() -> None:
    """Settlement on or after maturity returns 400."""
    app = _create_test_app()
    client = TestClient(app)

    # Settlement on maturity date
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
        "settlement_date": "2029-01-01",  # On maturity date
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field_errors = error.get("details", {}).get("field_errors", [])
    assert any("before maturity date" in fe.get("message", "").lower() for fe in field_errors)


def test_yield_solver_missing_calendar() -> None:
    """Missing calendar returns 404."""
    app = create_app(calendars=[])  # No calendars registered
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
        "market_dirty_price": "1000.00",
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "CALENDAR_NOT_FOUND"


def test_yield_solver_api_core_parity() -> None:
    """API yield solver result matches direct core call."""
    app = _create_test_app()
    client = TestClient(app)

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
    calendar = standard_calendar("CUSTOM")
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "0.0475", CompoundingFrequency.SEMIANNUAL
    )

    # Call via API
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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "SEMIANNUAL",
    }
    api_response = client.post("/v1/yield/solve", json=payload)
    assert api_response.status_code == 200
    api_body = api_response.json()

    # Call core directly
    core_result = solve_yield(
        bond=bond,
        settlement_date=date(2026, 12, 5),
        market_dirty_price=market_dirty_price,
        compounding=CompoundingFrequency.SEMIANNUAL,
        calendar=calendar,
    )

    assert api_body["yield_rate"] == str(core_result.yield_rate)
    assert api_body["compounding"] == core_result.compounding.name
    assert api_body["iterations"] == core_result.iterations
    assert api_body["converged"] == core_result.converged
    assert api_body["final_residual"] == str(core_result.final_residual)
    assert api_body["status"] == core_result.status.value


def test_yield_solver_decimal_string_serialization() -> None:
    """All numeric values are serialized as strings."""
    app = _create_test_app()
    client = TestClient(app)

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
    market_dirty_price = _price_bond_core(
        bond, date(2026, 12, 5), "0.0475", CompoundingFrequency.SEMIANNUAL
    )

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
        "market_dirty_price": str(market_dirty_price),
        "compounding": "SEMIANNUAL",
    }

    response = client.post("/v1/yield/solve", json=payload)
    assert response.status_code == 200
    body = response.json()

    # All numeric fields should be strings
    assert isinstance(body["yield_rate"], str)
    assert isinstance(body["final_residual"], str)
    assert isinstance(body["iterations"], int)  # iterations is integer
    assert isinstance(body["converged"], bool)



def test_unexpected_value_error_is_sanitized_as_internal_error() -> None:
    """An arbitrary ValueError must not be treated as client input validation."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/unexpected-value-error")
    def raise_unexpected_value_error() -> None:
        raise ValueError("internal implementation detail")

    response = TestClient(app, raise_server_exceptions=False).get("/unexpected-value-error")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "INTERNAL_ERROR"
    assert error["message"] == "An unexpected error occurred"
    assert "internal implementation detail" not in response.text



def test_explicit_api_validation_error_returns_sanitized_400() -> None:
    """Only explicitly translated core input failures receive a 400 response."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/api-validation-error")
    def raise_api_validation_error() -> None:
        raise APIValidationError("internal core detail")

    response = TestClient(app, raise_server_exceptions=False).get("/api-validation-error")

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"] == "Calculation parameters failed core validation"
    assert "internal core detail" not in response.text
