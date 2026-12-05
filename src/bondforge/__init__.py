"""BondForge - High-precision fixed-income bond pricing engine."""

from .calendars import HolidayCalendar, adjust_business_day, standard_calendar
from .instruments import Bond
from .market_data import (
    CurveIdentity,
    CurveNode,
    CurveNodeInput,
    CurveRegistry,
    CurveValidationResult,
    DiscountCurve,
    build_curve,
    validate_curve,
)
from .pricing import PricingResult, price_bond, price_bond_from_curve
from .schedule import (
    AdjustedPaymentPeriod,
    CashFlow,
    ContractualCouponPeriod,
    CouponSchedule,
    generate_coupon_schedule,
)

__version__ = "0.1.0"

__all__ = [
    "AdjustedPaymentPeriod",
    "Bond",
    "CashFlow",
    "ContractualCouponPeriod",
    "CurveIdentity",
    "CurveNode",
    "CurveNodeInput",
    "CurveRegistry",
    "CurveValidationResult",
    "DiscountCurve",
    "CouponSchedule",
    "HolidayCalendar",
    "PricingResult",
    "adjust_business_day",
    "build_curve",
    "generate_coupon_schedule",
    "price_bond",
    "price_bond_from_curve",
    "standard_calendar",
    "validate_curve",
]
