"""Request schemas for the pricing API."""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from bondforge.enums import (
    COMPOUNDING_PERIODS,
    BusinessDayConvention,
    CalendarCode,
    CompoundingFrequency,
    CouponFrequency,
    DayCountConvention,
    ExCouponConvention,
    GenerationMode,
    InstrumentType,
    StubConvention,
)


def _validate_decimal_string(value: object) -> str:
    """Validate a finite Decimal supplied as a JSON string."""
    if not isinstance(value, str):
        raise ValueError("Decimal values must be supplied as strings")
    if not value or not value.strip():
        raise ValueError("Empty string is not a valid decimal")
    try:
        parsed = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid decimal format") from exc
    if not parsed.is_finite():
        raise ValueError("Decimal value must be finite")
    return value


def _validate_positive_decimal(value: str) -> str:
    """Validate that a decimal string represents a positive number."""
    value = _validate_decimal_string(value)
    if Decimal(value) <= 0:
        raise ValueError("Value must be positive")
    return value


def _validate_non_negative_decimal(value: str) -> str:
    """Validate that a decimal string represents a non-negative number."""
    value = _validate_decimal_string(value)
    if Decimal(value) < 0:
        raise ValueError("Value must be non-negative")
    return value


def _validate_yield_rate(value: str) -> str:
    """Validate yield rate - can be negative but must be a valid decimal."""
    return _validate_decimal_string(value)


MonetaryString = Annotated[
    str, Field(..., strict=True, description="Monetary value as decimal string")
]
RateString = Annotated[str, Field(..., strict=True, description="Rate as decimal string")]
PositiveMonetaryString = Annotated[
    str, Field(..., strict=True, description="Positive monetary value as decimal string")
]
NonNegativeMonetaryString = Annotated[
    str, Field(..., strict=True, description="Non-negative monetary value as decimal string")
]
YieldRateString = Annotated[
    str, Field(..., strict=True, description="Yield rate as decimal string")
]


