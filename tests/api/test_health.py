"""Tests for the health endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from bondforge import __version__
from bondforge.api.app import create_app


def test_health_endpoint_returns_200():
    """Health endpoint returns HTTP 200."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200


def test_health_response_schema():
    """Health response has correct schema."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert "status" in data
    assert "version" in data
    assert len(data) == 2  # Exactly two fields


def test_health_version_matches_package():
    """Health version matches package version."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert data["version"] == __version__


def test_health_status_is_healthy():
    """Health status is healthy."""
    app = create_app()
    client = TestClient(app)
    response = client.get("/health")
    data = response.json()
    assert data["status"] == "healthy"
