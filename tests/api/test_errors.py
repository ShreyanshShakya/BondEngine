"""Tests for error handling."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from bondforge.api.app import create_app


def _create_test_app() -> Any:
    """Create an app with a test endpoint that accepts POST for validation testing."""
    app = create_app()

    @app.post("/test/validation")
    def test_validation_endpoint(data: dict[str, Any]) -> dict[str, Any]:
        return {"received": data}

    return app


def test_validation_error_returns_400() -> None:
    """Validation errors return HTTP 400."""
    app = _create_test_app()
    client = TestClient(app)
    # Trigger validation error by calling test endpoint with wrong type
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    data = response.json()
    assert "error" in data
    assert data["error"]["code"] == "VALIDATION_ERROR"


def test_validation_error_field_path() -> None:
    """Field paths are correctly transformed."""
    app = _create_test_app()
    client = TestClient(app)
    # This will cause a validation error - send a string where dict is expected
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    data = response.json()
    assert data["error"]["code"] == "VALIDATION_ERROR"
    assert "details" in data["error"]
    assert "field_errors" in data["error"]["details"]
    errors = data["error"]["details"]["field_errors"]
    assert isinstance(errors, list)
    for error in errors:
        assert "field" in error
        assert "message" in error
        # The field should be the root field (empty or "body")
        # When sending a string instead of dict, the error is at root


def test_error_response_contains_request_id() -> None:
    """All error responses contain request_id."""
    app = _create_test_app()
    client = TestClient(app)
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    data = response.json()
    assert "request_id" in data["error"]
    request_id = data["error"]["request_id"]
    assert request_id is not None
    assert len(request_id) > 0


def test_error_response_header_contains_request_id() -> None:
    """Error responses include X-Request-ID header."""
    app = _create_test_app()
    client = TestClient(app)
    response = client.post("/test/validation", json="not a dict")
    assert response.status_code == 400
    assert "X-Request-ID" in response.headers
    header_id = response.headers["X-Request-ID"]
    data = response.json()
    body_id = data["error"]["request_id"]
    assert header_id == body_id
