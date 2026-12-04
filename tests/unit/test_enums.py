"""Unit tests for enumerations."""

from bondforge.enums import (
    COMPOUNDING_PERIODS,
    BusinessDayConvention,
    CalendarCode,
    CompoundingFrequency,
    CouponFrequency,
    CurveType,
    DayCountConvention,
    ExCouponConvention,
    GenerationMode,
    InstrumentType,
    InterpolationMethod,
    PricingMode,
    PricingStatus,
    SolverStatus,
    StubConvention,
)


class TestInstrumentType:
    def test_members(self):
        assert InstrumentType.FIXED_RATE == "FIXED_RATE"
        assert InstrumentType.ZERO_COUPON == "ZERO_COUPON"

    def test_string_enum(self):
        assert isinstance(InstrumentType.FIXED_RATE, str)


class TestDayCountConvention:
    def test_all_members(self):
        expected = {
            "ACT_ACT_ISDA",
            "ACT_ACT_ICMA",
            "ACT_360",
            "ACT_365_FIXED",
            "THIRTY_360_US",
            "THIRTY_E_360",
            "THIRTY_E_360_ISDA",
        }
        actual = {dcc.value for dcc in DayCountConvention}
        assert actual == expected

    def test_specified_values_round_trip(self):
        """Each documented API value resolves to its corresponding enum member."""
        for member in DayCountConvention:
            assert DayCountConvention(member.value) is member


class TestBusinessDayConvention:
    def test_members(self):
        assert BusinessDayConvention.FOLLOWING == "FOLLOWING"
        assert BusinessDayConvention.MODIFIED_FOLLOWING == "MODIFIED_FOLLOWING"
        assert BusinessDayConvention.PRECEDING == "PRECEDING"


class TestCompoundingFrequency:
    def test_members(self):
        assert CompoundingFrequency.ANNUAL == "ANNUAL"
        assert CompoundingFrequency.SEMIANNUAL == "SEMIANNUAL"
        assert CompoundingFrequency.QUARTERLY == "QUARTERLY"
        assert CompoundingFrequency.MONTHLY == "MONTHLY"
        assert CompoundingFrequency.CONTINUOUS == "CONTINUOUS"


class TestCouponFrequency:
    def test_integer_values(self):
        assert CouponFrequency.ANNUAL == 1
        assert CouponFrequency.SEMIANNUAL == 2
        assert CouponFrequency.QUARTERLY == 4
        assert CouponFrequency.MONTHLY == 12

    def test_int_enum(self):
        assert isinstance(CouponFrequency.ANNUAL, int)


class TestCalendarCode:
    def test_members(self):
        assert CalendarCode.US == "US"
        assert CalendarCode.UK == "UK"
        assert CalendarCode.TARGET == "TARGET"
        assert CalendarCode.CUSTOM == "CUSTOM"


class TestStubConvention:
    def test_members(self):
        assert StubConvention.SHORT_FIRST == "SHORT_FIRST"
        assert StubConvention.LONG_FIRST == "LONG_FIRST"
        assert StubConvention.SHORT_LAST == "SHORT_LAST"
        assert StubConvention.LONG_LAST == "LONG_LAST"


class TestGenerationMode:
    def test_members(self):
        assert GenerationMode.BACKWARD == "BACKWARD"
        assert GenerationMode.FORWARD == "FORWARD"


class TestExCouponConvention:
    def test_members(self):
        assert ExCouponConvention.CALENDAR_DAYS == "CALENDAR_DAYS"
        assert ExCouponConvention.BUSINESS_DAYS == "BUSINESS_DAYS"
        assert ExCouponConvention.MARKET_SPECIFIC == "MARKET_SPECIFIC"


class TestSolverStatus:
    def test_members(self):
        assert SolverStatus.CONVERGED == "CONVERGED"
        assert SolverStatus.MAX_ITER == "MAX_ITER"
        assert SolverStatus.DOMAIN_ERROR == "DOMAIN_ERROR"
        assert SolverStatus.BRACKET_FAILED == "BRACKET_FAILED"


class TestPricingStatus:
    def test_members(self):
        assert PricingStatus.SUCCESS == "SUCCESS"
        assert PricingStatus.VALIDATION_ERROR == "VALIDATION_ERROR"
        assert PricingStatus.CALCULATION_ERROR == "CALCULATION_ERROR"
        assert PricingStatus.SOLVER_FAILED == "SOLVER_FAILED"


class TestPricingMode:
    def test_members(self):
        assert PricingMode.YIELD_BASED == "YIELD_BASED"
        assert PricingMode.CURVE_BASED == "CURVE_BASED"


class TestInterpolationMethod:
    def test_members(self):
        assert InterpolationMethod.LINEAR_ZERO == "LINEAR_ZERO"
        assert InterpolationMethod.LINEAR_DF == "LINEAR_DF"
        assert InterpolationMethod.LOG_LINEAR_DF == "LOG_LINEAR_DF"
        assert InterpolationMethod.CUBIC_SPLINE == "CUBIC_SPLINE"
        assert InterpolationMethod.FLAT_FORWARD == "FLAT_FORWARD"


class TestCurveType:
    def test_members(self):
        assert CurveType.ZERO_RATES == "ZERO_RATES"
        assert CurveType.DISCOUNT_FACTORS == "DISCOUNT_FACTORS"
        assert CurveType.FORWARD_RATES == "FORWARD_RATES"
        assert CurveType.PAR_RATES == "PAR_RATES"


class TestCompoundingPeriodsMapping:
    def test_mapping_values(self):
        assert COMPOUNDING_PERIODS[CompoundingFrequency.ANNUAL] == 1
        assert COMPOUNDING_PERIODS[CompoundingFrequency.SEMIANNUAL] == 2
        assert COMPOUNDING_PERIODS[CompoundingFrequency.QUARTERLY] == 4
        assert COMPOUNDING_PERIODS[CompoundingFrequency.MONTHLY] == 12
        assert COMPOUNDING_PERIODS[CompoundingFrequency.CONTINUOUS] is None

    def test_continuous_is_none(self):
        """Continuous compounding maps to None."""
        assert COMPOUNDING_PERIODS[CompoundingFrequency.CONTINUOUS] is None
