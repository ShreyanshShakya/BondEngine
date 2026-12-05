"""BondForge - High-precision fixed-income bond pricing engine."""

from .analytics import (
    AnalyticsResult,
    SensitivityResult,
    YieldResult,
    calculate_analytics,
    solve_yield,
)
from .calendars import (
    CalendarDataRangeError,
    HolidayCalendar,
    adjust_business_day,
    official_calendar,
    standard_calendar,
)
from .demand import DemandElasticityParameters, ElasticityResult, calculate_demand_elasticity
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
    "AnalyticsResult",
    "Bond",
    "CashFlow",
    "CalendarDataRangeError",
    "ContractualCouponPeriod",
    "CurveIdentity",
    "CurveNode",
    "CurveNodeInput",
    "CurveRegistry",
    "CurveValidationResult",
    "DiscountCurve",
    "DemandElasticityParameters",
    "ElasticityResult",
    "CouponSchedule",
    "HolidayCalendar",
    "PricingResult",
    "SensitivityResult",
    "YieldResult",
    "adjust_business_day",
    "build_curve",
    "calculate_analytics",
    "calculate_demand_elasticity",
    "generate_coupon_schedule",
    "official_calendar",
    "price_bond",
    "price_bond_from_curve",
    "solve_yield",
    "standard_calendar",
    "validate_curve",
]
