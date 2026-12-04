#!/usr/bin/env python
"""
BondForge Day-Count Validation Harness (BF-11 regression-identified)
This harness contains configured QuantLib reference comparisons and separate BondForge formula-oracle cases.
A configured case is not execution evidence: status is established only by an actual run under the pinned QuantLib version.
Fixed issues:
- Validation exit status is fail-closed: REF, PENDING, and NOT_SUPPORTED cannot produce exit code 0
- QuantLib 1.44 is the pinned reference runtime for acceptance-grade results
- Every numerical case has a stable, unique regression case ID
- BF-08 aggregate exit-state behavior has permanent self-checking regression cases
- 30E/360 ISDA uses QuantLib's ISDA convention with the contractual termination date, not Italian
- PASS requires an executed comparison against a finite numeric expected value
- 30E/360 ISDA: Custom formula oracle cross-checked with QuantLib's dedicated ISDA day counter and contractual termination date
- Termination date flags now properly handled
- REF results not counted as PASS
- Proper test case expectations per authoritative definitions
- Constants defined properly
- No duplicate test cases
- Correct ISDA 4.16(h) test case calculations
- CONVENTION_MAP syntax fixed (was using ] instead of })
- ACT/ACT ICMA reference period handling fixed
- Validation statuses properly separated (PASS/FAIL/REF/PENDING)
- ISDA 4.16(h) 30E/360 test cases corrected per authoritative definition
- ACT/ACT ISDA algorithm corrected to use half-open intervals
- ACT/ACT ICMA half-open day counts and short/long stub quasi-period decomposition implemented
- BondForge ACT/ACT ISDA implementation added for independent validation
"""

import QuantLib as ql
from datetime import date, timedelta
import math
import re
from decimal import Decimal, getcontext

getcontext().prec = 28

# ============================================================
# Validation Status Constants
# ============================================================

PASS = "PASS"
FAIL = "FAIL"
REF = "REF"
PENDING = "PENDING"
NOT_SUPPORTED = "NOT_SUPPORTED"

EXPECTED_STATUSES = (PASS, REF, PENDING, NOT_SUPPORTED)
REFERENCE_QUANTLIB_VERSION = "1.44"
CASE_ID_PATTERN = re.compile(r"^[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]{3}$")


