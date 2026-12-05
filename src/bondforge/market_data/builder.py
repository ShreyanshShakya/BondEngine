"""Curve construction, tenor parsing, validation, and derived market data."""
# ruff: noqa: I001

from __future__ import annotations

import math  # noqa: I001
import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import TypeVar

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

type CurveNodeLike = CurveNodeInput | tuple[str, Decimal | str | int]

EnumT = TypeVar("EnumT", bound=Enum)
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
        return valuation_date + relativedelta(months=amount)
    return valuation_date + relativedelta(years=amount)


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
        raise ValueError("boolean is not a valid curve quote")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("curve quote must be Decimal-compatible") from exc
    if not result.is_finite():
        raise ValueError("curve quote must be finite")
    return result


def _enum_value(enum_type: type[EnumT], value: object, field_name: str) -> EnumT:
    try:
        return value if isinstance(value, enum_type) else enum_type(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"unsupported {field_name}: {value!r}") from exc


def _periods(compounding: CompoundingFrequency | None) -> int | None:
    if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
        return None
    return {
        CompoundingFrequency.ANNUAL: 1,
        CompoundingFrequency.SEMIANNUAL: 2,
        CompoundingFrequency.QUARTERLY: 4,
        CompoundingFrequency.MONTHLY: 12,
    }[compounding]


def _discount_from_zero(rate: float, time: float, compounding: CompoundingFrequency) -> float:
    periods = _periods(compounding)
    if periods is None:
        exponent = -rate * time
        if exponent > 709 or exponent < -745:
            raise ValueError("zero-rate quote produces discount-factor overflow/underflow")
        value = math.exp(exponent)
    else:
        base = 1.0 + rate / periods
        if base <= 0:
            raise ValueError(
                f"zero rate {rate} is outside the {compounding.value} compounding domain"
            )
        try:
            value = base ** (-periods * time)
        except OverflowError as exc:
            raise ValueError(
                "zero-rate quote produces discount-factor overflow"
            ) from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError("zero-rate quote produces a non-finite or non-positive discount factor")
    return value


