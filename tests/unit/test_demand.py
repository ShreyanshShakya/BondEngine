from decimal import Decimal

import pytest

from bondforge.demand import DemandElasticityParameters, calculate_demand_elasticity


@pytest.mark.parametrize(
    ("reference_price", "reference_quantity", "elasticity", "current_price"),
    [
        ("100", "1", "-1", "100"),
        ("100", "250", "-1.5", "125"),
        ("97.25", "42.5", "-2.25", "83.10"),
        ("102.75", "0.125", "-0.5", "119.40"),
        ("1000", "750", "-3", "800"),
    ],
)
def test_demand_and_revenue_are_calculated_from_runtime_parameters(
    reference_price: str,
    reference_quantity: str,
    elasticity: str,
    current_price: str,
) -> None:
    parameters = DemandElasticityParameters(
        reference_price=Decimal(reference_price),
        reference_quantity=Decimal(reference_quantity),
        elasticity=Decimal(elasticity),
    )
    result = calculate_demand_elasticity(Decimal(current_price), parameters)

    expected_quantity = Decimal(reference_quantity) * (
        Decimal(current_price) / Decimal(reference_price)
    ) ** Decimal(elasticity)
    assert result.implied_quantity == expected_quantity
    assert result.revenue_at_current == Decimal(current_price) * expected_quantity
    assert result.reference_price == Decimal(reference_price)
    assert result.reference_quantity == Decimal(reference_quantity)
    assert result.elasticity == Decimal(elasticity)


def test_quantity_decreases_as_price_increases_for_negative_elasticity() -> None:
    parameters = DemandElasticityParameters(
        reference_price=Decimal("100"),
        reference_quantity=Decimal("50"),
        elasticity=Decimal("-1.75"),
    )
    quantities = [
        calculate_demand_elasticity(price, parameters).implied_quantity
        for price in map(Decimal, ("80", "90", "100", "110", "120"))
    ]
    assert all(left > right for left, right in zip(quantities, quantities[1:], strict=False))


def test_unit_elasticity_keeps_revenue_constant_without_claiming_optimum() -> None:
    parameters = DemandElasticityParameters(elasticity=Decimal("-1"))
    revenues = [
        calculate_demand_elasticity(price, parameters).revenue_at_current
        for price in map(Decimal, ("50", "100", "200"))
    ]
    assert revenues[0] == revenues[1] == revenues[2]


@pytest.mark.parametrize(
    ("reference_price", "reference_quantity", "elasticity"),
    [
        ("0", "1", "-1"),
        ("100", "0", "-1"),
        ("100", "1", "0"),
        ("100", "1", "0.5"),
        ("NaN", "1", "-1"),
        ("100", "Infinity", "-1"),
    ],
)
def test_invalid_demand_parameters_are_rejected(
    reference_price: str, reference_quantity: str, elasticity: str
) -> None:
    with pytest.raises(ValueError):
        DemandElasticityParameters(
            reference_price=Decimal(reference_price),
            reference_quantity=Decimal(reference_quantity),
            elasticity=Decimal(elasticity),
        )


@pytest.mark.parametrize("price", ("0", "-1", "NaN", "Infinity"))
def test_invalid_current_price_is_rejected(price: str) -> None:
    with pytest.raises(ValueError, match="current_price"):
        calculate_demand_elasticity(
            Decimal(price), DemandElasticityParameters()
        )
