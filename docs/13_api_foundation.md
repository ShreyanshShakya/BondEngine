# BondForge API Foundation and Pricing Integration

## 1. Scope and architecture

Phase 5A established the FastAPI application, dependency-injection, request
correlation, health, and standardized error-handling foundation. Phase 5B adds
the first financial endpoint, yield-based single-bond pricing, as a thin adapter
around the existing synchronous BondForge pricing engine. Yield solving,
analytics, curve-management, batch, authentication, persistence, and
market-data endpoints remain deferred.

FastAPI and Uvicorn are optional dependencies. Importing `bondforge` and using
the core financial modules does not require either package. Importing
`bondforge.api` modules requires the API extra.

The API layer owns HTTP concerns only: application construction, dependency
injection, request correlation, health reporting, and standardized exception
responses. Financial calculations and domain validation remain in the core
engine.

## 2. Installation

Core package:

```bash
pip install -e ".[dev]"
```

API development:

```bash
pip install -e ".[api,dev]"
```

## 3. Application factory

```python
from bondforge.api.app import create_app
from bondforge.calendars import official_calendar, standard_calendar
from bondforge.market_data import CurveRegistry

app = create_app(
    calendars=[standard_calendar("CUSTOM")],
    curve_registry=CurveRegistry(),
)
```

Both arguments are optional. When omitted, the application creates a new
in-memory `CurveRegistry`, bootstraps weekend-only calendars from
`BONDFORGE_WEEKEND_ONLY_CALENDARS` (default: `CUSTOM`), and optionally loads
bundled market datasets named by `BONDFORGE_OFFICIAL_CALENDARS` (default: empty).
Both settings accept comma-separated calendar codes. Explicit `calendars`
injection, including `calendars=[]`, takes precedence over both settings.

The official datasets are bounded and source-attributed: US SIFMA fixed-income
full closes (2026–2027), UK England and Wales bank holidays (2026–2028), and
TARGET dates explicitly marked as closing days by the ECB (2026–2028). A date
outside a dataset's coverage returns `CALENDAR_DATA_OUT_OF_RANGE` (HTTP 422).
The caller must ensure every adjusted payment date is within the selected
dataset's coverage. Weekend-only bootstrap remains unsuitable for production.

The module also exposes a default `app` instance for Uvicorn:

```bash
uvicorn bondforge.api.app:app --host 127.0.0.1 --port 8000
```

Importing `bondforge.api.app` without the API extra raises the normal
`ModuleNotFoundError` for the missing optional dependency. This does not affect
imports of the core `bondforge` package.

## 4. Implemented endpoints

### `GET /health`

Returns HTTP 200 with the package version:

```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

The endpoint is a process-level liveness response. It does not perform financial
calculations or external dependency checks.

### `POST /v1/pricing`

Calculates a fixed-rate or zero-coupon bond price from a supplied yield. The
request schema validates finite decimal-string inputs, instrument/coupon
consistency, periodic-compounding yield domain, and ex-coupon limits. The
service resolves the caller-registered calendar and delegates all financial
calculations to `bondforge.pricing.price_bond()`.

The response uses typed `PricingResponse` and `CashFlowResponse` models.
Monetary values and year fractions are serialized as strings. Dirty price and
accrued interest are rounded by the core currency registry; clean price is
derived from those rounded values, preserving
`dirty_price = clean_price + accrued_interest`.

See [Phase 5B pricing API implementation](14_pricing_api_implementation.md)
for the request/response contract, validation rules, and milestone scope.

### `POST /v1/pricing/curve`

Calculates a fixed-rate or zero-coupon bond price using a registered discount
curve. The request contains a bond specification, settlement date, and a curve
identifier. The service resolves the registered curve from the injected
`CurveRegistry`, resolves the caller-registered calendar, and delegates all
financial calculations to `bondforge.pricing.price_bond_from_curve()`.

The response uses the shared `PricingResponse` and `CashFlowResponse` models.
Monetary values and year fractions are serialized as strings. Dirty price and
accrued interest are rounded by the core currency registry; clean price is
derived from those rounded values, preserving
`dirty_price = clean_price + accrued_interest`. The `pricing_method` field
is set to `CURVE_BASED`, and the `discount_curve_id` field echoes the
resolved curve identifier.

See [Phase 5C curve pricing API implementation](15_curve_pricing_api.md)
for the request/response contract, validation rules, and milestone scope.

### `POST /v1/yield/solve`

Solves for the yield to maturity (YTM) of a bond given its market dirty price.
The request contains a bond specification, settlement date, market dirty price,
compounding convention, and optional solver parameters (initial guess, tolerances,
max iterations). The service resolves the caller-registered calendar and delegates
all financial calculations to `bondforge.analytics.solve_yield()`.

The response uses the typed `YieldSolverResponse` model. The solved yield,
compounding, iteration count, convergence flag, final residual, and terminal
solver status are all returned. All numeric values are serialized as strings.
The four solver statuses (`CONVERGED`, `MAX_ITER`, `DOMAIN_ERROR`, `BRACKET_FAILED`)
are exposed directly. A `converged: false` result still returns the solver's best
estimate — always check the `converged` flag.

See [Phase 5D yield solver API implementation](16_yield_solver_api.md)
for the request/response contract, validation rules, and milestone scope.

### `POST /v1/analytics`

Calculates comprehensive bond analytics including yield to maturity, Macaulay
duration, modified duration, convexity, DV01, and price sensitivity under
four standard yield-shock scenarios. The request contains a bond specification,
settlement date, yield rate, and compounding convention. The service resolves
the caller-registered calendar and delegates all financial calculations to
`bondforge.analytics.calculate_analytics()`.

The response uses the typed `AnalyticsResponse` and `SensitivityResponse` models.
All numeric values are serialized as strings. The `price_sensitivity` object
contains base price, four shocked scenarios (`PARALLEL_UP_100BP`, `PARALLEL_DOWN_100BP`,
`STEEPENING`, `FLATTENING`), price changes, DV01, and convexity adjustment.

An optional `demand_elasticity` request object enables a theoretical constant-elasticity
estimate. It accepts `reference_price` (default `100`), `reference_quantity` (default `1`),
and strictly negative `elasticity` (default `-1`). When enabled, the service uses the
calculated clean bond price as the current price and returns implied quantity and revenue.
This is a mathematical scenario model, not market calibration; no optimal price is returned.
Omitting the object leaves `demand_elasticity` null.

See [Phase 5D analytics API implementation](17_analytics_api.md)
for the request/response contract, validation rules, and milestone scope.

## 5. Dependency injection

### CalendarProvider

`CalendarProvider` accepts an iterable of `HolidayCalendar` objects at
construction time. It rejects non-calendar objects and duplicate calendar
codes. Its internal mapping is wrapped in `MappingProxyType`, so registrations
cannot be mutated after construction.

A lookup for an unregistered code raises `CalendarNotFoundError`, which the
HTTP layer maps to `404 CALENDAR_NOT_FOUND`. A date outside a bounded official
dataset raises `CalendarDataRangeError`, mapped to `422 CALENDAR_DATA_OUT_OF_RANGE`.

### CurveRegistry

Each application receives its own in-memory `CurveRegistry` unless one is
injected. The registry's own synchronization remains the responsibility of the
core market-data implementation.

## 6. Request correlation

Every request receives an `X-Request-ID`.

- A supplied ID matching `^[a-zA-Z0-9_-]{1,64}$` is preserved.
- A missing or invalid ID is replaced with a UUID4.
- Missing IDs are normal and are not warning-logged.
- Invalid supplied IDs are warning-logged without logging the untrusted value.
- The selected ID is returned in the response header and included in
  standardized error bodies.

## 7. Error response contract

Errors use the following envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": {
      "field_errors": [
        {
          "field": "bond.coupon_rate",
          "message": "Input should be greater than zero"
        }
      ]
    },
    "request_id": "req_abc123"
  }
}
```

