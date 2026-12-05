"""Pricing router for yield-based and curve-based bond pricing."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from bondforge.api.dependencies import (
    CalendarProvider,
    CurveRegistry,
    get_calendar_provider,
    get_curve_registry,
)
from bondforge.api.schemas.requests import (
    BatchPricingRequest,
    CurveBatchPricingRequest,
    CurvePricingRequest,
    PricingRequest,
)
from bondforge.api.schemas.responses import BatchPricingResponse, PricingResponse
from bondforge.api.services.pricing import (
    calculate_batch_pricing,
    calculate_curve_batch_pricing,
    calculate_curve_pricing,
    calculate_pricing,
)

router = APIRouter(prefix="/v1/pricing", tags=["Pricing"])


@router.post(
    "",
    response_model=PricingResponse,
    summary="Calculate yield-based bond price",
    description=(
        "Calculate the price of a bond given a yield rate. Supports fixed-rate and "
        "zero-coupon bonds with all supported day-count conventions, coupon frequencies, "
        "business-day conventions, and registered calendars."
    ),
    responses={
        200: {"description": "Successful pricing result"},
        400: {
            "description": (
                "Validation error (malformed request, invalid inputs, unsupported currency, "
                "invalid yield domain)"
            )
        },
        404: {"description": "Calendar not found"},
        500: {"description": "Internal calculation error"},
    },
)
def price_bond(
    pricing_request: PricingRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
) -> PricingResponse:
    """Calculate yield-based bond price.

    Args:
        pricing_request: Validated pricing request containing bond specification,
            settlement date, yield rate, and compounding.
        calendar_provider: Injected calendar provider for calendar resolution.

    Returns:
        Pricing result with clean price, dirty price, accrued interest, and cash flows.

    Raises:
        400: Validation error, invalid currency, unsupported currency, invalid yield domain.
        404: Calendar not found.
        500: Calculation error or unexpected internal error.
    """
    # The calculate_pricing function handles all business logic and raises
    # appropriate domain exceptions that are handled by the centralized
    # exception handlers.
    result = calculate_pricing(pricing_request, calendar_provider)
    return result


@router.post(
    "/curve",
    response_model=PricingResponse,
    summary="Calculate curve-based bond price",
    description=(
        "Calculate the price of a bond using a registered discount curve. "
        "Supports fixed-rate and zero-coupon bonds with all supported "
        "day-count conventions, coupon frequencies, business-day conventions, "
        "and registered calendars."
    ),
    responses={
        200: {"description": "Successful pricing result"},
        400: {
            "description": (
                "Validation error (malformed request, invalid inputs, unsupported currency, "
                "currency mismatch, invalid settlement date)"
            )
        },
        404: {"description": "Calendar or curve not found"},
        422: {"description": "Extrapolation error (settlement beyond curve range)"},
        500: {"description": "Internal calculation error"},
    },
)
def price_bond_curve(
    pricing_request: CurvePricingRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
    curve_registry: CurveRegistry = Depends(get_curve_registry),  # noqa: B008
) -> PricingResponse:
    """Calculate curve-based bond price.

    Args:
        pricing_request: Validated curve pricing request containing bond specification,
            settlement date, curve ID, and optional ex-coupon override.
        calendar_provider: Injected calendar provider for calendar resolution.
        curve_registry: Injected curve registry for curve resolution.

    Returns:
        Pricing result with clean price, dirty price, accrued interest,
        discount curve ID, and cash flows.

    Raises:
        400: Validation error, currency mismatch, invalid settlement date.
        404: Calendar or curve not found.
        422: Extrapolation error (settlement beyond curve range).
        500: Calculation error or unexpected internal error.
    """
    # The calculate_curve_pricing function handles all business logic and raises
    # appropriate domain exceptions that are handled by the centralized
    # exception handlers.
    result = calculate_curve_pricing(pricing_request, calendar_provider, curve_registry)
    return result


@router.post(
    "/batch",
    response_model=BatchPricingResponse,
    summary="Calculate multiple yield-based bond prices",
    description=(
        "Process up to 10,000 yield-based pricing requests independently. "
        "Each result retains its zero-based input index; invalid or failed items "
        "do not prevent other items from being priced."
    ),
    responses={
        200: {"description": "Batch processed; inspect per-item outcomes and summary"},
        400: {"description": "Invalid top-level batch structure or request count"},
    },
)
def price_bond_batch(
    batch_request: BatchPricingRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
) -> BatchPricingResponse:
    """Process an ordered batch of independent yield-based pricing requests."""
    return calculate_batch_pricing(batch_request, calendar_provider)



@router.post(
    "/curve/batch",
    response_model=BatchPricingResponse,
    summary="Calculate multiple curve-based bond prices",
    description=(
        "Process up to 10,000 curve-based pricing requests independently. "
        "Each result retains its zero-based input index; invalid or failed items "
        "do not prevent other items from being priced."
    ),
    responses={
        200: {"description": "Batch processed; inspect per-item outcomes and summary"},
        400: {"description": "Invalid top-level batch structure or request count"},
    },
)
def price_bond_curve_batch(
    batch_request: CurveBatchPricingRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
    curve_registry: CurveRegistry = Depends(get_curve_registry),  # noqa: B008
) -> BatchPricingResponse:
    """Process an ordered batch of independent curve-based pricing requests."""
    return calculate_curve_batch_pricing(batch_request, calendar_provider, curve_registry)
