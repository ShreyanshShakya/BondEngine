"""API foundation module for BondForge.

This module provides the FastAPI application factory and core API infrastructure.
FastAPI is an optional dependency - the core package remains usable without it.
"""

from bondforge.api.dependencies import (
    CalendarProvider,
    CurveRegistry,
    get_calendar_provider,
    get_curve_registry,
)

__all__ = [
    "CalendarProvider",
    "CurveRegistry",
    "get_calendar_provider",
    "get_curve_registry",
]
