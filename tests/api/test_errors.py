"""Tests for standardized API exception handling."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from bondforge.api.app import create_app
from bondforge.api.errors import CalendarNotFoundError
from bondforge.exceptions import (
    BondForgeError,
    BondValidationError,
    CalculationError,
    ConfigurationError,
    InvalidCurrencyError,
    UnsupportedCurrencyError,
)
from bondforge.market_data.errors import (
    CurveError,
    CurveNotFoundError,
    CurveValidationError,
    CurveValidationIssue,
    ExtrapolationError,
    InterpolationError,
)


def _create_test_app() -> Any:
    """Create an app with a test endpoint that accepts POST for validation testing."""
    app = create_app()

    @app.post("/test/validation")
    def test_validation_endpoint(data: dict[str, Any]) -> dict[str, Any]:
        return {"received": data}

    return app


def test_validation_error_returns_400() -> None:
    client = TestClient(_create_test_app())
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_validation_error_field_path() -> None:
    client = TestClient(_create_test_app())
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    errors = response.json()["error"]["details"]["field_errors"]
    assert isinstance(errors, list)
    assert all("field" in error and "message" in error for error in errors)


def test_error_response_contains_correlated_request_id() -> None:
    client = TestClient(_create_test_app())
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]


@pytest.mark.parametrize(
    ("exception", "status_code", "error_code", "safe_message"),
    [
        (
            CalendarNotFoundError("PRIVATE_CALENDAR"),
            404,
            "CALENDAR_NOT_FOUND",
            "Requested calendar was not found",
        ),
        (
            InvalidCurrencyError("PRIVATE_INPUT"),
            400,
            "INVALID_CURRENCY",
            "Currency code must contain exactly three ASCII letters",
        ),
        (
            UnsupportedCurrencyError("PRIVATE_CURRENCY"),
            400,
            "UNSUPPORTED_CURRENCY",
            "Currency is not supported",
        ),
        (
            BondValidationError("PRIVATE_BOND_DETAIL"),
            400,
            "VALIDATION_ERROR",
            "Bond input validation failed",
        ),
        (
            CurveNotFoundError("PRIVATE_CURVE_ID"),
            404,
            "CURVE_NOT_FOUND",
            "Requested curve was not found",
        ),
        (
            CurveValidationError(
                (CurveValidationIssue(code="PRIVATE_CODE", message="PRIVATE_CURVE_DETAIL"),)
            ),
            400,
            "CURVE_VALIDATION_ERROR",
            "Curve input failed validation",
        ),
        (
            ExtrapolationError("PRIVATE_EXTRAPOLATION_DETAIL"),
            422,
            "EXTRAPOLATION_ERROR",
            "Curve extrapolation is not permitted",
        ),
        (
            InterpolationError("PRIVATE_INTERPOLATION_DETAIL"),
            400,
            "CURVE_ERROR",
            "Curve operation failed",
        ),
        (
            CurveError("PRIVATE_CURVE_DETAIL"),
            400,
            "CURVE_ERROR",
            "Curve operation failed",
        ),
        (
            CalculationError("PRIVATE_CALCULATION_DETAIL"),
            500,
            "CALCULATION_ERROR",
            "A financial calculation failed",
        ),
        (
            ConfigurationError("PRIVATE_CONFIGURATION_DETAIL"),
            500,
            "CONFIGURATION_ERROR",
            "Internal configuration error",
        ),
        (
            BondForgeError("PRIVATE_BASE_DOMAIN_DETAIL"),
            500,
            "INTERNAL_ERROR",
            "An internal error occurred",
        ),
        (
            RuntimeError("PRIVATE_UNEXPECTED_DETAIL"),
            500,
            "INTERNAL_ERROR",
            "An unexpected error occurred",
        ),
    ],
)
def test_domain_exception_mapping_and_message_safety(
    exception: Exception,
    status_code: int,
    error_code: str,
    safe_message: str,
) -> None:
    app = create_app()

    def raise_domain_error() -> None:
        raise exception

    app.add_api_route("/test/domain-error", raise_domain_error, methods=["GET"])
    response = TestClient(app, raise_server_exceptions=False).get("/test/domain-error")

    assert response.status_code == status_code
    payload = response.json()["error"]
    assert payload["code"] == error_code
    assert payload["message"] == safe_message
    assert "PRIVATE_" not in response.text
    assert payload["request_id"] == response.headers["X-Request-ID"]


def test_unexpected_error_response_has_request_id_header() -> None:
    """Server errors retain the correlation ID and do not expose exception text."""
    app = create_app()

    def raise_unexpected_error() -> None:
        raise RuntimeError("PRIVATE_TRACE_DETAIL")

    app.add_api_route("/test/unexpected-error", raise_unexpected_error, methods=["GET"])
    request_id = "correlation-test-123"
    response = TestClient(app, raise_server_exceptions=False).get(
        "/test/unexpected-error",
        headers={"X-Request-ID": request_id},
    )

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["request_id"] == request_id
    assert "PRIVATE_TRACE_DETAIL" not in response.text


def test_unknown_route_uses_standardized_not_found_envelope() -> None:
    response = TestClient(create_app()).get("/not-a-real-route")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert response.json()["error"]["message"] == "Requested resource was not found"
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]


def test_method_not_allowed_uses_standardized_envelope_and_preserves_allow() -> None:
    app = create_app()

    @app.get("/test/read-only")
    def read_only() -> dict[str, bool]:
        return {"ok": True}

    response = TestClient(app).post("/test/read-only")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert response.headers["Allow"] == "GET"
    assert response.headers["X-Request-ID"] == response.json()["error"]["request_id"]


def test_http_exception_detail_is_not_exposed() -> None:
    app = create_app()

    def raise_http_error() -> None:
        raise HTTPException(status_code=400, detail="PRIVATE_INTERNAL_DETAIL")

    app.add_api_route("/test/http-error", raise_http_error, methods=["GET"])
    response = TestClient(app).get("/test/http-error")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BAD_REQUEST"
    assert "PRIVATE_INTERNAL_DETAIL" not in response.text