def _implied_zero_rate(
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
        return periods * (discount_factor ** (-1.0 / (periods * time)) - 1.0)
    except OverflowError as exc:
        raise ValueError("discount factor implies a zero-rate overflow") from exc


def _normalize_node(raw: CurveNodeLike) -> CurveNodeInput:
    if isinstance(raw, CurveNodeInput):
        return raw
    if isinstance(raw, tuple) and len(raw) == 2:
        return CurveNodeInput(tenor=raw[0], value=raw[1])
    raise TypeError("each node must be CurveNodeInput or a (tenor, value) pair")


def _build_curve(
    *,
    curve_id: str,
    currency: str,
    valuation_date: date,
    curve_type: CurveType | str,
    nodes: Sequence[CurveNodeLike],
    day_count: DayCountConvention | str,
    interpolation: InterpolationMethod | str,
    compounding: CompoundingFrequency | str | None,
    source: str | None,
    timestamp: datetime | None,
    registry: CurrencyPrecisionRegistry,
) -> tuple[DiscountCurve | None, CurveValidationResult]:
    issues: list[CurveValidationIssue] = []
    normalized_id = curve_id.strip() if isinstance(curve_id, str) else ""
    if not normalized_id or len(normalized_id) > 64:
        issues.append(
            CurveValidationIssue("INVALID_CURVE_ID", "curve_id must contain 1–64 characters")
        )
    if not isinstance(valuation_date, date) or isinstance(valuation_date, datetime):
        issues.append(
            CurveValidationIssue("INVALID_VALUATION_DATE", "valuation_date must be datetime.date")
        )
    try:
        normalized_currency = registry.normalize_code(currency)
        registry.get(normalized_currency)
    except (TypeError, ValueError, InvalidCurrencyError, UnsupportedCurrencyError) as exc:
        normalized_currency = ""
        issues.append(CurveValidationIssue("INVALID_CURRENCY", str(exc)))

    try:
        selected_type = _enum_value(CurveType, curve_type, "curve_type")
        if selected_type not in _SUPPORTED_CURVE_TYPES:
            issues.append(
                CurveValidationIssue(
                    "UNSUPPORTED_CURVE_TYPE",
                    "Phase 3 supports ZERO_RATES and DISCOUNT_FACTORS only",
                )
            )
    except ValueError as exc:
        selected_type = CurveType.ZERO_RATES
        issues.append(CurveValidationIssue("UNSUPPORTED_CURVE_TYPE", str(exc)))

    try:
        selected_day_count = _enum_value(DayCountConvention, day_count, "day_count")
    except ValueError as exc:
        selected_day_count = DayCountConvention.ACT_365_FIXED
        issues.append(CurveValidationIssue("INVALID_DAY_COUNT", str(exc)))

    try:
        selected_interpolation = _enum_value(InterpolationMethod, interpolation, "interpolation")
        if selected_interpolation not in _SUPPORTED_INTERPOLATIONS:
            issues.append(
                CurveValidationIssue(
                    "UNSUPPORTED_INTERPOLATION",
                    "supported methods for Phase 3 are LINEAR_ZERO, LINEAR_DF, "
                    "LOG_LINEAR_DF, and CUBIC_SPLINE",
                )
            )
    except ValueError as exc:
        selected_interpolation = InterpolationMethod.LINEAR_ZERO
        issues.append(CurveValidationIssue("UNSUPPORTED_INTERPOLATION", str(exc)))

    selected_compounding: CompoundingFrequency | None
    try:
        selected_compounding = (
            None
            if compounding is None
            else _enum_value(CompoundingFrequency, compounding, "compounding")
        )
    except ValueError as exc:
        selected_compounding = None
        issues.append(CurveValidationIssue("INVALID_COMPOUNDING", str(exc)))
    if selected_type is CurveType.ZERO_RATES and selected_compounding is None:
        issues.append(
            CurveValidationIssue("INVALID_COMPOUNDING", "ZERO_RATES curves require compounding")
        )

    selected_source = source.strip() if isinstance(source, str) else "UNSPECIFIED"
    if not selected_source:
        issues.append(CurveValidationIssue("INVALID_SOURCE", "source must not be empty"))
    selected_timestamp = timestamp or datetime.now(UTC)
    if not isinstance(selected_timestamp, datetime):
        issues.append(CurveValidationIssue("INVALID_TIMESTAMP", "timestamp must be datetime"))
    elif selected_timestamp.tzinfo is None or selected_timestamp.utcoffset() is None:
        issues.append(CurveValidationIssue("INVALID_TIMESTAMP", "timestamp must be timezone-aware"))

    raw_nodes = list(nodes) if isinstance(nodes, Sequence) else []
    if len(raw_nodes) < 2:
        issues.append(
            CurveValidationIssue("INSUFFICIENT_NODES", "at least two market nodes are required")
        )

    normalized_nodes: list[tuple[str, Decimal, date, float]] = []
    seen_tenors: set[str] = set()
    for index, raw in enumerate(raw_nodes):
        try:
            item = _normalize_node(raw)
            if not isinstance(item.tenor, str):
                raise ValueError("tenor must be a string")
            tenor = item.tenor
            if tenor in seen_tenors:
                issues.append(CurveValidationIssue("DUPLICATE_TENOR", f"duplicate tenor {tenor}"))
                continue
            seen_tenors.add(tenor)
            pillar = parse_tenor(valuation_date, tenor)
            if pillar <= valuation_date:
                raise ValueError("tenor must produce a positive pillar date")
            quote = _as_decimal(item.value)
            time = float(curve_year_fraction(valuation_date, pillar, selected_day_count))
            if not math.isfinite(time) or time <= 0:
                raise ValueError("tenor must produce a finite positive curve time")
            normalized_nodes.append((tenor, quote, pillar, time))
        except (TypeError, ValueError, OverflowError) as exc:
            issues.append(CurveValidationIssue("INVALID_NODE", f"nodes[{index}]: {exc}"))

    normalized_nodes.sort(key=lambda item: item[3])
    for left, right in zip(normalized_nodes, normalized_nodes[1:], strict=False):
        if right[3] <= left[3]:
            issues.append(
                CurveValidationIssue(
                    "UNORDERED_PILLARS",
                    f"pillar times must be strictly increasing ({left[0]}, {right[0]})",
                )
            )

    tenor_range = (
        f"{normalized_nodes[0][0]} - {normalized_nodes[-1][0]}" if normalized_nodes else ""
    )
    if issues:
        result = CurveValidationResult(
            curve_id=normalized_id,
            valid=False,
            errors=tuple(f"{issue.code}: {issue.message}" for issue in issues),
            warnings=(),
            node_count=len(raw_nodes),
            tenor_range=tenor_range,
        )
        return None, result

    curve_nodes = tuple(
        CurveNode(tenor=tenor, value=value, pillar_date=pillar, time_to_pillar=time)
        for tenor, value, pillar, time in normalized_nodes
    )
    times = tuple(node.time_to_pillar for node in curve_nodes)
    values = tuple(float(node.value) for node in curve_nodes)

    if selected_type is CurveType.ZERO_RATES:
        assert selected_compounding is not None
        zero_rates = values
        dfs_list: list[float] = []
        for rate, time in zip(zero_rates, times, strict=True):
            try:
                dfs_list.append(_discount_from_zero(rate, time, selected_compounding))
            except ValueError as exc:
                issues.append(CurveValidationIssue("INVALID_VALUE", str(exc)))
                break
        discount_factors = tuple(dfs_list)
    else:
        discount_factors = values
        zero_rates_list: list[float] = []
        for df, time in zip(discount_factors, times, strict=True):
            if not math.isfinite(df):
                issues.append(
                    CurveValidationIssue("NON_FINITE_DF", "discount factors must be finite")
                )
                break
            if df <= 0:
                issues.append(
                    CurveValidationIssue("NON_POSITIVE_DF", "discount factors must be positive")
                )
                break
            try:
                zero_rates_list.append(_implied_zero_rate(df, time, selected_compounding))
            except (ValueError, OverflowError) as exc:
                issues.append(CurveValidationIssue("INVALID_VALUE", str(exc)))
                break
        zero_rates = tuple(zero_rates_list)

    if selected_type is CurveType.ZERO_RATES and any(
        not math.isfinite(rate) for rate in zero_rates
    ):
        issues.append(CurveValidationIssue("INVALID_VALUE", "zero rates must be finite"))

    if issues:
        result = CurveValidationResult(
            curve_id=normalized_id,
            valid=False,
            errors=tuple(f"{issue.code}: {issue.message}" for issue in issues),
            warnings=(),
            node_count=len(raw_nodes),
            tenor_range=tenor_range,
        )
        return None, result

    forwards: list[float] = []
    periods = _periods(selected_compounding)
    for index in range(len(discount_factors) - 1):
        dt = times[index + 1] - times[index]
        try:
            ratio = discount_factors[index] / discount_factors[index + 1]
            if periods is None:
                forward = math.log(ratio) / dt
            else:
                forward = periods * (ratio ** (1.0 / (periods * dt)) - 1.0)
        except (OverflowError, ValueError, ZeroDivisionError) as exc:
            issues.append(
                CurveValidationIssue("INVALID_VALUE", f"derived forward rate failed: {exc}")
            )
            break
        if not math.isfinite(forward):
            issues.append(
                CurveValidationIssue("INVALID_VALUE", "derived forward rate is not finite")
            )
            break
        forwards.append(forward)

    spline = None
    if selected_interpolation is InterpolationMethod.CUBIC_SPLINE:
        try:
            spline = CubicSpline(
                (0.0, *times),
                (zero_rates[0], *zero_rates),
                bc_type="natural",
                extrapolate=False,
            )
        except (ValueError, FloatingPointError) as exc:
            issues.append(CurveValidationIssue("INTERPOLATION_FAILURE", str(exc)))

    if issues:
        result = CurveValidationResult(
            curve_id=normalized_id,
            valid=False,
            errors=tuple(f"{issue.code}: {issue.message}" for issue in issues),
            warnings=(),
            node_count=len(raw_nodes),
            tenor_range=tenor_range,
        )
        return None, result

    identity = CurveIdentity(
        curve_id=normalized_id,
        currency=normalized_currency,
        valuation_date=valuation_date,
        curve_type=selected_type,
        source=selected_source,
        timestamp=selected_timestamp,
        day_count=selected_day_count,
        compounding=selected_compounding,
        interpolation=selected_interpolation,
    )
    curve = DiscountCurve(
        identity=identity,
        nodes=curve_nodes,
        discount_factors=tuple(discount_factors),
        zero_rates=tuple(zero_rates),
        forward_rates=tuple(forwards),
        first_pillar_time=times[0],
        max_pillar_time=times[-1],
        _zero_spline=spline,
    )
    result = CurveValidationResult(
        curve_id=normalized_id,
        valid=True,
        errors=(),
        warnings=(),
        node_count=len(curve_nodes),
        tenor_range=tenor_range,
    )
    return curve, result


def validate_curve(
    *,
    curve_id: str,
    currency: str,
    valuation_date: date,
    curve_type: CurveType | str,
    nodes: Sequence[CurveNodeLike],
    day_count: DayCountConvention | str,
    interpolation: InterpolationMethod | str,
    compounding: CompoundingFrequency | str | None = None,
    source: str | None = None,
    timestamp: datetime | None = None,
    registry: CurrencyPrecisionRegistry | None = None,
) -> CurveValidationResult:
    """Return basic curve admissibility without raising for invalid market inputs."""
    _, result = _build_curve(
        curve_id=curve_id,
        currency=currency,
        valuation_date=valuation_date,
        curve_type=curve_type,
        nodes=nodes,
        day_count=day_count,
        interpolation=interpolation,
        compounding=compounding,
        source=source,
        timestamp=timestamp,
        registry=registry or DEFAULT_CURRENCY_REGISTRY,
    )
    return result


def build_curve(
    *,
    curve_id: str,
    currency: str,
    valuation_date: date,
    curve_type: CurveType | str,
    nodes: Sequence[CurveNodeLike],
    day_count: DayCountConvention | str,
    interpolation: InterpolationMethod | str,
    compounding: CompoundingFrequency | str | None = None,
    source: str | None = None,
    timestamp: datetime | None = None,
    registry: CurrencyPrecisionRegistry | None = None,
) -> DiscountCurve:
    """Build and validate an immutable zero-rate or discount-factor curve."""
    curve, result = _build_curve(
        curve_id=curve_id,
        currency=currency,
        valuation_date=valuation_date,
        curve_type=curve_type,
        nodes=nodes,
        day_count=day_count,
        interpolation=interpolation,
        compounding=compounding,
        source=source,
        timestamp=timestamp,
        registry=registry or DEFAULT_CURRENCY_REGISTRY,
    )
    if curve is None:
        issues = tuple(
            CurveValidationIssue(
                code=error.split(":", 1)[0],
                message=error.split(":", 1)[1].strip() if ":" in error else error,
            )
            for error in result.errors
        )
        raise CurveValidationError(issues)
    return curve
