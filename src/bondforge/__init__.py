"""BondForge - High-precision fixed-income bond pricing engine."""

from .calendars import HolidayCalendar, adjust_business_day, standard_calendar
from .instruments import Bond
from .pricing import PricingResult, price_bond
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
    "CouponSchedule",
    "HolidayCalendar",
    "PricingResult",
    "adjust_business_day",
    "generate_coupon_schedule",
    "price_bond",
    "standard_calendar",
]
