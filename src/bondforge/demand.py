"""Parameter-driven constant-elasticity demand calculations.

This theoretical model is deliberately independent of market calibration. Callers
supply the reference observations and elasticity; no bond identifiers, prices, or
quantities are embedded in the calculation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, DecimalException


@dataclass(frozen=True, slots=True)
class DemandElasticityParameters:
    """Reference observations and price elasticity supplied by the caller."""

    reference_price: Decimal = Decimal("100")
    reference_quantity: Decimal = Decimal("1")
    elasticity: Decimal = Decimal("-1")

    def __post_init__(self) -> None:
        for name in ("reference_price", "reference_quantity", "elasticity"):
            value = getattr(self, name)
            if not isinstance(value, Decimal):
                try:
                    value = Decimal(str(value))
                except (TypeError, ValueError, DecimalException) as exc:
                    raise ValueError(f"{name} must be Decimal-compatible") from exc
                object.__setattr__(self, name, value)
            if not value.is_finite():
                raise ValueError(f"{name} must be finite")
        if self.reference_price <= 0:
            raise ValueError("reference_price must be strictly positive")
        if self.reference_quantity <= 0:
            raise ValueError("reference_quantity must be strictly positive")
        if self.elasticity >= 0:
            raise ValueError("elasticity must be strictly negative")


@dataclass(frozen=True, slots=True)
class ElasticityResult:
    """Demand and revenue implied by a constant-elasticity demand curve."""

    reference_price: Decimal
    reference_quantity: Decimal
    elasticity: Decimal
    current_price: Decimal
    implied_quantity: Decimal
    revenue_at_current: Decimal


def calculate_demand_elasticity(
    current_price: Decimal | str | int,
    parameters: DemandElasticityParameters,
) -> ElasticityResult:
    """Evaluate Q(P) = Q0 * (P / P0)**epsilon and R(P) = P * Q(P).

    The function does not estimate or calibrate elasticity and intentionally
    does not claim an optimal price. All inputs are explicit and all outputs
    retain Decimal arithmetic.
    """
    if not isinstance(parameters, DemandElasticityParameters):
        raise TypeError("parameters must be DemandElasticityParameters")
    try:
        price = current_price if isinstance(current_price, Decimal) else Decimal(str(current_price))
    except (TypeError, ValueError, DecimalException) as exc:
        raise ValueError("current_price must be Decimal-compatible") from exc
    if not price.is_finite() or price <= 0:
        raise ValueError("current_price must be finite and strictly positive")

    try:
        quantity = (
            parameters.reference_quantity
            * (price / parameters.reference_price) ** parameters.elasticity
        )
        revenue = price * quantity
    except (DecimalException, OverflowError, ZeroDivisionError) as exc:
        raise ValueError("demand calculation is outside the supported Decimal range") from exc

    if not quantity.is_finite() or quantity <= 0 or not revenue.is_finite():
        raise ValueError("demand calculation produced a non-finite or non-positive result")

    return ElasticityResult(
        reference_price=parameters.reference_price,
        reference_quantity=parameters.reference_quantity,
        elasticity=parameters.elasticity,
        current_price=price,
        implied_quantity=quantity,
        revenue_at_current=revenue,
    )
