"""Common API schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


def _decimal_serializer(v: Decimal) -> str:
    """Serialize Decimal as string to preserve precision."""
    return str(v)


MonetaryString = Annotated[str, Field(..., description="Monetary value as decimal string")]
MonetaryDecimal = Annotated[Decimal, Field(..., serialization=lambda v: str(v))]


class HealthResponse(BaseModel):
    """Health check response."""

    model_config = ConfigDict(extra="forbid")

    status: str
    version: str


class CashFlowResponse(BaseModel):
    """Response schema for a single cash flow."""

    model_config = ConfigDict(extra="forbid")

    period: int = Field(..., description="Cash flow period number")
    payment_date: date = Field(..., description="Payment date for this cash flow")
    coupon_amount: str = Field(..., description="Coupon amount as decimal string")
    principal_amount: str = Field(..., description="Principal amount as decimal string")
    total_amount: str = Field(..., description="Total cash flow amount as decimal string")
    year_fraction: str = Field(..., description="Year fraction for this period as decimal string")


class PricingResponse(BaseModel):
    """Response schema for yield-based bond pricing."""

    model_config = ConfigDict(extra="forbid")

    bond_id: str = Field(..., description="Bond identifier")
    currency: str = Field(..., description="ISO 4217 currency code")
    settlement_date: date = Field(..., description="Settlement date for pricing")
    pricing_method: str = Field(..., description="Pricing method used")
    clean_price: str = Field(..., description="Clean price as decimal string")
    dirty_price: str = Field(..., description="Dirty price as decimal string")
    accrued_interest: str = Field(..., description="Accrued interest as decimal string")
    cash_flows: list[dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "List of cash flows with period, payment_date, coupon_amount, "
            "principal_amount, total_amount, year_fraction"
        ),
    )