def finite_expected_value(value):
    """Return a finite float expected value, or None for an invalid declaration."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        converted = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return converted if math.isfinite(converted) else None

# ============================================================
# BondForge Convention -> QuantLib Mapping
# ============================================================

CONVENTION_MAP = {
    'ACT_ACT_ISDA': ql.ActualActual(ql.ActualActual.ISDA),
    'ACT_ACT_ICMA': ql.ActualActual(ql.ActualActual.Bond),
    'ACT_360': ql.Actual360(),
    'ACT_365_FIXED': ql.Actual365Fixed(),
    'THIRTY_360_US': ql.Thirty360(ql.Thirty360.USA),
    'THIRTY_E_360': ql.Thirty360(ql.Thirty360.European),
    # THIRTY_E_360_ISDA uses the dedicated QuantLib ISDA convention in its explicit reference branch below.
}

# ============================================================
# BondForge ACT/ACT ISDA Implementation (per ISDA definition)
# ============================================================

def is_leap_year(year: int) -> bool:
    """Check if year is a leap year."""
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)

def days_in_february(year: int) -> int:
    """Return number of days in February for given year."""
    return 29 if ((year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)) else 28

def is_last_day_of_feb(d: date) -> bool:
    """Check if date is last day of February (28 or 29 depending on leap year)."""
    if d.month != 2:
        return False
    return d.day == days_in_february(d.year)

def year_fraction_act_act_icma_bondforge(d1: date, d2: date, reference_periods, frequency: int) -> float:
    """
    BondForge ACT/ACT ICMA implementation.

    The accrual interval and every nominal reference period are half-open.
    reference_periods is an ordered sequence of complete, non-overlapping
    nominal coupon periods that collectively cover [d1, d2).
    """
    if d1 > d2:
        raise ValueError("d1 must be <= d2")
    if d1 == d2:
        return 0.0
    if frequency not in (1, 2, 4, 12):
        raise ValueError("Unsupported ACT/ACT ICMA coupon frequency")
    if not reference_periods:
        raise ValueError("ACT/ACT ICMA requires nominal reference periods")

    previous_start = None
    previous_end = None
    for ref_start, ref_end in reference_periods:
        if ref_start >= ref_end:
            raise ValueError("Each nominal reference period must have positive length")
        if previous_start is not None and ref_start < previous_start:
            raise ValueError("Nominal reference periods must be ordered")
        if previous_end is not None and ref_start < previous_end:
            raise ValueError("Nominal reference periods must not overlap")
        previous_start = ref_start
        previous_end = ref_end

    covered_until = d1
    year_fraction = 0.0

    for ref_start, ref_end in reference_periods:
        segment_start = max(d1, ref_start)
        segment_end = min(d2, ref_end)

        if segment_start >= segment_end:
            continue

        if segment_start != covered_until:
            raise ValueError("Nominal reference periods do not contiguously cover accrual")

        segment_days = (segment_end - segment_start).days
        reference_days = (ref_end - ref_start).days
        if reference_days <= 0:
            raise ValueError("Nominal reference period must have positive day count")

        year_fraction += segment_days / (reference_days * frequency)
        covered_until = segment_end

    if covered_until != d2:
        raise ValueError("Nominal reference periods do not cover accrual end")

    return year_fraction


def year_fraction_30e_360_isda_bondforge(d1: date, d2: date, is_termination_date: bool = False) -> float:
    """
    BondForge implementation of 30E/360 ISDA per ISDA 2006 Section 4.16(h).

    The accrual interval is half-open [d1, d2): d1 is included and d2 is
    the exclusive end boundary (the date immediately after the last included
    date). is_termination_date is True only when d2 itself is the contractual
    Termination Date. For BondEngine v1 bonds, this is the final period where
    d2 equals maturity_date.
    """
    if d1 > d2:
        raise ValueError("d1 must be <= d2")
    if d1 == d2:
        return 0.0

    Y1, M1, D1 = d1.year, d1.month, d1.day
    Y2, M2, D2 = d2.year, d2.month, d2.day

    # D1: last day of February OR day 31 -> 30 (no termination exception).
    if (M1 == 2 and is_last_day_of_feb(d1)) or D1 == 31:
        D1 = 30

    # D2: day 31 -> 30, regardless of whether d2 is Termination Date.
    if D2 == 31:
        D2 = 30
    # D2: February month-end -> 30 unless d2 itself is Termination Date.
    elif M2 == 2 and is_last_day_of_feb(d2) and not is_termination_date:
        D2 = 30

    return ((Y2 - Y1) * 360 + (M2 - M1) * 30 + (D2 - D1)) / 360.0


# ============================================================
# BondForge ACT/ACT ISDA Implementation (per ISDA definition)
# ============================================================

def year_fraction_act_act_isda_bondforge(d1: date, d2: date) -> float:
    """
    BondForge implementation of ACT/ACT ISDA per ISDA definition.
    
    Uses half-open intervals [start, end) and splits at each January 1 boundary.
    
    d1 = first day of calculation period (included)
    d2 = day immediately following the last day of the calculation period (excluded)
    
    Returns year fraction as float.
    """
    if d1 == d2:
        return 0.0
    if d1 > d2:
        raise ValueError("d1 must be <= d2")

    yf = 0.0
    current = d1

    for year in range(d1.year, d2.year + 1):
        year_start = date(year, 1, 1)
        year_end_exclusive = date(year + 1, 1, 1)  # January 1 of next year (exclusive)

        segment_start = max(current, date(year, 1, 1))
        segment_end = min(d2, year_end_exclusive)

        if segment_start >= segment_end:
            continue

        # Actual days in segment using half-open [start, end) convention
        # Python's (end - start).days already gives the correct count for [start, end)
        actual_days = (segment_end - segment_start).days

        denominator = 366 if is_leap_year(year) else 365
        yf += actual_days / denominator

        current = date(year + 1, 1, 1)

    return yf


def to_ql_date(d: date) -> ql.Date:
    return ql.Date(d.day, d.month, d.year)


def validation_result_status(failed, ref_count, pending_count, not_supported_count):
    """Resolve the BF-08 acceptance state; incomplete outcomes never mean success."""
    if failed > 0:
        return False
    if ref_count > 0 or pending_count > 0 or not_supported_count > 0:
        return None
    return True


def run_acceptance_exit_contract_regression_tests():
    """Permanent BF-08 regression cases for aggregate validation status."""
    cases = [
        ("BF08-STATUS-001", 0, 0, 0, 0, True),
        ("BF08-STATUS-002", 0, 1, 0, 0, None),
        ("BF08-STATUS-003", 0, 0, 1, 0, None),
        ("BF08-STATUS-004", 0, 0, 0, 1, None),
        ("BF08-STATUS-005", 1, 0, 0, 0, False),
        ("BF08-STATUS-006", 1, 1, 1, 1, False),
    ]
    passed = 0
    failed = 0
    for case_id, failures, refs, pending, not_supported, expected in cases:
        actual = validation_result_status(failures, refs, pending, not_supported)
        if actual is expected:
            passed += 1
            print(f"PASS | {case_id} | validation state = {actual!r}")
        else:
            failed += 1
            print(f"FAIL | {case_id} | expected {expected!r}, got {actual!r}")
    return passed, failed, [case[0] for case in cases]


def run_act_act_isda_negative_tests():
    """Retain BF-01 invalid-interval rejection as a named regression case."""
    case_id = "BF01-ACTACTISDA-INVALID-001"
    try:
        year_fraction_act_act_isda_bondforge(date(2025, 2, 1), date(2025, 1, 1))
        print(f"FAIL | {case_id} | Reversed accrual dates | Expected ValueError but no exception was raised")
        return 0, 1, [case_id]
    except ValueError:
        print(f"PASS | {case_id} | Reversed accrual dates | ValueError raised as specified")
        return 1, 0, [case_id]


def run_act_act_icma_negative_tests():
    """Exercise rejection behavior not expressible as numeric TEST_CASES rows."""
    failures = 0
    checks = [
        ("BF03-ICMA-INVALID-001", "reversed accrual dates",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 2, 1), date(2025, 1, 1), [(date(2024, 8, 1), date(2025, 2, 1))], 2)),
        ("BF03-ICMA-INVALID-002", "unsupported frequency",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 2, 1), [(date(2025, 1, 1), date(2025, 7, 1))], 3)),
        ("BF03-ICMA-INVALID-003", "missing reference periods",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 2, 1), [], 2)),
        ("BF03-ICMA-INVALID-004", "overlapping reference periods",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 3, 1),
             [(date(2024, 10, 1), date(2025, 2, 1)), (date(2025, 1, 15), date(2025, 7, 1))], 2)),
        ("BF03-ICMA-INVALID-005", "incomplete reference-period coverage",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 3, 1),
             [(date(2024, 10, 1), date(2025, 2, 1)), (date(2025, 2, 2), date(2025, 7, 1))], 2)),
        ("BF03-ICMA-INVALID-006", "out-of-order reference periods",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 3, 1),
             [(date(2024, 10, 1), date(2025, 4, 1)), (date(2024, 9, 1), date(2025, 7, 1))], 2)),
        ("BF03-ICMA-INVALID-007", "zero-length reference period",
         lambda: year_fraction_act_act_icma_bondforge(
             date(2025, 1, 1), date(2025, 3, 1),
             [(date(2024, 10, 1), date(2024, 10, 1))], 2)),
    ]

    for case_id, label, operation in checks:
        try:
            operation()
            failures += 1
            print(f"FAIL | {case_id} | {label} | Expected ValueError but no exception was raised")
        except ValueError:
            print(f"PASS | {case_id} | {label} | ValueError raised as specified")

    return len(checks) - failures, failures, [case[0] for case in checks]


def run_validation():
    print("=" * 80)
    print("BondForge v1.2.1 - Day-Count Validation Harness")
    print("=" * 80)
    print(f"QuantLib Version: {ql.__version__}")
    print()

    status_regression_passed, status_regression_failed, status_regression_case_ids = run_acceptance_exit_contract_regression_tests()

    if str(ql.__version__) != REFERENCE_QUANTLIB_VERSION:
        print(
            f"FAIL | REFERENCE_ENV | Expected QuantLib {REFERENCE_QUANTLIB_VERSION}, "
            f"got {ql.__version__}; use the pinned reference version for acceptance"
        )
        return False

    passed = 0
    failed = 0
    ref_count = 0
    pending_count = 0
    tolerance = 1e-10
    
    # Test cases with explicit status expectations
    # Format: (convention, d1, d2, expected, description, expected_status, extra_params, regression_case_id)
    TEST_CASES = [
        # ACT/ACT ISDA - QuantLib 1.44 independent reference comparisons
        ('ACT_ACT_ISDA', date(2025, 1, 1), date(2026, 1, 1), 1.0, "Non-leap year", 'PASS', [], 'BF10-ACTACTISDA-QL-001'),
        ('ACT_ACT_ISDA', date(2024, 1, 1), date(2025, 1, 1), 1.0, "Leap year (366/366)", 'PASS', [], 'BF10-ACTACTISDA-QL-002'),
        ('ACT_ACT_ISDA', date(2024, 2, 28), date(2025, 2, 28), 308/366 + 58/365, "Crosses Feb 29", 'PASS', [], 'BF10-ACTACTISDA-QL-003'),
        ('ACT_ACT_ISDA', date(2024, 12, 31), date(2025, 1, 1), 1/366, "Year boundary", 'PASS', [], 'BF10-ACTACTISDA-QL-004'),
        ('ACT_ACT_ISDA', date(2024, 1, 1), date(2027, 1, 1), 3.0, "Multi-year, one leap", 'PASS', [], 'BF10-ACTACTISDA-QL-005'),
        ('ACT_ACT_ISDA', date(2024, 1, 1), date(2024, 1, 2), 1/366, "Single day in leap year", 'PASS', [], 'BF10-ACTACTISDA-QL-006'),
        ('ACT_ACT_ISDA', date(2024, 1, 1), date(2024, 1, 1), 0.0, "Same date", 'PASS', [], 'BF10-ACTACTISDA-QL-007'),
        ('ACT_ACT_ISDA', date(2024, 1, 1), date(2024, 7, 1), 182/366, "Half-year in leap year", 'PASS', [], 'BF10-ACTACTISDA-QL-008'),
        ('ACT_ACT_ISDA', date(2023, 7, 1), date(2024, 7, 1), 184/365 + 182/366, "Crosses leap-year boundary", 'PASS', [], 'BF10-ACTACTISDA-QL-009'),
        ('ACT_ACT_ISDA', date(2023, 12, 31), date(2024, 1, 1), 1/365, "Year boundary non-leap to leap", 'PASS', [], 'BF10-ACTACTISDA-QL-010'),
        
        # ACT/ACT ISDA - BondForge implementation (per ISDA definition)
        ('ACT_ACT_ISDA_BF', date(2025, 1, 1), date(2026, 1, 1), 1.0, "Non-leap year", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-001'),
        ('ACT_ACT_ISDA_BF', date(2024, 1, 1), date(2025, 1, 1), 1.0, "Leap year (366/366)", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-002'),
        ('ACT_ACT_ISDA_BF', date(2024, 2, 28), date(2025, 2, 28), 308/366 + 58/365, "Crosses Feb 29", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-003'),
        ('ACT_ACT_ISDA_BF', date(2024, 12, 31), date(2025, 1, 1), 1/366, "Year boundary", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-004'),
        ('ACT_ACT_ISDA_BF', date(2024, 1, 1), date(2027, 1, 1), 3.0, "Multi-year, one leap", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-005'),
        
        # Additional test cases per BF-01 requirements
        ('ACT_ACT_ISDA_BF', date(2024, 1, 1), date(2024, 7, 1), 182/366, "2024-01-01 to 2024-07-01 (182/366)", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-006'),
        ('ACT_ACT_ISDA_BF', date(2023, 7, 1), date(2024, 7, 1), 184/365 + 182/366, "2023-07-01 to 2024-07-01", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-007'),
        ('ACT_ACT_ISDA_BF', date(2023, 12, 31), date(2024, 1, 1), 1/365, "Year boundary 2023-12-31 to 2024-01-01", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-008'),
        ('ACT_ACT_ISDA_BF', date(2024, 1, 1), date(2024, 1, 1), 0.0, "Same date", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-009'),
        
        # Additional boundary cases
        ('ACT_ACT_ISDA_BF', date(2024, 12, 31), date(2024, 12, 31), 0.0, "Same date - year end", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-010'),
        ('ACT_ACT_ISDA_BF', date(2024, 1, 1), date(2024, 1, 2), 1/366, "Single day in leap year", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-011'),
        ('ACT_ACT_ISDA_BF', date(2024, 12, 30), date(2025, 1, 2), 2/366 + 1/365, "Dec 30 to Jan 2 across year boundary", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-012'),
        ('ACT_ACT_ISDA_BF', date(2024, 6, 30), date(2024, 7, 1), 1/366, "Mid-year boundary (Jun 30 to Jul 1)", 'PASS', [], 'BF01-ACTACTISDA-FORMULA-013'),
        
        # ACT/ACT ICMA - BondForge formula-oracle implementation
        ('ACT_ACT_ICMA_BF', date(2025, 1, 15), date(2025, 7, 15), 0.5, "Regular semi-annual: 181/(181*2)", 'PASS', [[(date(2025, 1, 15), date(2025, 7, 15))], 2], 'BF03-ACTACTICMA-FORMULA-001'),
        ('ACT_ACT_ICMA_BF', date(2025, 1, 15), date(2025, 4, 15), 90/(182*2), "Short first: 90 days over prior nominal Oct-Apr period", 'PASS', [[(date(2024, 10, 15), date(2025, 4, 15))], 2], 'BF03-ACTACTICMA-FORMULA-002'),
        ('ACT_ACT_ICMA_BF', date(2002, 8, 15), date(2003, 7, 15), 153/(184*2) + 181/(181*2), "Long first: split across 184-day and 181-day nominal periods", 'PASS', [[(date(2002, 7, 15), date(2003, 1, 15)), (date(2003, 1, 15), date(2003, 7, 15))], 2], 'BF03-ACTACTICMA-FORMULA-003'),
        ('ACT_ACT_ICMA_BF', date(2000, 1, 30), date(2000, 6, 30), 152/(182*2), "Short final: 152 days over Jan-Jul nominal period", 'PASS', [[(date(2000, 1, 30), date(2000, 7, 30))], 2], 'BF03-ACTACTICMA-FORMULA-004'),
        ('ACT_ACT_ICMA_BF', date(2025, 1, 15), date(2025, 5, 15), 90/(90*4) + 30/(91*4), "Long final: split across 90-day and 91-day quarterly periods", 'PASS', [[(date(2025, 1, 15), date(2025, 4, 15)), (date(2025, 4, 15), date(2025, 7, 15))], 4], 'BF03-ACTACTICMA-FORMULA-005'),
        ('ACT_ACT_ICMA_BF', date(2024, 1, 15), date(2024, 7, 15), 0.5, "Regular semi-annual leap-year period", 'PASS', [[(date(2024, 1, 15), date(2024, 7, 15))], 2], 'BF03-ACTACTICMA-FORMULA-006'),
        ('ACT_ACT_ICMA_BF', date(2024, 1, 31), date(2024, 4, 30), 90/(182*2), "Short first EOM stub crossing leap day", 'PASS', [[(date(2023, 10, 31), date(2024, 4, 30))], 2], 'BF03-ACTACTICMA-FORMULA-007'),
        ('ACT_ACT_ICMA_BF', date(2025, 1, 15), date(2025, 1, 15), 0.0, "Zero-length accrual", 'PASS', [[], 2], 'BF03-ACTACTICMA-FORMULA-008'),

        # ACT/ACT ICMA - QuantLib ActualActual.Bond comparison
        ('ACT_ACT_ICMA', date(2025, 1, 15), date(2025, 7, 15), 0.5, "QuantLib regular semi-annual period", 'PASS', [date(2025, 1, 15), date(2025, 7, 15), 2], 'BF10-ACTACTICMA-QL-001'),
        ('ACT_ACT_ICMA', date(2025, 1, 15), date(2025, 4, 15), 90/(182*2), "QuantLib short first stub with prior nominal Oct-Apr period", 'PASS', [date(2024, 10, 15), date(2025, 4, 15), 2], 'BF10-ACTACTICMA-QL-002'),
        ('ACT_ACT_ICMA', date(2002, 8, 15), date(2003, 7, 15), 153/(184*2) + 181/(181*2), "QuantLib long first stub with two nominal semi-annual periods", 'PASS', [date(2003, 1, 15), date(2003, 7, 15), 2], 'BF10-ACTACTICMA-QL-003'),
        ('ACT_ACT_ICMA', date(2000, 1, 30), date(2000, 6, 30), 152/(182*2), "QuantLib short final stub", 'PASS', [date(2000, 1, 30), date(2000, 7, 30), 2], 'BF10-ACTACTICMA-QL-004'),
        ('ACT_ACT_ICMA', date(2025, 1, 15), date(2025, 5, 15), 90/(90*4) + 30/(91*4), "QuantLib long final quarterly stub", 'PASS', [date(2025, 1, 15), date(2025, 4, 15), 4], 'BF10-ACTACTICMA-QL-005'),
        ('ACT_ACT_ICMA', date(2024, 1, 31), date(2024, 4, 30), 90/(182*2), "QuantLib short first EOM stub crossing leap day", 'PASS', [date(2023, 10, 31), date(2024, 4, 30), 2], 'BF10-ACTACTICMA-QL-006'),
        ('ACT_ACT_ICMA', date(2024, 1, 15), date(2024, 7, 15), 0.5, "QuantLib leap-year regular semi-annual period", 'PASS', [date(2024, 1, 15), date(2024, 7, 15), 2], 'BF10-ACTACTICMA-QL-007'),
        
        # ACT/360
        ('ACT_360', date(2025, 1, 1), date(2025, 7, 1), 181/360, "Standard", 'PASS', [], 'DC-ACT360-001'),
        
        # ACT/365 Fixed
        ('ACT_365_FIXED', date(2025, 1, 1), date(2026, 1, 1), 365/365, "Standard", 'PASS', [], 'DC-ACT365F-001'),
        
        # 30/360 US (QuantLib USA convention)
        ('THIRTY_360_US', date(2025, 1, 31), date(2025, 2, 28), 28/360, "D1=31->30; D2=28 (no Feb rule for D2 since D1 not Feb-end)", 'PASS', [], 'DC-30US360-001'),
        ('THIRTY_360_US', date(2024, 1, 31), date(2024, 2, 29), 29/360, "D1=31->30; D2=29 (no Feb rule for D2 since D1 not Feb-end)", 'PASS', [], 'DC-30US360-002'),
        ('THIRTY_360_US', date(2025, 2, 28), date(2025, 3, 31), 30/360, "D1=Feb 28->30; D2=31->30 (D1=30)", 'PASS', [], 'DC-30US360-003'),
        ('THIRTY_360_US', date(2025, 2, 28), date(2026, 2, 28), 360/360, "Both Feb 28 non-leap->30", 'PASS', [], 'DC-30US360-004'),
        ('THIRTY_360_US', date(2024, 2, 29), date(2025, 2, 28), 360/360, "Leap Feb 29->30, non-leap Feb 28->30", 'PASS', [], 'DC-30US360-005'),
        ('THIRTY_360_US', date(2025, 2, 28), date(2025, 2, 28), 0.0, "Same date (zero interval)", 'PASS', [], 'DC-30US360-006'),
        ('THIRTY_360_US', date(2025, 2, 1), date(2025, 2, 28), 27/360, "Start is not February month-end; end February month-end remains unchanged", 'PASS', [], 'DC-30US360-007'),
        ('THIRTY_360_US', date(2025, 1, 30), date(2025, 2, 28), 28/360, "Start day 30; end February month-end is not adjusted", 'PASS', [], 'DC-30US360-008'),
        ('THIRTY_360_US', date(2024, 1, 30), date(2024, 2, 29), 29/360, "Leap-year end February month-end remains unchanged when start is not February month-end", 'PASS', [], 'DC-30US360-009'),
        
        # 30E/360 (European)
        ('THIRTY_E_360', date(2025, 1, 31), date(2025, 2, 28), 28/360, "No Feb special handling", 'PASS', [], 'DC-30E360-001'),
        ('THIRTY_E_360', date(2024, 1, 31), date(2024, 2, 29), 29/360, "Feb 29 -> 30 (min)", 'PASS', [], 'DC-30E360-002'),
        
        # 30E/360 ISDA - BondForge implementation (per ISDA 2006 Â§4.16(h))
        # These are explicit formula-oracle cases; PASS means the BondForge function
        # must equal the independently calculated expected fraction.
        ('THIRTY_E_360_ISDA_BF', date(2025, 1, 31), date(2025, 2, 28), 30/360, "Non-final [2025-01-31, 2025-02-28): D1=31->30; D2 Feb-end->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-001'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 1, 31), date(2025, 2, 28), 28/360, "Final [2025-01-31, 2025-02-28): D2 is Termination Date; retain 28", 'PASS', True, 'BF02-30E360ISDA-FORMULA-002'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 2, 1), date(2025, 2, 28), 29/360, "Non-final [2025-02-01, 2025-02-28): D2 Feb-end->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-003'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 2, 1), date(2025, 2, 28), 27/360, "Final [2025-02-01, 2025-02-28): D2 termination Feb-end remains 28", 'PASS', True, 'BF02-30E360ISDA-FORMULA-004'),
        ('THIRTY_E_360_ISDA_BF', date(2024, 2, 1), date(2024, 2, 29), 29/360, "Leap-year non-final D2 Feb-end->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-005'),
        ('THIRTY_E_360_ISDA_BF', date(2024, 2, 1), date(2024, 2, 29), 28/360, "Leap-year final D2 termination Feb-end remains 29", 'PASS', True, 'BF02-30E360ISDA-FORMULA-006'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 2, 28), date(2025, 3, 31), 30/360, "D1 Feb month-end->30; D2 day31->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-007'),
        ('THIRTY_E_360_ISDA_BF', date(2024, 2, 29), date(2024, 3, 31), 30/360, "Leap-year D1 Feb month-end->30; D2 day31->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-008'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 3, 31), date(2025, 5, 1), 31/360, "D1 day31->30; D2 day1 unchanged", 'PASS', False, 'BF02-30E360ISDA-FORMULA-009'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 1, 30), date(2025, 2, 28), 30/360, "D1 day30; non-final D2 Feb-end->30", 'PASS', False, 'BF02-30E360ISDA-FORMULA-010'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 1, 31), date(2025, 3, 31), 60/360, "D2 day31 adjusted to 30 even when termination flag is true", 'PASS', True, 'BF02-30E360ISDA-FORMULA-011'),
        ('THIRTY_E_360_ISDA_BF', date(2025, 1, 31), date(2025, 1, 31), 0.0, "Empty interval returns zero", 'PASS', [], 'BF02-30E360ISDA-FORMULA-012'),
        
        # QuantLib 30E/360 ISDA reference comparisons. The final extra_params
        # value is the contractual Termination Date passed to the QL constructor.
        ('THIRTY_E_360_ISDA_QL', date(2025, 1, 31), date(2025, 2, 28), 30/360, "Non-final February month-end; D1=31->30 and D2 Feb-end->30", 'PASS', date(2025, 6, 30), 'BF10-30E360ISDA-QL-001'),
        ('THIRTY_E_360_ISDA_QL', date(2024, 1, 31), date(2024, 2, 29), 30/360, "Leap-year non-final February month-end", 'PASS', date(2024, 6, 30), 'BF10-30E360ISDA-QL-002'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 1, 31), date(2025, 2, 28), 28/360, "Final February month-end; D2 is Termination Date", 'PASS', date(2025, 2, 28), 'BF10-30E360ISDA-QL-003'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 2, 1), date(2025, 2, 28), 29/360, "Non-final February month-end; D2 Feb-end->30", 'PASS', date(2025, 6, 30), 'BF10-30E360ISDA-QL-004'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 2, 1), date(2025, 2, 28), 27/360, "Final February month-end; D2 termination remains 28", 'PASS', date(2025, 2, 28), 'BF10-30E360ISDA-QL-005'),
        ('THIRTY_E_360_ISDA_QL', date(2024, 2, 1), date(2024, 2, 29), 28/360, "Leap-year final February month-end; D2 termination remains 29", 'PASS', date(2024, 2, 29), 'BF10-30E360ISDA-QL-006'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 2, 28), date(2025, 3, 31), 30/360, "D1 February month-end->30 and D2 day31->30", 'PASS', date(2025, 12, 31), 'BF10-30E360ISDA-QL-007'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 1, 31), date(2025, 3, 31), 60/360, "D2 day31 adjusts even when it is Termination Date", 'PASS', date(2025, 3, 31), 'BF10-30E360ISDA-QL-008'),
        ('THIRTY_E_360_ISDA_QL', date(2025, 1, 31), date(2025, 1, 31), 0.0, "Empty interval", 'PASS', date(2025, 1, 31), 'BF10-30E360ISDA-QL-009'),
    ]
    
    passed = 0
    failed = 0
    ref_count = 0
    pending_count = 0
    not_supported_count = 0
    executed_count = 0
    tolerance = 1e-10

    passed += status_regression_passed
    failed += status_regression_failed

    if not TEST_CASES:
        failed += 1
        print("FAIL | VALIDATION_CONFIG | No test cases are configured")

    case_ids = [tc[7] for tc in TEST_CASES if len(tc) > 7 and isinstance(tc[7], str)]
    missing_ids = len(TEST_CASES) - len(case_ids)
    duplicate_ids = sorted({case_id for case_id in case_ids if case_ids.count(case_id) > 1})
    malformed_ids = sorted({case_id for case_id in case_ids if not CASE_ID_PATTERN.fullmatch(case_id)})
    if missing_ids or duplicate_ids or malformed_ids:
        failed += 1
        print(
            f"FAIL | REGRESSION_REGISTRY | missing IDs={missing_ids}, "
            f"duplicate IDs={duplicate_ids}, malformed IDs={malformed_ids}"
        )

    regression_counts = {}
    for case_id in case_ids + status_regression_case_ids:
        group = case_id.split("-", 1)[0]
        regression_counts[group] = regression_counts.get(group, 0) + 1

    for tc in TEST_CASES:
        convention_name = tc[0]
        d1 = tc[1]
        d2 = tc[2]
        expected = tc[3]
        description = tc[4]
        status_expected = tc[5]
        extra_params = tc[6] if len(tc) > 6 else []
        case_id = tc[7] if len(tc) > 7 else "MISSING-CASE-ID-000"

        # Validate the declared expectation before running or skipping the case.
        # Unknown states and malformed PASS declarations are failures, never silent skips.
        if status_expected not in EXPECTED_STATUSES:
            failed += 1
            print(f"FAIL | {case_id} | {convention_name:25s} | {d1} -> {d2} | Invalid expected status: {status_expected!r}")
            print()
            continue

        if status_expected == PENDING:
            pending_count += 1
            print(f"PENDING | {case_id} | {convention_name:25s} | {d1} -> {d2} | {description} | Not executed")
            print()
            continue

        if status_expected == NOT_SUPPORTED:
            not_supported_count += 1
            print(f"NOT_SUPPORTED | {case_id} | {convention_name:25s} | {d1} -> {d2} | {description} | Not validated")
            print()
            continue

        expected_value = finite_expected_value(expected) if status_expected == PASS else None
        if status_expected == PASS and expected_value is None:
            failed += 1
            print(f"FAIL | {case_id} | {convention_name:25s} | {d1} -> {d2} | PASS requires a finite numeric expected value")
            print()
            continue

        executed_count += 1
        try:
            if convention_name == 'ACT_ACT_ISDA_BF':
                # BondForge ACT/ACT ISDA implementation
                yf = year_fraction_act_act_isda_bondforge(d1, d2)
            elif convention_name == 'ACT_ACT_ICMA_BF':
                # BondForge implementation against explicit nominal-period formula cases
                reference_periods = extra_params[0] if extra_params else []
                frequency = extra_params[1] if len(extra_params) > 1 else None
                yf = year_fraction_act_act_icma_bondforge(d1, d2, reference_periods, frequency)
            elif convention_name == 'ACT_ACT_ICMA':
                # ACT/ACT ICMA needs reference period and frequency
                ref_start = ql.Date(extra_params[0].day, extra_params[0].month, extra_params[0].year) if extra_params else None
                ref_end = ql.Date(extra_params[1].day, extra_params[1].month, extra_params[1].year) if len(extra_params) > 1 else None
                freq = extra_params[2] if len(extra_params) > 2 else None
                
                if ref_start and ref_end and freq:
                    yf = ql.ActualActual(ql.ActualActual.Bond).yearFraction(ql.Date(d1.day, d1.month, d1.year), ql.Date(d2.day, d2.month, d2.year), ref_start, ref_end)
                else:
                    yf = ql.ActualActual(ql.ActualActual.Bond).yearFraction(ql.Date(d1.day, d1.month, d1.year), ql.Date(d2.day, d2.month, d2.year))
            elif convention_name == 'THIRTY_E_360_ISDA_BF':
                # BondForge implementation per ISDA 4.16(h)
                is_term = extra_params if isinstance(extra_params, bool) else (extra_params[0] if extra_params else False)
                yf = year_fraction_30e_360_isda_bondforge(d1, d2, is_term)
            elif convention_name == 'THIRTY_E_360_ISDA_QL':
                # Use the dedicated QuantLib ISDA day counter. Its constructor
                # receives the actual contractual termination date for the bond.
                termination_date = to_ql_date(extra_params)
                ql_dc = ql.Thirty360(ql.Thirty360.ISDA, termination_date)
                yf = ql_dc.yearFraction(to_ql_date(d1), to_ql_date(d2))
            else:
                ql_dc = CONVENTION_MAP[convention_name]
                yf = ql_dc.yearFraction(ql.Date(d1.day, d1.month, d1.year), ql.Date(d2.day, d2.month, d2.year))
            
            # REF rows emit a calculated value for inspection but are not assertions.
            # Only PASS rows compare against an expected value and increment passed.
            if status_expected == REF:
                ref_count += 1
                print(f"REF | {case_id} | {convention_name:25s} | {d1} -> {d2} | {description} | Output only; not acceptance-checked")
                print(f"         Calculated value: {yf:.10f}")
            else:  # PASS was validated above and must have a finite expected value.
                diff = abs(yf - expected_value)
                status = PASS if diff < tolerance else FAIL

                if status == PASS:
                    passed += 1
                else:
                    failed += 1

                print(f"{status} | {case_id} | {convention_name:25s} | {d1} -> {d2} | {description}")
                print(f"         Expected: {expected_value:.10f} | Got: {yf:.10f} | Diff: {diff:.2e}")
                if convention_name == 'ACT_ACT_ICMA':
                    print(
                        f"         Nominal reference period: {extra_params[0]} -> {extra_params[1]} "
                        f"| Coupon frequency: {extra_params[2]}"
                    )
                elif convention_name == 'THIRTY_E_360_ISDA_QL':
                    print(f"         Contractual Termination Date: {extra_params}")
                print(f"         Tolerance: {tolerance:.2e}")

            print()

        except Exception as e:
            failed += 1
            print(f"FAIL | {case_id} | {convention_name:25s} | {d1} -> {d2} | Execution error")
            print(f"         Exception: {e}")
            print()
    
    # BF-01 / BF-03 invalid-input contract regression checks
    isda_negative_passed, isda_negative_failed, isda_negative_case_ids = run_act_act_isda_negative_tests()
    passed += isda_negative_passed
    failed += isda_negative_failed
    for case_id in isda_negative_case_ids:
        group = case_id.split("-", 1)[0]
        regression_counts[group] = regression_counts.get(group, 0) + 1

    icma_negative_passed, icma_negative_failed, icma_negative_case_ids = run_act_act_icma_negative_tests()
    passed += icma_negative_passed
    failed += icma_negative_failed
    for case_id in icma_negative_case_ids:
        group = case_id.split("-", 1)[0]
        regression_counts[group] = regression_counts.get(group, 0) + 1

    print("=" * 80)
    print(
        f"Results: {passed} passed, {failed} failed, {ref_count} reference-only, "
        f"{pending_count} pending, {not_supported_count} not supported; "
        f"{executed_count}/{len(TEST_CASES)} day-count cases executed"
    )
    print(f"Regression cases by group: {regression_counts}")
    print("=" * 80)

    # Exit code 0 is reserved for complete acceptance: every configured case
    # was executed and passed. REF output is diagnostic, not an assertion.
    return validation_result_status(failed, ref_count, pending_count, not_supported_count)

if __name__ == "__main__":
    success = run_validation()
    if success is True:
        exit(0)
    elif success is False:
        exit(1)
    else:
        exit(2)  # Incomplete: REF, PENDING, or NOT_SUPPORTED cases remain.