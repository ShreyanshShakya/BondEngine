"""Request schemas for the pricing API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from bondforge.enums import (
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


def _validate_decimal_string(value: str) -> str:
    """Validate that a string represents a valid decimal number."""
    if not value or not value.strip():
        raise ValueError("Empty string is not a valid decimal")
    try:
        Decimal(value)
    except Exception as e:
        raise ValueError(f"Invalid decimal format: {value}") from e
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


MonetaryString = Annotated[str, Field(..., description="Monetary value as decimal string")]
RateString = Annotated[str, Field(..., description="Rate as decimal string")]
PositiveMonetaryString = Annotated[
    str, Field(..., description="Positive monetary value as decimal string")
]
NonNegativeMonetaryString = Annotated[
    str, Field(..., description="Non-negative monetary value as decimal string")
]
YieldRateString = Annotated[str, Field(..., description="Yield rate as decimal string")]


class BondInput(BaseModel):
    """Input schema for bond specification."""

    model_config = ConfigDict(extra="forbid")

    bond_id: str = Field(..., description="Unique identifier for the bond")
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
        default=False, description="End-of-month rule for date generation"
    )
    stub_convention: StubConvention = Field(
        default=StubConvention.SHORT_FIRST,
        description="Convention for stub period handling",
    )
    ex_coupon_days: int = Field(default=0, ge=0, description="Ex-coupon period in days")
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
            if "issue_date" in info.data and v < info.data["issue_date"]:
                raise ValueError("First coupon date cannot be before issue date")
            if "maturity_date" in info.data and v > info.data["maturity_date"]:
                raise ValueError("First coupon date cannot be after maturity date")
        return v

    @field_validator("last_coupon_date")
    @classmethod
    def _validate_last_coupon_date(cls, v: date | None, info: ValidationInfo) -> date | None:
        if v is not None:
            if "issue_date" in info.data and v < info.data["issue_date"]:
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

    @field_validator("ex_coupon_days")
    @classmethod
    def _validate_ex_coupon_days(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Ex-coupon days must be non-negative")
        return v


class PricingRequest(BaseModel):
    """Request schema for yield-based bond pricing."""

    model_config = ConfigDict(extra="forbid")

    bond: BondInput = Field(..., description="Bond specification")
    settlement_date: date = Field(..., description="Settlement date for pricing")
    yield_rate: YieldRateString = Field(
        ..., description="Yield rate as decimal string (e.g., '0.0475' for 4.75%)"
    )
    compounding: CompoundingFrequency = Field(
        ..., description="Compounding frequency for the yield"
    )
    ex_coupon_days: int | None = Field(
        default=None,
        ge=0,
        description="Override bond-level ex-coupon days for this pricing",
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

    @field_validator("ex_coupon_days")
    @classmethod
    def _validate_ex_coupon_days(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("Ex-coupon days must be non-negative")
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
    def _validate_yield_domain(cls, v: str, info: ValidationInfo) -> str:
        """Validate yield rate against compounding domain."""
        compounding = info.data.get("compounding")
        if compounding is not None:
            try:
                y = Decimal(v)
                if compounding != CompoundingFrequency.CONTINUOUS:
                    periods = {
                        CompoundingFrequency.ANNUAL: 1,
                        CompoundingFrequency.SEMIANNUAL: 2,
                        CompoundingFrequency.QUARTERLY: 4,
                        CompoundingFrequency.MONTHLY: 12,
                    }
                    m = periods.get(compounding, 1)
                    if y <= -m:
                        raise ValueError(f"Yield must be > -{m} for {compounding.name} compounding")
            except Exception:
                # Let the core engine handle other validation
                pass
        return v
