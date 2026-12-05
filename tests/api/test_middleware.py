"""Tests for request ID and response security middleware."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from bondforge.api.app import create_app

REQUEST_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

EXPECTED_SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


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
    response = TestClient(create_app()).get("/health")
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert is_valid_request_id(request_id)
    uuid_obj = UUID(request_id)
    assert uuid_obj.version == 4


def test_valid_request_id_preserved() -> None:
    response = TestClient(create_app()).get(
        "/health", headers={"X-Request-ID": "valid-request-id-123"}
    )
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == "valid-request-id-123"


def test_invalid_characters_replaced() -> None:
    response = TestClient(create_app()).get("/health", headers={"X-Request-ID": "invalid@id!"})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != "invalid@id!"
    assert is_valid_request_id(request_id)
    assert UUID(request_id).version == 4


def test_empty_request_id_replaced() -> None:
    response = TestClient(create_app()).get("/health", headers={"X-Request-ID": ""})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != ""
    assert is_valid_request_id(request_id)


def test_overlength_request_id_replaced() -> None:
    response = TestClient(create_app()).get("/health", headers={"X-Request-ID": "a" * 65})
    assert response.status_code == 200
    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    assert request_id != "a" * 65
    assert len(request_id) <= 64
    assert is_valid_request_id(request_id)
    assert UUID(request_id).version == 4


def test_error_response_contains_request_id() -> None:
    response = TestClient(_create_test_app()).post("/test/validation", content="invalid json")
    assert response.status_code == 400
    assert "X-Request-ID" in response.headers


def test_request_id_isolation() -> None:
    client = TestClient(create_app())
    ids: set[str] = set()
    for _ in range(10):
        response = client.get("/health")
        request_id = response.headers.get("X-Request-ID")
        assert request_id is not None
        ids.add(request_id)
    assert len(ids) == 10


def test_max_length_request_id_accepted() -> None:
    max_id = "a" * 64
    response = TestClient(create_app()).get("/health", headers={"X-Request-ID": max_id})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == max_id


def test_invalid_request_id_is_logged_without_untrusted_value(caplog: Any) -> None:
    import logging

    untrusted_id = "private-value@must-not-be-logged"
    with caplog.at_level(logging.WARNING, logger="bondforge.api.middleware"):
        response = TestClient(create_app()).get("/health", headers={"X-Request-ID": untrusted_id})

    assert response.status_code == 200
    assert "Rejected invalid X-Request-ID header" in caplog.text
    assert any(getattr(record, "reason", None) == "invalid_characters" for record in caplog.records)
    assert untrusted_id not in caplog.text


def test_empty_request_id_is_logged_as_invalid(caplog: Any) -> None:
    import logging

    with caplog.at_level(logging.WARNING, logger="bondforge.api.middleware"):
        response = TestClient(create_app()).get("/health", headers={"X-Request-ID": ""})

    assert response.status_code == 200
    assert any(getattr(record, "reason", None) == "empty" for record in caplog.records)


def test_security_headers_are_applied_to_success_responses() -> None:
    response = TestClient(create_app()).get("/health")

    for header, expected in EXPECTED_SECURITY_HEADERS.items():
        assert response.headers[header] == expected


def test_security_headers_are_applied_to_error_responses() -> None:
    response = TestClient(create_app()).get("/route-that-does-not-exist")

    assert response.status_code == 404
    for header, expected in EXPECTED_SECURITY_HEADERS.items():
        assert response.headers[header] == expected
