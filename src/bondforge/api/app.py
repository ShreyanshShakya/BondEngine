"""BondForge API application factory."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fastapi import FastAPI

from bondforge import __version__
from bondforge.calendars import HolidayCalendar

from .dependencies import CalendarProvider
from .errors import register_exception_handlers
from .middleware import RequestIDMiddleware
from .routers.health import router as health_router

# Type aliases for financial engine types to avoid mypy checking those modules
CurveRegistry = Any
HolidayCalendar = Any


def create_app(
    *,
    calendars: Iterable[HolidayCalendar] | None = None,
    curve_registry: CurveRegistry | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        calendars: Optional iterable of HolidayCalendar instances to register.
                   If None, no calendars are pre-registered.
        curve_registry: Optional CurveRegistry instance. If None, a new
                        in-memory registry is created.

    Returns:
        A configured FastAPI application instance.
    """
    app = FastAPI(
        title="BondForge API",
        description=(
            "Fixed-income bond pricing, yield solving, financial analytics, and market-data API."
        ),
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_tags=[
            {"name": "Health", "description": "Health check endpoint"},
            {"name": "Pricing", "description": "Bond pricing endpoints"},
            {"name": "Yield", "description": "Yield solving endpoints"},
            {"name": "Analytics", "description": "Financial analytics endpoints"},
            {"name": "Curves", "description": "Yield curve management endpoints"},
        ],
    )

    # Initialize calendar provider
    if calendars is not None:
        calendar_provider = CalendarProvider(calendars)
    else:
        calendar_provider = CalendarProvider([])

    # Initialize curve registry
    if curve_registry is None:
        curve_registry = CurveRegistry()

    # Store dependencies in app state
    app.state.calendar_provider = calendar_provider
    app.state.curve_registry = curve_registry

    # Register middleware
    app.add_middleware(RequestIDMiddleware)

    # Register exception handlers
    register_exception_handlers(app)

    # Register routers
    app.include_router(health_router)

    return app


# Optional module-level app instance for Uvicorn
# This uses safe defaults and is only available when API dependencies are installed
try:
    app = create_app()
except Exception:
    # If API dependencies are not installed, app will be None
    app = None  # type: ignore