class BondInput(BaseModel):
    """Input schema for bond specification."""

    model_config = ConfigDict(extra="forbid")

    bond_id: str = Field(
        ...,
        strict=True,
        min_length=1,
        max_length=64,
        description="Unique identifier for the bond",
    )
    instrument_type: InstrumentType = Field(..., description="Type of bond instrument")
    face_value: PositiveMonetaryString = Field(
        ..., description="Face value (principal) of the bond"
    )
    coupon_rate: NonNegativeMonetaryString = Field(
        ..., description="Annual coupon rate as decimal (e.g., '0.05' for 5%)"
    )
    issue_date: date = Field(..., description="Issue date of the bond")
    maturity_date: date = Field(..., description="Maturity date of the bond")
    coupon_frequency: CouponFrequency = Field(..., description="Number of coupon payments per year")
    day_count: DayCountConvention = Field(
        ..., description="Day count convention for accrual calculations"
    )
    business_day_convention: BusinessDayConvention = Field(
        ..., description="Business day convention for date adjustments"
    )
    calendar: CalendarCode = Field(..., description="Calendar code for holiday adjustments")
    currency: str = Field(..., description="ISO 4217 currency code (e.g., USD, EUR, JPY)")
    first_coupon_date: date | None = Field(default=None, description="Optional first coupon date")
    last_coupon_date: date | None = Field(default=None, description="Optional last coupon date")
    end_of_month_rule: bool = Field(
        default=False, strict=True, description="End-of-month rule for date generation"
    )
    stub_convention: StubConvention = Field(
        default=StubConvention.SHORT_FIRST,
        description="Convention for stub period handling",
    )
    ex_coupon_days: int = Field(
        default=0,
        strict=True,
        ge=0,
        le=30,
        description="Ex-coupon period in days (0–30)",
    )
    ex_coupon_convention: ExCouponConvention = Field(
        default=ExCouponConvention.CALENDAR_DAYS,
        description="Convention for ex-coupon period",
    )
    generation_mode: GenerationMode = Field(
        default=GenerationMode.BACKWARD, description="Cash flow generation mode"
    )

    @field_validator("currency", mode="before")
    @classmethod
    def _normalize_currency(cls, v: str) -> str:
        if not isinstance(v, str):
            raise ValueError("Currency must be a string")
        return v.strip().upper()

    @field_validator("coupon_rate", mode="before")
    @classmethod
    def _validate_coupon_rate(cls, v: str) -> str:
        return _validate_non_negative_decimal(v)

    @field_validator("face_value", mode="before")
    @classmethod
    def _validate_face_value(cls, v: str) -> str:
        return _validate_positive_decimal(v)

    @field_validator("maturity_date")
    @classmethod
    def _validate_maturity_after_issue(cls, v: date, info: ValidationInfo) -> date:
        if "issue_date" in info.data and v <= info.data["issue_date"]:
            raise ValueError("Maturity date must be after issue date")
        return v

    @field_validator("first_coupon_date")
    @classmethod
    def _validate_first_coupon_date(cls, v: date | None, info: ValidationInfo) -> date | None:
        if v is not None:
            if "issue_date" in info.data and v <= info.data["issue_date"]:
                raise ValueError("First coupon date must be after issue date")
            if "maturity_date" in info.data and v > info.data["maturity_date"]:
                raise ValueError("First coupon date cannot be after maturity date")
        return v

    @field_validator("last_coupon_date")
    @classmethod
    def _validate_last_coupon_date(cls, v: date | None, info: ValidationInfo) -> date | None:
        if v is not None:
            if "issue_date" in info.data and v <= info.data["issue_date"]:
                raise ValueError("Last coupon date cannot be before issue date")
            if "maturity_date" in info.data and v > info.data["maturity_date"]:
                raise ValueError("Last coupon date cannot be after maturity date")
        return v

    @field_validator("last_coupon_date")
    @classmethod
    def _validate_first_before_last(cls, v: date | None, info: ValidationInfo) -> date | None:
        if v is not None and "first_coupon_date" in info.data:
            first = info.data["first_coupon_date"]
            if first is not None and v <= first:
                raise ValueError("Last coupon date must be after first coupon date")
        return v

    @field_validator("bond_id")
    @classmethod
    def _normalize_bond_id(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("bond_id must contain non-whitespace characters")
        return normalized

    @model_validator(mode="after")
    def _validate_instrument_and_coupon_dates(self) -> BondInput:
        """Mirror core Bond invariants at the HTTP validation boundary."""
        coupon = Decimal(self.coupon_rate)
        if self.instrument_type is InstrumentType.FIXED_RATE and coupon <= 0:
            raise ValueError("Fixed-rate bonds require coupon_rate > 0")
        if self.instrument_type is InstrumentType.ZERO_COUPON and coupon != 0:
            raise ValueError("Zero-coupon bonds require coupon_rate = 0")
        if self.first_coupon_date is not None:
            if not self.issue_date < self.first_coupon_date < self.maturity_date:
                raise ValueError(
                    "first_coupon_date must be after issue_date and before maturity_date"
                )
        if self.last_coupon_date is not None:
            if not self.issue_date < self.last_coupon_date <= self.maturity_date:
                raise ValueError(
                    "last_coupon_date must be after issue_date and on or before maturity_date"
                )
        if (
            self.first_coupon_date is not None
            and self.last_coupon_date is not None
            and self.first_coupon_date >= self.last_coupon_date
        ):
            raise ValueError("first_coupon_date must be before last_coupon_date")
        return self


class PricingRequest(BaseModel):
    """Request schema for yield-based bond pricing."""

    model_config = ConfigDict(extra="forbid")

    bond: BondInput = Field(..., description="Bond specification")
    settlement_date: date = Field(..., description="Settlement date for pricing")
    compounding: CompoundingFrequency = Field(
        ..., description="Compounding frequency for the yield"
    )
    yield_rate: YieldRateString = Field(
        ..., description="Yield rate as decimal string (e.g., '0.0475' for 4.75%)"
    )
    ex_coupon_days: int | None = Field(
        default=None,
        strict=True,
        ge=0,
        le=30,
        description="Override bond-level ex-coupon days for this pricing (0–30)",
    )

    @field_validator("yield_rate", mode="before")
    @classmethod
    def _validate_yield_rate(cls, v: str) -> str:
        return _validate_yield_rate(v)

    @field_validator("compounding", mode="before")
    @classmethod
    def _validate_compounding(cls, v: CompoundingFrequency | str) -> CompoundingFrequency:
        if isinstance(v, str):
            try:
                return CompoundingFrequency[v.upper()]
            except KeyError as e:
                valid = [c.name for c in CompoundingFrequency]
                raise ValueError(f"Invalid compounding: {v}. Valid: {valid}") from e
        return v

    @field_validator("settlement_date")
    @classmethod
    def _validate_settlement_date(cls, v: date, info: ValidationInfo) -> date:
        if "bond" in info.data:
            bond = info.data["bond"]
            if isinstance(bond, dict):
                issue_date = bond.get("issue_date")
                maturity_date = bond.get("maturity_date")
            else:
                issue_date = getattr(bond, "issue_date", None)
                maturity_date = getattr(bond, "maturity_date", None)

            if issue_date is not None and v < issue_date:
                raise ValueError("Settlement date cannot be before issue date")
            if maturity_date is not None and v > maturity_date:
                raise ValueError("Settlement date cannot be after maturity date")
        return v

    @field_validator("yield_rate", mode="after")
    @classmethod
    def _validate_yield_domain(cls, value: str, info: ValidationInfo) -> str:
        """Validate yield against the previously validated compounding field."""
        compounding = info.data.get("compounding")
        if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
            return value
        frequency = COMPOUNDING_PERIODS[compounding]
        assert frequency is not None, "periods should not be None for periodic compounding"
        if Decimal(value) <= Decimal(-frequency):
            raise ValueError(
                f"Yield must be greater than {-frequency} for {compounding.name} compounding"
            )
        return value


class CurvePricingRequest(BaseModel):
    """Request schema for curve-based bond pricing."""

    model_config = ConfigDict(extra="forbid")

    bond: BondInput = Field(..., description="Bond specification")
    settlement_date: date = Field(..., description="Settlement date for pricing")
    curve_id: str = Field(
        ...,
        strict=True,
        min_length=1,
        max_length=64,
        description="Identifier of the registered discount curve to use for pricing",
    )
    ex_coupon_days: int | None = Field(
        default=None,
        strict=True,
        ge=0,
        le=30,
        description="Override bond-level ex-coupon days for this pricing (0–30)",
    )

    @field_validator("settlement_date")
    @classmethod
    def _validate_settlement_date(cls, v: date, info: ValidationInfo) -> date:
        if "bond" in info.data:
            bond = info.data["bond"]
            if isinstance(bond, dict):
                issue_date = bond.get("issue_date")
                maturity_date = bond.get("maturity_date")
            else:
                issue_date = getattr(bond, "issue_date", None)
                maturity_date = getattr(bond, "maturity_date", None)

            if issue_date is not None and v < issue_date:
                raise ValueError("Settlement date cannot be before issue date")
            if maturity_date is not None and v > maturity_date:
                raise ValueError("Settlement date cannot be after maturity date")
        return v

    @field_validator("curve_id")
    @classmethod
    def _validate_curve_id(cls, v: str) -> str:
        normalized = v.strip()
        if not normalized:
            raise ValueError("curve_id must contain non-whitespace characters")
        return normalized


def _operational_bounds(compounding: CompoundingFrequency) -> tuple[float, float]:
    """Return the operational search bounds for a given compounding frequency.

    These match the core analytics._operational_bounds() bounds exactly.
    """
    periods = COMPOUNDING_PERIODS[compounding]
    if periods is None:
        return (-10.0, 10.0)
    return (-float(periods) + 1e-10, 10.0)


class YieldSolverRequest(BaseModel):
    """Request schema for yield solving from market dirty price."""

    model_config = ConfigDict(extra="forbid")

    bond: BondInput = Field(..., description="Bond specification")
    settlement_date: date = Field(..., description="Settlement date for yield solving")
    market_dirty_price: PositiveMonetaryString = Field(
        ..., description="Market dirty price as decimal string (must be finite and positive)"
    )
    compounding: CompoundingFrequency = Field(
        ..., description="Compounding frequency for the yield"
    )
    initial_guess: float | None = Field(
        default=None,
        strict=True,
        description=(
            "Optional initial guess for the solver. Must be finite and within "
            "operational bounds: [-m+1e-10, 10] for periodic compounding (m=periods), "
            "[-10, 10] for continuous compounding."
        ),
    )
    abs_tolerance: float = Field(
        default=1e-10,
        strict=True,
        gt=0,
        le=1e-6,
        description="Absolute tolerance for solver convergence (0, 1e-6]",
    )
    rel_tolerance: float = Field(
        default=1e-12,
        strict=True,
        gt=0,
        le=1e-8,
        description="Relative tolerance for solver convergence (0, 1e-8]",
    )
    max_iterations: int = Field(
        default=100,
        strict=True,
        ge=10,
        le=1000,
        description="Maximum iterations for solver [10, 1000]",
    )
    ex_coupon_days: int | None = Field(
        default=None,
        strict=True,
        ge=0,
        le=30,
        description="Override bond-level ex-coupon days for this solving (0–30)",
    )

    @field_validator("compounding", mode="before")
    @classmethod
    def _validate_compounding(cls, v: CompoundingFrequency | str) -> CompoundingFrequency:
        if isinstance(v, str):
            try:
                return CompoundingFrequency[v.upper()]
            except KeyError as e:
                valid = [c.name for c in CompoundingFrequency]
                raise ValueError(f"Invalid compounding: {v}. Valid: {valid}") from e
        return v

    @field_validator("settlement_date")
    @classmethod
    def _validate_settlement_date(cls, v: date, info: ValidationInfo) -> date:
        if "bond" in info.data:
            bond = info.data["bond"]
            if isinstance(bond, dict):
                issue_date = bond.get("issue_date")
                maturity_date = bond.get("maturity_date")
            else:
                issue_date = getattr(bond, "issue_date", None)
                maturity_date = getattr(bond, "maturity_date", None)

            if issue_date is not None and v < issue_date:
                raise ValueError("Settlement date cannot be before issue date")
            if maturity_date is not None and v >= maturity_date:
                raise ValueError("Settlement date must be before maturity date")
        return v

    @field_validator("market_dirty_price", mode="before")
    @classmethod
    def _validate_market_dirty_price(cls, value: str) -> str:
        return _validate_positive_decimal(value)

    @field_validator("initial_guess")
    @classmethod
    def _validate_initial_guess(cls, v: float | None, info: ValidationInfo) -> float | None:
        if v is not None:
            compounding = info.data.get("compounding")
            if compounding is not None:
                lower, upper = _operational_bounds(compounding)
                if not math.isfinite(v) or not (lower <= v <= upper):
                    raise ValueError(
                        f"initial_guess must be finite and within operational bounds "
                        f"[{lower}, {upper}] for {compounding.name} compounding"
                    )
        return v


class DemandElasticityRequest(BaseModel):
    """Optional constant-elasticity demand parameters supplied by the caller."""

    model_config = ConfigDict(extra="forbid")

    reference_price: PositiveMonetaryString = Field(
        default="100", description="Reference clean price P0 as a positive decimal string"
    )
    reference_quantity: PositiveMonetaryString = Field(
        default="1", description="Reference quantity Q0 as a positive decimal string"
    )
    elasticity: RateString = Field(
        default="-1", description="Strictly negative price elasticity epsilon"
    )

    @field_validator("reference_price", "reference_quantity", mode="before")
    @classmethod
    def _validate_positive_inputs(cls, value: str) -> str:
        return _validate_positive_decimal(value)

    @field_validator("elasticity", mode="before")
    @classmethod
    def _validate_negative_elasticity(cls, value: str) -> str:
        normalized = _validate_decimal_string(value)
        if Decimal(normalized) >= 0:
            raise ValueError("elasticity must be strictly negative")
        return normalized


class AnalyticsRequest(BaseModel):
    """Request schema for bond analytics calculation."""

    model_config = ConfigDict(extra="forbid")

    bond: BondInput = Field(..., description="Bond specification")
    settlement_date: date = Field(..., description="Settlement date for analytics")
    compounding: CompoundingFrequency = Field(
        ..., description="Compounding frequency for the yield"
    )
    yield_rate: YieldRateString = Field(
        ..., description="Yield rate as decimal string (e.g., '0.0475' for 4.75%)"
    )
    ex_coupon_days: int | None = Field(
        default=None,
        strict=True,
        ge=0,
        le=30,
        description="Override bond-level ex-coupon days for this analytics (0–30)",
    )
    demand_elasticity: DemandElasticityRequest | None = Field(
        default=None,
        description=(
            "Optional theoretical constant-elasticity demand calculation. "
            "Reference parameters default to the documented normalized values."
        ),
    )

    @field_validator("compounding", mode="before")
    @classmethod
    def _validate_compounding(cls, v: CompoundingFrequency | str) -> CompoundingFrequency:
        if isinstance(v, str):
            try:
                return CompoundingFrequency[v.upper()]
            except KeyError as e:
                valid = [c.name for c in CompoundingFrequency]
                raise ValueError(f"Invalid compounding: {v}. Valid: {valid}") from e
        return v

    @field_validator("settlement_date")
    @classmethod
    def _validate_settlement_date(cls, v: date, info: ValidationInfo) -> date:
        if "bond" in info.data:
            bond = info.data["bond"]
            if isinstance(bond, dict):
                issue_date = bond.get("issue_date")
                maturity_date = bond.get("maturity_date")
            else:
                issue_date = getattr(bond, "issue_date", None)
                maturity_date = getattr(bond, "maturity_date", None)

            if issue_date is not None and v < issue_date:
                raise ValueError("Settlement date cannot be before issue date")
            if maturity_date is not None and v >= maturity_date:
                raise ValueError("Settlement date must be before maturity date")
        return v

    @field_validator("yield_rate", mode="before")
    @classmethod
    def _validate_yield_rate(cls, v: str) -> str:
        return _validate_yield_rate(v)

    @field_validator("yield_rate", mode="after")
    @classmethod
    def _validate_yield_domain(cls, value: str, info: ValidationInfo) -> str:
        """Validate yield against the previously validated compounding field."""
        compounding = info.data.get("compounding")
        if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
            return value
        periods = COMPOUNDING_PERIODS[compounding]
        assert periods is not None, "periods should not be None for periodic compounding"
        if Decimal(value) <= Decimal(-periods):
            raise ValueError(
                f"Yield must be greater than {-periods} for {compounding.name} compounding"
            )
        return value


class BatchPricingRequest(BaseModel):
    """Top-level batch request; individual items are validated independently."""

    model_config = ConfigDict(extra="forbid")

    requests: list[object] = Field(
        ...,
        min_length=1,
        max_length=10_000,
        description=(
            "Ordered yield-based pricing requests. Each item follows PricingRequest; "
            "item validation failures do not reject other items."
        ),
    )


class CurveBatchPricingRequest(BaseModel):
    """Top-level curve batch request; items are validated independently."""

    model_config = ConfigDict(extra="forbid")

    requests: list[object] = Field(
        ...,
        min_length=1,
        max_length=10_000,
        description=(
            "Ordered curve-based pricing requests. Each item follows CurvePricingRequest; "
            "item validation failures do not reject other items."
        ),
    )
