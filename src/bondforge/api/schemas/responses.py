"""Common API schemas."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
    """Response schema for bond pricing (yield-based and curve-based)."""

    model_config = ConfigDict(extra="forbid")

    bond_id: str = Field(..., description="Bond identifier")
    currency: str = Field(..., description="ISO 4217 currency code")
    settlement_date: date = Field(..., description="Settlement date for pricing")
    pricing_method: str = Field(..., description="Pricing method used (YIELD_BASED or CURVE_BASED)")
    clean_price: str = Field(..., description="Clean price as decimal string")
    dirty_price: str = Field(..., description="Dirty price as decimal string")
    accrued_interest: str = Field(..., description="Accrued interest as decimal string")
    discount_curve_id: str | None = Field(
        default=None,
        description="Curve identifier used for curve-based pricing; null for yield-based pricing",
    )
    cash_flows: list[CashFlowResponse] = Field(
        default_factory=list,
        description="Typed cash-flow details with monetary values serialized as strings",
    )


class SensitivityResponse(BaseModel):
    """Response schema for price sensitivity analysis."""

    model_config = ConfigDict(extra="forbid")

    base_price: str = Field(..., description="Base dirty price as decimal string")
    shocked_prices: dict[str, str] = Field(
        ..., description="Shocked prices by scenario name as decimal strings"
    )
    price_changes: dict[str, str] = Field(
        ..., description="Price changes by scenario name as decimal strings"
    )
    dv01: str = Field(..., description="DV01 as decimal string")
    convexity_adjustment: str = Field(..., description="Convexity adjustment as decimal string")


class YieldSolverResponse(BaseModel):
    """Response schema for yield solving."""

    model_config = ConfigDict(extra="forbid")

    yield_rate: str = Field(..., description="Solved yield rate as decimal string")
    compounding: str = Field(..., description="Compounding frequency used")
    iterations: int = Field(..., description="Number of iterations performed")
    converged: bool = Field(..., description="Whether the solver converged")
    final_residual: str = Field(..., description="Final residual as decimal string")
    status: str = Field(
        ...,
        description="Solver terminal status (CONVERGED, MAX_ITER, DOMAIN_ERROR, BRACKET_FAILED)",
    )


class ElasticityResponse(BaseModel):
    """Theoretical constant-elasticity demand result; no optimal price is implied."""

    model_config = ConfigDict(extra="forbid")

    reference_price: str = Field(..., description="Reference clean price P0")
    reference_quantity: str = Field(..., description="Reference quantity Q0")
    elasticity: str = Field(..., description="Price elasticity epsilon")
    current_price: str = Field(..., description="Current clean price")
    implied_quantity: str = Field(..., description="Quantity implied by the demand curve")
    revenue_at_current: str = Field(..., description="Current price multiplied by implied quantity")


class AnalyticsResponse(BaseModel):
    """Response schema for bond analytics."""

    model_config = ConfigDict(extra="forbid")

    yield_to_maturity: str = Field(..., description="Yield to maturity as decimal string")
    macaulay_duration: str = Field(..., description="Macaulay duration as decimal string")
    modified_duration: str = Field(..., description="Modified duration as decimal string")
    convexity: str = Field(..., description="Convexity as decimal string")
    dv01: str = Field(..., description="DV01 as decimal string")
    price_sensitivity: SensitivityResponse = Field(..., description="Price sensitivity analysis")
    demand_elasticity: ElasticityResponse | None = Field(
        default=None, description="Optional theoretical demand and revenue estimate"
    )


class BatchFieldError(BaseModel):
    """Sanitized field-level error for one batch item."""

    model_config = ConfigDict(extra="forbid")

    field: str
    message: str


class BatchItemError(BaseModel):
    """Error information for a failed batch item."""

    model_config = ConfigDict(extra="forbid")

    category: Literal["VALIDATION", "CALCULATION"]
    code: str = Field(..., description="Machine-readable item error code")
    message: str = Field(..., description="Sanitized item error message")
    field_errors: list[BatchFieldError] = Field(default_factory=list)


class BatchPricingItemResponse(BaseModel):
    """Result for one input item; index preserves original request ordering."""

    model_config = ConfigDict(extra="forbid")

    index: int = Field(..., ge=0)
    status: Literal["SUCCESS", "FAILED"]
    result: PricingResponse | None = None
    error: BatchItemError | None = None

    @model_validator(mode="after")
    def _validate_outcome(self) -> BatchPricingItemResponse:
        """Require exactly one payload consistent with the item status."""
        if self.status == "SUCCESS" and (self.result is None or self.error is not None):
            raise ValueError("Successful batch items require result and must not include error")
        if self.status == "FAILED" and (self.error is None or self.result is not None):
            raise ValueError("Failed batch items require error and must not include result")
        return self


class BatchPricingSummary(BaseModel):
    """Aggregate batch outcome counts."""

    model_config = ConfigDict(extra="forbid")

    total: int = Field(..., ge=0)
    succeeded: int = Field(..., ge=0)
    failed: int = Field(..., ge=0)
    validation_errors: int = Field(..., ge=0)
    calculation_errors: int = Field(..., ge=0)

    @model_validator(mode="after")
    def _validate_counts(self) -> BatchPricingSummary:
        """Enforce aggregate count invariants."""
        if self.total != self.succeeded + self.failed:
            raise ValueError("total must equal succeeded plus failed")
        if self.failed != self.validation_errors + self.calculation_errors:
            raise ValueError("failed must equal validation_errors plus calculation_errors")
        return self


class BatchPricingResponse(BaseModel):
    """Ordered per-item outcomes and aggregate counts."""

    model_config = ConfigDict(extra="forbid")

    results: list[BatchPricingItemResponse]
    summary: BatchPricingSummary
