"""BondForge API application factory."""

from __future__ import annotations

import os
from collections.abc import Iterable

from fastapi import FastAPI

from bondforge import __version__
from bondforge.calendars import HolidayCalendar, official_calendar, standard_calendar
from bondforge.enums import CalendarCode
from bondforge.market_data import CurveRegistry

from .dependencies import CalendarProvider
from .errors import register_exception_handlers
from .middleware import RequestIDMiddleware
from .routers.analytics import router as analytics_router
from .routers.health import router as health_router
from .routers.pricing import router as pricing_router


_WEEKEND_ONLY_CALENDARS_ENV = "BONDFORGE_WEEKEND_ONLY_CALENDARS"
_OFFICIAL_CALENDARS_ENV = "BONDFORGE_OFFICIAL_CALENDARS"


def _configured_weekend_only_calendars() -> tuple[HolidayCalendar, ...]:
    """Build explicitly configured weekend-only calendars for local/bootstrap use.

    The default CUSTOM calendar makes a fresh Docker image usable immediately.
    These generated instances contain no public-holiday dates. Select the
    separate official-calendar setting to load bundled market datasets.
    """
    configured = os.environ.get(_WEEKEND_ONLY_CALENDARS_ENV, "CUSTOM")
    if not configured.strip():
        return ()

    calendars: list[HolidayCalendar] = []
    for item in configured.split(","):
        code_text = item.strip().upper()
        if not code_text:
            raise ValueError(f"{_WEEKEND_ONLY_CALENDARS_ENV} contains an empty calendar code")
        try:
            code = CalendarCode(code_text)
        except ValueError as exc:
            valid_codes = ", ".join(code.value for code in CalendarCode)
            raise ValueError(
                f"Invalid calendar code {code_text!r} in {_WEEKEND_ONLY_CALENDARS_ENV}; "
                f"valid codes: {valid_codes}"
            ) from exc
        calendars.append(standard_calendar(code))
    return tuple(calendars)


def _configured_official_calendars() -> tuple[HolidayCalendar, ...]:
    """Load explicitly selected bundled market calendars."""
    configured = os.environ.get(_OFFICIAL_CALENDARS_ENV, "")
    if not configured.strip():
        return ()

    calendars: list[HolidayCalendar] = []
    for item in configured.split(","):
        code_text = item.strip().upper()
        if not code_text:
            raise ValueError(f"{_OFFICIAL_CALENDARS_ENV} contains an empty calendar code")
        try:
            code = CalendarCode(code_text)
            calendars.append(official_calendar(code))
        except ValueError as exc:
            valid_codes = ", ".join(
                code.value for code in CalendarCode if code is not CalendarCode.CUSTOM
            )
            raise ValueError(
                f"Invalid official calendar code {code_text!r} in {_OFFICIAL_CALENDARS_ENV}; "
                f"valid codes: {valid_codes}"
            ) from exc
    return tuple(calendars)


def create_app(
    *,
    calendars: Iterable[HolidayCalendar] | None = None,
    curve_registry: CurveRegistry | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        calendars: Optional iterable of HolidayCalendar instances to register.
                   If None, weekend-only calendars are bootstrapped from
                   BONDFORGE_WEEKEND_ONLY_CALENDARS (default: CUSTOM) and
                   BONDFORGE_OFFICIAL_CALENDARS (default: empty). Pass an
                   explicit iterable to override both environment settings.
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
        calendar_provider = CalendarProvider(
            (*_configured_weekend_only_calendars(), *_configured_official_calendars())
        )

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
