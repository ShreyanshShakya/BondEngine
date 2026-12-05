# Generalization and Anti-Hardcoding Controls

## Objective

BondForge must calculate results from supplied instrument terms, conventions, market
inputs, and model parameters. Production calculations must not select answers from
bond identifiers, fixture lookups, memorized examples, or test-specific branches.

This document records the implementation controls and the boundaries of legitimate
fixed constants. It is not a claim that every possible hardcoding defect can be ruled
out by static inspection alone.

## Runtime generalization

- Bond identifiers are descriptive identifiers; pricing is driven by validated bond
  attributes, generated cash flows, settlement date, calendar, yield, and compounding.
- Day-count and business-day behavior is selected through explicit convention values.
- Holiday dates are supplied through injected calendars; named calendar codes do not
  imply bundled official holiday tables.
- Curve pricing consumes caller-built curve nodes registered at runtime. The registry
  starts empty and does not contain sample curves or prices.
- Yield solving evaluates the pricing function for the supplied bond and market dirty
  price. It does not map known inputs to stored yields.
- Demand estimation accepts caller-supplied reference price, reference quantity, and
  elasticity. It computes quantity and revenue from the specified formula at the
  calculated clean price.

## Demand model contract

For positive clean price P, reference clean price P0, reference quantity Q0,
and strictly negative elasticity epsilon:

Q(P) = Q0 * (P / P0) ** epsilon

R(P) = P * Q(P)

The model is opt-in on POST /v1/analytics. Its documented defaults are used only
when the request includes the optional demand_elasticity object but omits one or
more of its fields. The API returns no optimal price. The model is theoretical and
is not calibrated to observed market demand.

## Legitimate constants versus hardcoded answers

Fixed values that encode a documented convention or numerical safeguard are not
lookup-based answers. Examples include supported compounding frequencies, solver
tolerances and bounds, and the four documented sensitivity shock scenarios. These
values must remain traceable to the financial specification and must not be used to
special-case individual bonds or input combinations.

Test fixtures may contain fixed bonds and expected values. They are validation
inputs only and must never be imported by production modules.

## Generalization test coverage

The demand model tests use multiple independent parameter sets, including non-par
reference prices, non-unit quantities, fractional elasticities, and prices both above
and below reference. They verify the governing formula, revenue identity, monotonic
quantity response for negative elasticity, and rejection of invalid inputs.

The API integration tests use a bond with non-round face value, non-standard coupon
rate, non-round issue/maturity dates, and non-round yield. They verify that request
parameters flow through to the response, that demand is opt-in, and that invalid
elasticity is rejected.

The broader engine validation remains responsible for pricing/curve invariants,
reference comparisons, and stress workloads. A passing test suite establishes
coverage of the tested input space; it does not prove correctness for every possible
instrument or market condition.

## Explicit limitations

- Empirical demand calibration and model selection are not implemented.
- No finite interior revenue-maximizing price is claimed for the constant-elasticity
  model.
- Official market holiday datasets remain caller-supplied.
- Curve persistence, vendor ingestion, and production market-data governance remain
  separate roadmap items.
