"""Pricing router for yield-based bond pricing."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from bondforge.api.dependencies import CalendarProvider, get_calendar_provider
from bondforge.api.schemas.requests import PricingRequest
from bondforge.api.services.pricing import calculate_pricing

router = APIRouter(prefix="/v1/pricing", tags=["Pricing"])


@router.post(
    "",
    response_model=None,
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
    request: Request,
    pricing_request: PricingRequest,
    calendar_provider: CalendarProvider = Depends(get_calendar_provider),  # noqa: B008
) -> dict[str, Any]:
    """Calculate yield-based bond price.

    Args:
        request: FastAPI request object for metadata.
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
