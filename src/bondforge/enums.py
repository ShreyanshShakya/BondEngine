"""Shared enumerations matching the API specification (docs/06_api_schema.md)."""

from enum import Enum


class InstrumentType(str, Enum):
    """Supported bond instrument types."""

    FIXED_RATE = "FIXED_RATE"
    ZERO_COUPON = "ZERO_COUPON"


class DayCountConvention(str, Enum):
    """Supported day-count conventions."""

    ACT_ACT_ISDA = "ACT_ACT_ISDA"
    ACT_ACT_ICMA = "ACT_ACT_ICMA"
    ACT_360 = "ACT_360"
    ACT_365_FIXED = "ACT_365_FIXED"
    THIRTY_360_US = "THIRTY_360_US"
    THIRTY_E_360 = "THIRTY_E_360"
    THIRTY_E_360_ISDA = "THIRTY_E_360_ISDA"


class BusinessDayConvention(str, Enum):
    """Supported business-day adjustment conventions."""

    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


class CompoundingFrequency(str, Enum):
    """Supported compounding frequencies."""

    ANNUAL = "ANNUAL"
    SEMIANNUAL = "SEMIANNUAL"
    QUARTERLY = "QUARTERLY"
    MONTHLY = "MONTHLY"
    CONTINUOUS = "CONTINUOUS"


class CouponFrequency(int, Enum):
    """Coupon payment frequencies per year."""

    ANNUAL = 1
    SEMIANNUAL = 2
    QUARTERLY = 4
    MONTHLY = 12


class CalendarCode(str, Enum):
    """Supported business-day calendars."""

    US = "US"
    UK = "UK"
    TARGET = "TARGET"
    CUSTOM = "CUSTOM"


class StubConvention(str, Enum):
    """Stub period handling conventions."""

    SHORT_FIRST = "SHORT_FIRST"
    LONG_FIRST = "LONG_FIRST"
    SHORT_LAST = "SHORT_LAST"
    LONG_LAST = "LONG_LAST"


class GenerationMode(str, Enum):
    """Schedule generation direction."""

    BACKWARD = "BACKWARD"
    FORWARD = "FORWARD"


class ExCouponConvention(str, Enum):
    """Ex-coupon period conventions."""

    CALENDAR_DAYS = "CALENDAR_DAYS"
    BUSINESS_DAYS = "BUSINESS_DAYS"
    MARKET_SPECIFIC = "MARKET_SPECIFIC"


class SolverStatus(str, Enum):
    """Yield solver termination status."""

    CONVERGED = "CONVERGED"
    MAX_ITER = "MAX_ITER"
    DOMAIN_ERROR = "DOMAIN_ERROR"
    BRACKET_FAILED = "BRACKET_FAILED"


class PricingStatus(str, Enum):
    """Pricing operation status."""

    SUCCESS = "SUCCESS"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CALCULATION_ERROR = "CALCULATION_ERROR"
    SOLVER_FAILED = "SOLVER_FAILED"


class PricingMode(str, Enum):
    """Pricing methodology."""

    YIELD_BASED = "YIELD_BASED"
    CURVE_BASED = "CURVE_BASED"


class InterpolationMethod(str, Enum):
    """Curve interpolation methods."""

    LINEAR_ZERO = "LINEAR_ZERO"
    LINEAR_DF = "LINEAR_DF"
    LOG_LINEAR_DF = "LOG_LINEAR_DF"
    CUBIC_SPLINE = "CUBIC_SPLINE"
    FLAT_FORWARD = "FLAT_FORWARD"


class CurveType(str, Enum):
    """Market curve types."""

    ZERO_RATES = "ZERO_RATES"
    DISCOUNT_FACTORS = "DISCOUNT_FACTORS"
    FORWARD_RATES = "FORWARD_RATES"
    PAR_RATES = "PAR_RATES"


# Compounding period mapping per specification
COMPOUNDING_PERIODS = {
    CompoundingFrequency.ANNUAL: 1,
    CompoundingFrequency.SEMIANNUAL: 2,
    CompoundingFrequency.QUARTERLY: 4,
    CompoundingFrequency.MONTHLY: 12,
    CompoundingFrequency.CONTINUOUS: None,
}
