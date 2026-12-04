"""Validated fixed-rate and zero-coupon bond instrument models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from .currencies.registry import DEFAULT_CURRENCY_REGISTRY
from .enums import (
    BusinessDayConvention,
    CalendarCode,
    CouponFrequency,
    DayCountConvention,
    ExCouponConvention,
    GenerationMode,
    InstrumentType,
    StubConvention,
)


def _as_decimal(value: Decimal | str | int, name: str) -> Decimal:
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(f"{name} must be a Decimal-compatible value") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def _validate_date(value: date, name: str) -> None:
    if not isinstance(value, date) or isinstance(value, datetime):
        raise TypeError(f"{name} must be datetime.date, not datetime")


@dataclass(frozen=True, slots=True)
class Bond:
    """Immutable, validated v1 fixed-rate or zero-coupon bond."""

    bond_id: str
    instrument_type: InstrumentType
    face_value: Decimal
    coupon_rate: Decimal
    issue_date: date
    maturity_date: date
    coupon_frequency: CouponFrequency
    day_count: DayCountConvention
    business_day_convention: BusinessDayConvention
    calendar: CalendarCode
    currency: str
    first_coupon_date: date | None = None
    last_coupon_date: date | None = None
    end_of_month_rule: bool = False
    stub_convention: StubConvention = StubConvention.SHORT_FIRST
    ex_coupon_days: int = 0
    ex_coupon_convention: ExCouponConvention = ExCouponConvention.CALENDAR_DAYS
    generation_mode: GenerationMode = GenerationMode.BACKWARD

    def __post_init__(self) -> None:
        if not isinstance(self.bond_id, str) or not self.bond_id.strip() or len(self.bond_id) > 64:
            raise ValueError("bond_id must contain 1 to 64 non-whitespace characters")
        try:
            instrument = (
                self.instrument_type
                if isinstance(self.instrument_type, InstrumentType)
                else InstrumentType(self.instrument_type)
            )
            frequency = (
                self.coupon_frequency
                if isinstance(self.coupon_frequency, CouponFrequency)
                else CouponFrequency(self.coupon_frequency)
            )
            day_count = (
                self.day_count
                if isinstance(self.day_count, DayCountConvention)
                else DayCountConvention(self.day_count)
            )
            bdc = (
                self.business_day_convention
                if isinstance(self.business_day_convention, BusinessDayConvention)
                else BusinessDayConvention(self.business_day_convention)
            )
            calendar = (
                self.calendar
                if isinstance(self.calendar, CalendarCode)
                else CalendarCode(self.calendar)
            )
            stub = (
                self.stub_convention
                if isinstance(self.stub_convention, StubConvention)
                else StubConvention(self.stub_convention)
            )
            ex_coupon = (
                self.ex_coupon_convention
                if isinstance(self.ex_coupon_convention, ExCouponConvention)
                else ExCouponConvention(self.ex_coupon_convention)
            )
            generation = (
                self.generation_mode
                if isinstance(self.generation_mode, GenerationMode)
                else GenerationMode(self.generation_mode)
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Unsupported bond convention: {exc}") from exc

        face = _as_decimal(self.face_value, "face_value")
        rate = _as_decimal(self.coupon_rate, "coupon_rate")
        if face <= 0:
            raise ValueError("face_value must be strictly positive")
        if instrument is InstrumentType.FIXED_RATE and rate <= 0:
            raise ValueError("fixed-rate bonds require coupon_rate > 0")
        if instrument is InstrumentType.ZERO_COUPON and rate != 0:
            raise ValueError("zero-coupon bonds require coupon_rate = 0")

        _validate_date(self.issue_date, "issue_date")
        _validate_date(self.maturity_date, "maturity_date")
        if self.issue_date >= self.maturity_date:
            raise ValueError("maturity_date must be after issue_date")
        for name, value in (
            ("first_coupon_date", self.first_coupon_date),
            ("last_coupon_date", self.last_coupon_date),
        ):
            if value is not None:
                _validate_date(value, name)
                if not self.issue_date < value <= self.maturity_date:
                    raise ValueError(
                        f"{name} must be after issue_date and on or before maturity_date"
                    )
        if self.first_coupon_date is not None and self.first_coupon_date >= self.maturity_date:
            raise ValueError("first_coupon_date must be before maturity_date")
        if (
            self.first_coupon_date is not None
            and self.last_coupon_date is not None
            and self.first_coupon_date >= self.last_coupon_date
        ):
            raise ValueError("first_coupon_date must be before last_coupon_date")
        if type(self.ex_coupon_days) is not int or not 0 <= self.ex_coupon_days <= 30:
            raise ValueError("ex_coupon_days must be an integer from 0 through 30")
        if type(self.end_of_month_rule) is not bool:
            raise TypeError("end_of_month_rule must be bool")

        normalized_currency = DEFAULT_CURRENCY_REGISTRY.normalize_code(self.currency)
        DEFAULT_CURRENCY_REGISTRY.get(normalized_currency)

        object.__setattr__(self, "bond_id", self.bond_id.strip())
        object.__setattr__(self, "instrument_type", instrument)
        object.__setattr__(self, "face_value", face)
        object.__setattr__(self, "coupon_rate", rate)
        object.__setattr__(self, "coupon_frequency", frequency)
        object.__setattr__(self, "day_count", day_count)
        object.__setattr__(self, "business_day_convention", bdc)
        object.__setattr__(self, "calendar", calendar)
        object.__setattr__(self, "currency", normalized_currency)
        object.__setattr__(self, "stub_convention", stub)
        object.__setattr__(self, "ex_coupon_convention", ex_coupon)
        object.__setattr__(self, "generation_mode", generation)
