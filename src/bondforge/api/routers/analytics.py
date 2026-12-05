"""Analytics router for yield solving and bond analytics."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from bondforge.api.dependencies import (
    CalendarProvider,
    get_calendar_provider,
)
from bondforge.api.schemas.requests import AnalyticsRequest, YieldSolverRequest
from bondforge.api.schemas.responses import AnalyticsResponse, YieldSolverResponse
from bondforge.api.services.analytics import calculate_analytics_endpoint, calculate_yield_solver

router = APIRouter(prefix="/v1", tags=["Analytics"])


@router.post(
    "/yield/solve",
    response_model=YieldSolverResponse,
    summary="Solve yield to maturity from market dirty price",
    description=(
        "Solve for the yield to maturity (YTM) of a bond given its market dirty price. "
        "Supports fixed-rate and zero-coupon bonds with all supported "
        "day-count conventions, coupon frequencies, business-day conventions, "
        "and registered calendars. Uses a bounded safeguarded Newton-Raphson "
        "solver with Brent-Dekker fallback."
    ),
    responses={
        200: {"description": "Successful yield solution (may be non-converged)"},
        400: {
            "description": (
                "Validation error (malformed request, invalid inputs, unsupported currency, "
                "invalid yield domain, invalid initial guess, invalid tolerances, "
                "invalid max iterations, settlement date out of bounds)"
            )
        },
        404: {"description": "Calendar not found"},
        500: {"description": "Internal calculation error"},
    },
)
def solve_yield_endpoint(
    solver_request: YieldSolverRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
) -> YieldSolverResponse:
    """Solve yield to maturity from market dirty price.

    Args:
        solver_request: Validated yield solver request containing bond specification,
            settlement date, market dirty price, compounding, and solver parameters.
        calendar_provider: Injected calendar provider for calendar resolution.

    Returns:
        Yield solution with yield rate, compounding, iterations, convergence flag,
        final residual, and solver status.

    Raises:
        400: Validation error, invalid currency, invalid yield domain, invalid initial guess,
            invalid tolerances, invalid max iterations, settlement before issue date,
            settlement on or after maturity.
        404: Calendar not found.
        500: Calculation error or unexpected internal error.
    """
    # The calculate_yield_solver function handles all business logic and raises
    # appropriate domain exceptions that are handled by the centralized
    # exception handlers.
    result = calculate_yield_solver(solver_request, calendar_provider)
    return result


@router.post(
    "/analytics",
    response_model=AnalyticsResponse,
    summary="Calculate bond analytics",
    description=(
        "Calculate comprehensive bond analytics including yield to maturity, "
        "Macaulay duration, modified duration, convexity, DV01, and price "
        "sensitivity under multiple yield-shock scenarios, with optional caller-configured "
        "constant-elasticity demand and revenue estimates. Supports fixed-rate "
        "and zero-coupon bonds with all supported day-count conventions, "
        "coupon frequencies, business-day conventions, and registered calendars."
    ),
    responses={
        200: {"description": "Successful analytics calculation"},
        400: {
            "description": (
                "Validation error (malformed request, invalid inputs, unsupported currency, "
                "invalid yield domain, settlement date out of bounds)"
            )
        },
        404: {"description": "Calendar not found"},
        500: {"description": "Internal calculation error"},
    },
)
def analytics_endpoint(
    analytics_request: AnalyticsRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
) -> AnalyticsResponse:
    """Calculate bond analytics.

    Args:
        analytics_request: Validated analytics request containing bond specification,
            settlement date, yield rate, compounding, and optional ex-coupon override.
        calendar_provider: Injected calendar provider for calendar resolution.

    Returns:
        Analytics result with all risk measures and price sensitivity scenarios.

    Raises:
        400: Validation error, invalid currency, invalid yield domain, settlement before
            issue date, settlement on or after maturity.
        404: Calendar not found.
        500: Calculation error or unexpected internal error.
    """
    # The calculate_analytics_endpoint function handles all business logic and raises
    # appropriate domain exceptions that are handled by the centralized
    # exception handlers.
    result = calculate_analytics_endpoint(analytics_request, calendar_provider)
    return result
