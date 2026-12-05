"""Immutable market-data curve models and discount-factor evaluation."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import numpy as np
from scipy.interpolate import CubicSpline  # type: ignore[import-untyped]

from ..enums import (
    CompoundingFrequency,
    CurveType,
    DayCountConvention,
    InterpolationMethod,
)


@dataclass(frozen=True, slots=True)
class CurveIdentity:
    """Traceable identity and financial conventions for one curve snapshot."""

    curve_id: str
    currency: str
    valuation_date: date
    curve_type: CurveType
    source: str
    timestamp: datetime
    day_count: DayCountConvention
    compounding: CompoundingFrequency | None
    interpolation: InterpolationMethod


@dataclass(frozen=True, slots=True)
class CurveNodeInput:
    """Caller-supplied market quote expressed as a tenor and Decimal value."""

    tenor: str
    value: Decimal | str | int


@dataclass(frozen=True, slots=True)
class CurveNode:
    """Normalized market quote with its derived date and curve time."""

    tenor: str
    value: Decimal
    pillar_date: date
    time_to_pillar: float


@dataclass(frozen=True, slots=True)
class CurveValidationResult:
    """Basic admissibility result; optional shape diagnostics are warnings."""

    curve_id: str
    valid: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    node_count: int
    tenor_range: str


@dataclass(frozen=True, slots=True)
class DiscountCurve:
    """Validated zero-rate or discount-factor curve with no-extrapolation policy."""

    identity: CurveIdentity
    nodes: tuple[CurveNode, ...]
    discount_factors: tuple[float, ...]
    zero_rates: tuple[float, ...]
    forward_rates: tuple[float, ...]
    first_pillar_time: float
    max_pillar_time: float
    _zero_spline: CubicSpline | None = field(default=None, repr=False, compare=False)

    def _periods(self) -> int | None:
        compounding = self.identity.compounding
        if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
            return None
        return {
            CompoundingFrequency.ANNUAL: 1,
            CompoundingFrequency.SEMIANNUAL: 2,
            CompoundingFrequency.QUARTERLY: 4,
            CompoundingFrequency.MONTHLY: 12,
        }[compounding]

    def _discount_from_zero(self, rate: float, time: float) -> float:
        if not math.isfinite(rate):
            from .errors import InterpolationError

            raise InterpolationError("INTERPOLATION_FAILURE: interpolated zero rate is not finite")
        periods = self._periods()
        if periods is None:
            exponent = -rate * time
            if exponent > 709 or exponent < -745:
                from .errors import InterpolationError

                raise InterpolationError(
                    "INTERPOLATION_FAILURE: discount factor overflow/underflow"
                )
            result = math.exp(exponent)
        else:
            base = 1.0 + rate / periods
            if base <= 0:
                from .errors import InterpolationError

                raise InterpolationError(
                    "INTERPOLATION_FAILURE: zero rate outside compounding domain"
                )
            try:
                result = base ** (-periods * time)
            except OverflowError as exc:
                from .errors import InterpolationError

                raise InterpolationError(
                    "INTERPOLATION_FAILURE: discount factor overflow"
                ) from exc
        self._require_valid_df(result)
        return result

    @staticmethod
    def _require_valid_df(value: float) -> None:
        if not math.isfinite(value) or value <= 0:
            from .errors import InterpolationError

            raise InterpolationError(
                "INTERPOLATION_FAILURE: evaluated discount factor must be finite and positive"
            )

    def _short_end_discount_factor(self, time: float) -> float:
        method = self.identity.interpolation
        first_df = self.discount_factors[0]
        first_time = self.first_pillar_time
        if method is InterpolationMethod.LINEAR_DF:
            value = 1.0 + (first_df - 1.0) * time / first_time
            self._require_valid_df(value)
            return value
        if method is InterpolationMethod.LOG_LINEAR_DF:
            value = math.exp(math.log(first_df) * time / first_time)
            self._require_valid_df(value)
            return value
        return self._discount_from_zero(self.zero_rates[0], time)

    def _interpolate_zero(self, time: float) -> float:
        times = np.fromiter((node.time_to_pillar for node in self.nodes), dtype=float)
        rates = np.asarray(self.zero_rates, dtype=float)
        if time < self.first_pillar_time:
            return float(rates[0])
        if self.identity.interpolation is InterpolationMethod.CUBIC_SPLINE:
            if self._zero_spline is None:
                from .errors import InterpolationError

                raise InterpolationError("INTERPOLATION_FAILURE: cubic spline is unavailable")
            return float(self._zero_spline(time))
        return float(np.interp(time, times, rates))

    def _interpolate_discount(self, time: float) -> float:
        times = np.fromiter((node.time_to_pillar for node in self.nodes), dtype=float)
        dfs = np.asarray(self.discount_factors, dtype=float)
        if self.identity.interpolation is InterpolationMethod.LINEAR_DF:
            return float(np.interp(time, times, dfs))
        log_dfs = np.log(dfs)
        return float(math.exp(float(np.interp(time, times, log_dfs))))

    def discount_factor(self, time: float) -> float:
        """Return DF from valuation date; reject negative time and extrapolation."""
        try:
            t = float(time)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("curve time must be a finite number") from exc
        if not math.isfinite(t):
            raise ValueError("curve time must be finite")
        if t < 0:
            raise ValueError("negative time to pillar is not supported")
        if t == 0:
            return 1.0
        if t > self.max_pillar_time:
            from .errors import ExtrapolationError

            raise ExtrapolationError(
                f"EXTRAPOLATION_NOT_ALLOWED: {t} exceeds maximum pillar {self.max_pillar_time}"
            )
        method = self.identity.interpolation
        if t < self.first_pillar_time:
            result = self._short_end_discount_factor(t)
        elif method in {
            InterpolationMethod.LINEAR_ZERO,
            InterpolationMethod.CUBIC_SPLINE,
        }:
            result = self._discount_from_zero(self._interpolate_zero(t), t)
        else:
            result = self._interpolate_discount(t)
        self._require_valid_df(result)
        return result

    def zero_rate(self, time: float) -> float:
        """Return the implied zero rate at positive time; undefined at t=0."""
        t = float(time)
        if not math.isfinite(t) or t <= 0:
            raise ValueError("zero rate is defined only for finite positive time")
        df = self.discount_factor(t)
        compounding = self.identity.compounding
        if compounding is None or compounding is CompoundingFrequency.CONTINUOUS:
            return -math.log(df) / t
        periods = self._periods()
        if periods is None:
            raise ValueError("unsupported compounding convention")
        try:
            return float(periods * (df ** (-1.0 / (periods * t)) - 1.0))
        except OverflowError as exc:
            from .errors import InterpolationError

            raise InterpolationError(
                "INTERPOLATION_FAILURE: implied zero rate overflow"
            ) from exc
