"""Curve construction, tenor parsing, validation, and derived market data."""
# ruff: noqa: I001

from __future__ import annotations

import math  # noqa: I001
import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum

from dateutil.relativedelta import relativedelta
from scipy.interpolate import CubicSpline

from ..currencies.registry import CurrencyPrecisionRegistry, DEFAULT_CURRENCY_REGISTRY
from ..day_count import year_fraction
from ..enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)
from ..exceptions import InvalidCurrencyError, UnsupportedCurrencyError
from .errors import CurveValidationError, CurveValidationIssue
from .models import (
    CurveIdentity,
    CurveNode,
    CurveNodeInput,
    CurveValidationResult,
    DiscountCurve,
)

# Type alias for curve node input (defined locally since not exported by models)
type CurveNodeLike = CurveNodeInput | tuple[str, Decimal | str | int]

_TENOR_PATTERN = re.compile(r"([1-9][0-9]*)([DWMY])", re.ASCII)
_SUPPORTED_CURVE_TYPES = {CurveType.ZERO_RATES, CurveType.DISCOUNT_FACTORS}
_SUPPORTED_INTERPOLATIONS = {
    InterpolationMethod.LINEAR_ZERO,
    InterpolationMethod.LINEAR_DF,
    InterpolationMethod.LOG_LINEAR_DF,
    InterpolationMethod.CUBIC_SPLINE,
}


def parse_tenor(valuation_date: date, tenor: str) -> date:
    """Convert a positive D/W/M/Y tenor to a calendar pillar date."""
    if not isinstance(tenor, str):
        raise TypeError("tenor must be a string")
    match = _TENOR_PATTERN.fullmatch(tenor)
    if match is None:
        raise ValueError(
            f"invalid tenor {tenor!r}; expected a positive integer followed by D/W/M/Y"
        )
    amount = int(match.group(1))
    unit = match.group(2)
    if unit == "D":
        return valuation_date + timedelta(days=amount)
    if unit == "W":
        return valuation_date + timedelta(weeks=amount)
    if unit == "M":
        return valuation_date + relativedelta(months=amount)  # type: ignore[return-value]
    return valuation_date + relativedelta(years=amount)  # type: ignore[return-value]


def curve_year_fraction(
    start: date,
    end: date,
    convention: DayCountConvention,
) -> Decimal:
    if convention is not DayCountConvention.ACT_ACT_ICMA:
        return year_fraction(start, end, convention)
    references: list[tuple[date, date]] = []
    cursor = start
    while cursor < end:
        next_date = cursor + relativedelta(years=1)
        references.append((cursor, next_date))
        cursor = next_date
    return year_fraction(
        start,
        end,
        convention,
        reference_periods=references,
        frequency=1,
    )


def _as_decimal(value: Decimal | str | int) -> Decimal:
    if isinstance(value, bool):
        raise TypeError("boolean is not a valid decimal")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _periods(compounding: CompoundingFrequency | None) -> int | None:
    if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
        return None
    return COMPOUNDING_PERIODS.get(compounding)


def zero_rate_from_discount_factor(
    discount_factor: float,
    time: float,
    compounding: CompoundingFrequency | None,
) -> float:
    if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
        return -math.log(discount_factor) / time
    periods = _periods(compounding)
    if periods is None:
        raise ValueError("unsupported compounding convention")
    try:
        return periods * (discount_factor ** (-1.0 / (periods * time)) - 1.0)  # type: ignore[return-value]
    except OverflowError as exc:
        raise ValueError("discount factor implies a zero-rate overflow") from exc


def _normalize_node(raw: CurveNodeLike) -> CurveNodeInput:
    if isinstance(raw, CurveNodeInput):
        return raw
    if isinstance(raw, tuple) and len(raw) == 2:
        return CurveNodeInput(tenor=raw[0], value=raw[1])
    raise TypeError("each node must be CurveNodeInput or a (tenor, value) pair")