The current foundation maps implemented exceptions as follows:

| Exception | HTTP | Code |
|---|---:|---|
| FastAPI request validation | 400 | `VALIDATION_ERROR` |
| `BondValidationError` | 400 | `VALIDATION_ERROR` |
| `InvalidCurrencyError` | 400 | `INVALID_CURRENCY` |
| `UnsupportedCurrencyError` | 400 | `UNSUPPORTED_CURRENCY` |
| `CalendarNotFoundError` | 404 | `CALENDAR_NOT_FOUND` |
| `CalendarDataRangeError` | 422 | `CALENDAR_DATA_OUT_OF_RANGE` |
| `CurveNotFoundError` | 404 | `CURVE_NOT_FOUND` |
| `CurveValidationError` | 400 | `CURVE_VALIDATION_ERROR` |
| `ExtrapolationError` | 422 | `EXTRAPOLATION_ERROR` |
| Other `CurveError` | 400 | `CURVE_ERROR` |
| `CalculationError` | 500 | `CALCULATION_ERROR` |
| `ConfigurationError` | 500 | `CONFIGURATION_ERROR` |
| Unexpected `ValueError` (not classified as request validation) | 500 | `INTERNAL_ERROR` |
| Other `BondForgeError` or unexpected exception | 500 | `INTERNAL_ERROR` |

Request-field and domain constraints are validated at the Pydantic boundary. An unexpected `ValueError` from a calculation is not treated as a client error and falls through to the sanitized 500 handler. Client-facing messages for unexpected failures do not include raw exception text. Unexpected exceptions are logged server-side with the request ID; stack traces are not returned to clients. Pydantic field validation messages are retained in `details.field_errors`.

The wider error-code catalogue in `docs/06_api_schema.md` also defines codes
for future pricing, yield, and curve endpoints. Those endpoint-specific codes
are not claimed as implemented by this foundation.

## 8. Execution model

Core financial functions remain synchronous. Future synchronous FastAPI
handlers should use normal `def` path operations, which FastAPI runs in its
worker thread pool. If an `async def` handler must invoke synchronous
calculation code, it must offload that call with
`starlette.concurrency.run_in_threadpool`; it must not block the event loop.

## 9. Deferred work

The following are outside the implemented Phase 5A/5B scope:

- Curve-based pricing, yield-solving, analytics, and batch endpoints
- Authentication and authorization
- CORS policy and rate limiting
- Database persistence
- External market-data integrations
- Deployment infrastructure

## 10. Validation

Repository CI validates the core package and API separately:

- Last documented main CI baseline (Phase 5B): 312 tests passed, 5 skipped. Phase 5D PR checks are tracked separately.
- Ruff lint and format checks passed.
- Core strict Mypy and dedicated API strict Mypy passed.
- Distribution build, wheel-content inspection, and clean-install import passed.
- The day-count validation workflow separately reports 86/86 cases passed.
- These results are tied to the current main commit and are summarized in the validation register.
