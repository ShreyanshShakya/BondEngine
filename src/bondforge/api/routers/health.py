"""Health check router."""

from __future__ import annotations

from fastapi import APIRouter

from bondforge import __version__
from bondforge.api.schemas.responses import HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="Health check",
    description="Returns the health status of the API service.",
)
def health_check() -> HealthResponse:
    """Return the service health status."""
    return HealthResponse(status="healthy", version=__version__)
