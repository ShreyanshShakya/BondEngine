"""Tests for the request ID middleware."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from bondforge.api.app import create_app

REQUEST_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def is_valid_request_id(value: str) -> bool:
    """Check if a request ID matches the validation pattern."""
    return bool(REQUEST_ID_PATTERN.fullmatch(value))


def _create_test_app() -> Any:
    """Create an app with a test endpoint that accepts POST."""
    app = create_app()

    @app.post("/test/validation")
    def test_validation_endpoint(data: dict[str, Any]) -> dict[str, Any]:
        return {"received": data}

    return app


def test_missing_request_id_generated() -> None:
    """Missing request ID is generated."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert is_valid_request_id(request_id)
    # Verify it is a valid UUID4
    uuid_obj = UUID(request_id)
    assert uuid_obj.version == 4


def test_valid_request_id_preserved() -> None:
    """Valid incoming request ID is preserved."""
    app = create_app()
    client = TestClient(app)
    valid_id = "valid-request-id-123"
    response = client.get("/health", headers={"X-Request-ID": valid_id})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == valid_id


def test_invalid_characters_replaced() -> None:
    """Invalid characters in request ID cause generation of new ID."""
    app = create_app()
    client = TestClient(app)
    invalid_id = "invalid@id!"
    response = client.get("/health", headers={"X-Request-ID": invalid_id})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != invalid_id
    assert is_valid_request_id(request_id)
    # Verify it is a valid UUID4
    uuid_obj = UUID(request_id)
    assert uuid_obj.version == 4


def test_empty_request_id_replaced() -> None:
    """Empty request ID is replaced."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health", headers={"X-Request-ID": ""})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != ""
    assert is_valid_request_id(request_id)


def test_overlength_request_id_replaced() -> None:
    """Overlength request ID is replaced."""
    app = create_app()
    client = TestClient(app)
    long_id = "a" * 65  # Longer than 64 chars
    response = client.get("/health", headers={"X-Request-ID": long_id})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != long_id
    assert len(request_id) <= 64
    assert is_valid_request_id(request_id)


def test_error_response_contains_request_id() -> None:
    """Error responses contain the request ID."""
    app = _create_test_app()
    client = TestClient(app)
    # Trigger a validation error by sending invalid JSON
    response = client.post("/test/validation", content="invalid json")
    assert response.status_code == 400  # Validation error returns 400
    assert "X-Request-ID" in response.headers


def test_request_id_isolation() -> None:
    """Multiple requests get independent request IDs."""
    app = create_app()
    client = TestClient(app)
    ids: set[str] = set()
    for _ in range(10):
        response = client.get("/health")
        request_id = response.headers.get("X-Request-ID")
        assert request_id is not None
        ids.add(request_id)
    # All 10 requests should have different IDs (extremely likely with UUID4)
    assert len(ids) == 10


def test_max_length_request_id_accepted() -> None:
    """Request ID at maximum length (64) is accepted."""
    app = create_app()
    client = TestClient(app)
    max_id = "a" * 64
    response = client.get("/health", headers={"X-Request-ID": max_id})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == max_id



def test_invalid_request_id_is_logged_without_untrusted_value(caplog: Any) -> None:
    """Invalid request IDs are diagnosed without logging attacker-controlled input."""
    import logging

    app = create_app()
    client = TestClient(app)
    untrusted_id = "private-value@must-not-be-logged"

    with caplog.at_level(logging.WARNING, logger="bondforge.api.middleware"):
        response = client.get("/health", headers={"X-Request-ID": untrusted_id})

    assert response.status_code == 200
    assert "Rejected invalid X-Request-ID header" in caplog.text
    assert any(
        getattr(record, "reason", None) == "invalid_characters"
        for record in caplog.records
    )
    assert untrusted_id not in caplog.text


def test_empty_request_id_is_logged_as_invalid(caplog: Any) -> None:
    """An explicitly supplied empty request ID is logged as invalid."""
    import logging

    with caplog.at_level(logging.WARNING, logger="bondforge.api.middleware"):
        response = TestClient(create_app()).get("/health", headers={"X-Request-ID": ""})

    assert response.status_code == 200
    assert any(getattr(record, "reason", None) == "empty" for record in caplog.records)