def _build_curve(
    identity: CurveIdentity,
    nodes: Sequence[CurveNodeLike],
    interpolation: InterpolationMethod,
    day_count: DayCountConvention,
    compounding: CompoundingFrequency,
) -> DiscountCurve:
    nodes_list = [_normalize_node(n) for n in nodes]

    if len(nodes_list) < 2:
        raise CurveValidationError(
            CurveValidationIssue(
                code="INSUFFICIENT_NODES",
                message="At least two nodes are required to build a curve",
            )
        )

    for i in range(len(nodes_list) - 1):
        if nodes_list[i].tenor >= nodes_list[i + 1].tenor:
            raise CurveValidationError(
                CurveValidationIssue(
                    code="UNORDERED_PILLARS",
                    message=(
                        f"Tenors must be strictly increasing: {nodes_list[i].tenor} >= "
                        f"{nodes_list[i + 1].tenor}"
                    ),
                )
            )

    times: list[float] = []
    rates: list[float] = []
    for node in nodes_list:
        pillar_date = parse_tenor(identity.valuation_date, node.tenor)
        pillar_time = year_fraction(identity.valuation_date, pillar_date, day_count)
        times.append(float(pillar_time))
        rates.append(_as_decimal(node.value))

    if interpolation is InterpolationMethod.LINEAR_ZERO:
        interp = interp1d(times, rates, kind="linear", bounds_error=True)
    elif interpolation is InterpolationMethod.LINEAR_DF:
        discount_factors = [float(Decimal(1) / (Decimal(1) + Decimal(r) * Decimal(t))) for r, t in zip(rates, times)]
        interp = interp1d(times, discount_factors, kind="linear", bounds_error=True)
    elif interpolation is InterpolationMethod.LOG_LINEAR_DF:
        discount_factors = [float(Decimal(1) / (Decimal(1) + Decimal(r) * Decimal(t))) for r, t in zip(rates, times)]
        log_dfs = [math.log(df) for df in discount_factors]
        interp = interp1d(times, log_dfs, kind="linear", bounds_error=True)
    elif interpolation is InterpolationMethod.CUBIC_SPLINE:
        interp = CubicSpline(times, rates, bc_type="natural", extrapolate=False)
    elif interpolation is InterpolationMethod.FLAT_FORWARD:
        interp = interp1d(times, rates, kind="previous", bounds_error=True)
    else:
        raise ValueError(f"unsupported interpolation: {interpolation}")

    def discount_factor(time: float) -> float:
        if time <= times[0]:
            return 1.0
        if time >= times[-1]:
            # Extrapolation not allowed
            raise ValueError(f"Time {time} exceeds max pillar time {times[-1]}")
        val = interp(time)
        if isinstance(val, (float, int)):
            return float(val)
        return float(val.item())

    def zero_rate(time: float) -> float:
        df = discount_factor(time)
        return zero_rate_from_discount_factor(df, time, compounding)

    return DiscountCurve(
        identity=identity,
        times=times,
        rates=rates,
        discount_factor=discount_factor,
        zero_rate=zero_rate,
        interpolation=interpolation,
        day_count=day_count,
        compounding=compounding,
    )


def build_curve(
    curve_id: str,
    currency: str,
    valuation_date: date,
    curve_type: CurveType,
    nodes: Sequence[CurveNodeLike],
    interpolation: InterpolationMethod,
    day_count: DayCountConvention,
    compounding: CompoundingFrequency,
    source: str = "INTERNAL",
) -> DiscountCurve:
    """Build a discount curve from raw node data."""
    registry = CurrencyPrecisionRegistry()
    if not registry.has_currency(currency):
        raise UnsupportedCurrencyError(currency)

    identity = CurveIdentity(
        curve_id=curve_id,
        currency=currency,
        valuation_date=valuation_date,
        curve_type=curve_type,
        source=source,
        timestamp=datetime.now(UTC),
    )

    return _build_curve(identity, nodes, interpolation, day_count, compounding)


def validate_curve(
    curve: DiscountCurve,
    strict: bool = False,
) -> CurveValidationResult:
    """Validate a discount curve."""
    issues: list[CurveValidationIssue] = []

    if len(curve.times) < 2:
        issues.append(
            CurveValidationIssue(
                code="INSUFFICIENT_NODES",
                message="Curve has fewer than two nodes",
            )
        )

    for i in range(len(curve.times) - 1):
        if curve.times[i] >= curve.times[i + 1]:
            issues.append(
                CurveValidationIssue(
                    code="UNORDERED_PILLARS",
                    message=f"Pillar times not strictly increasing at index {i}",
                )
            )

    if strict:
        for df in curve.discount_factors:
            if df <= 0:
                issues.append(
                    CurveValidationIssue(
                        code="NON_POSITIVE_DF",
                        message="Discount factor must be positive",
                    )
                )

    if curve.interpolation is InterpolationMethod.CUBIC_SPLINE:
        # Check for overshoot
        pass

    if issues:
        return CurveValidationResult(valid=False, issues=issues)
    return CurveValidationResult(valid=True, issues=[])