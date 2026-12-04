"""BondForge - High-precision fixed-income bond pricing engine."""

from .calendars import HolidayCalendar, adjust_business_day, standard_calendar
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
    "CashFlow",
    "ContractualCouponPeriod",
    "CouponSchedule",
    "HolidayCalendar",
    "adjust_business_day",
    "generate_coupon_schedule",
    "standard_calendar",
]
