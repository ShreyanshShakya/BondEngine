"""BondForge API application factory."""

from __future__ import annotations

from collections.abc import Iterable

from fastapi import FastAPI

from bondforge import __version__
from bondforge.calendars import HolidayCalendar
from bondforge.market_data import CurveRegistry

from .dependencies import CalendarProvider
from .errors import register_exception_handlers
from .middleware import RequestIDMiddleware
from .routers.analytics import router as analytics_router
from .routers.health import router as health_router
from .routers.pricing import router as pricing_router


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
            "HTTP interface for the BondForge fixed-income engine. "
            "This release exposes process health, yield-based single-bond pricing, "
            "curve-based single-bond pricing, yield solving, bond analytics, "
            "ordered batch yield-based pricing, and ordered batch curve-based pricing. "
            "Curve management is reserved for a later phase."
        ),
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_tags=[
            {"name": "Health", "description": "Process liveness endpoint"},
            {
                "name": "Pricing",
                "description": ("Yield-based and curve-based bond pricing endpoints"),
            },
            {
                "name": "Analytics",
                "description": "Yield solving and bond risk analytics endpoints",
            },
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
    app.include_router(pricing_router)
    app.include_router(analytics_router)

    return app


# Importing this module requires the optional API dependencies.
# The core "bondforge" package does not import this module.
app = create_app()
