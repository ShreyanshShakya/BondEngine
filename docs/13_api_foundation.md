@
# BondForge API Foundation

## 1. Architecture Overview

The BondForge API foundation provides a minimal, production-ready FastAPI layer
that wraps the existing financial calculation engine. The API is designed as a
thin adapter that exposes the core financial functionality through a well-defined
HTTP interface.

### Key Design Principles

- **FastAPI is optional**: The core `bondforge` package remains importable and
  usable without installing FastAPI or Uvicorn.
- **Dependency injection**: All external dependencies (calendars, curve registry)
  are injected through the application factory.
- **Immutable configuration**: Calendar provider is immutable after construction.
- **Thread safety**: Uses existing thread-safe components (CurveRegistry with RLock).
- **Request correlation**: Every request gets a unique correlation ID.
- **Standardized errors**: All errors follow the normative API specification.

---

## 2. Installation

### Core package (no API)

```bash
pip install -e ".[dev]"
```

### With API dependencies

```bash
pip install -e ".[api,dev]"
```

The `api` extra installs `fastapi>=0.109` and `uvicorn`.

---

## 3. Application Factory

Create an application instance:

```python
from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.market_data.registry import CurveRegistry

app = create_app(
    calendars=[standard_calendar("CUSTOM")],
    curve_registry=CurveRegistry(),  # optional
)
```

### Parameters

- `calendars`: Optional iterable of `HolidayCalendar` instances.
  If provided, they are registered in the calendar provider.
- `curve_registry`: Optional `CurveRegistry` instance.
  If not provided, a fresh in-memory registry is created.

### Returns

A configured `FastAPI` application instance with:

- Health router registered at `/health`
- Request ID middleware
- Standardized exception handlers
- OpenAPI documentation at `/docs` and `/redoc`

### Module-level instance

An optional module-level `app` instance is available for Uvicorn:

```python
# In your main.py
from bondforge.api.app import app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

This instance uses safe defaults and is only available when API dependencies
are installed. If FastAPI is not installed, `app` is `None`.

---

## 4. Health Endpoint

### `GET /health`

Returns the service health status.

**Response (HTTP 200):**

```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

- `status`: Always `"healthy"` in Phase 5A
- `version`: Package version from `bondforge.__version__`

The endpoint is lightweight and does not perform any financial calculations
or external dependency checks.

---

## 5. Dependency Injection

### Calendar Provider

The `CalendarProvider` manages immutable calendar registrations.

```python
from bondforge.calendars import standard_calendar
from bondforge.api.dependencies import CalendarProvider
from bondforge.enums import CalendarCode

provider = CalendarProvider([standard_calendar("CUSTOM")])

# Lookup by calendar code
calendar = provider.get(CalendarCode.CUSTOM)
```

#### Properties

- **Immutable after construction**: No runtime registration or removal.
- **Duplicate rejection**: Raises `ValueError` for duplicate calendar codes.
- **Type safety**: Only accepts `HolidayCalendar` instances.
- **Explicit lookup**: Raises `CalendarNotFoundError` (HTTP 404) for missing calendars.
- **No fallback**: Never constructs a weekend-only calendar implicitly.

#### FastAPI Dependency

```python
from fastapi import Depends
from bondforge.api.dependencies import get_calendar_provider

@app.get("/my-endpoint")
def my_endpoint(provider: CalendarProvider = Depends(get_calendar_provider)):
    ...
```

### Curve Registry

The `CurveRegistry` is injected or created fresh per application instance.

```python
from bondforge.market_data.registry import CurveRegistry
from bondforge.api.dependencies import get_curve_registry

@app.get("/curves")
def list_curves(registry: CurveRegistry = Depends(get_curve_registry)):
    return registry.list_curves()
```

#### Properties

- **Thread-safe**: Uses `threading.RLock` internally.
- **No shared state**: Each application instance gets its own registry.
- **No persistence**: In-memory only; persistence is out of scope.

---

## 6. Request ID Middleware

Every request receives a correlation ID for tracing and debugging.

### Header

Canonical header name: `X-Request-ID`

### Validation Policy

Incoming request IDs must match:

```regex
^[a-zA-Z0-9_-]{1,64}$
```

| Incoming Value | Behavior |
|---|---|
| Valid ID | Preserved |
| Missing | Generated UUID4 |
| Invalid characters | Generated UUID4 |
| Empty | Generated UUID4 |
| >64 characters | Generated UUID4 |

Invalid IDs never cause the financial request to fail. A warning is logged
with the rejection reason and the generated replacement ID.

### Response Header

The request ID is always returned in the `X-Request-ID` response header.

### Error Responses

All standardized error responses include the same `request_id` in the
response body and the `X-Request-ID` header.

---

## 7. Error Handling

All error responses follow the normative API specification:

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
    "request_id": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

### Error Codes

| Code | HTTP Status | Description |
|---|---:|---|
| `VALIDATION_ERROR` | 400 | Request validation failed |
| `BAD_REQUEST` | 400 | General bad request |
| `UNSUPPORTED_CURRENCY` | 400 | Currency not in registry |
| `NOT_FOUND` | 404 | Resource not found |
| `CALENDAR_NOT_FOUND` | 404 | Calendar code not registered |
| `CURVE_NOT_FOUND` | 404 | Curve not in registry |
| `CURVE_VALIDATION_ERROR` | 400 | Curve validation failed |
| `EXTRAPOLATION_ERROR` | 422 | Curve extrapolation rejected |
| `CONFLICT` | 409 | Resource conflict |
| `INTERNAL_ERROR` | 500 | Unexpected server error |
| `CONFIGURATION_ERROR` | 500 | Internal configuration error |
| `CALCULATION_ERROR` | 500 | Financial calculation failed |
| `SERVICE_UNAVAILABLE` | 503 | Service temporarily unavailable |

### Domain Exception Mappings

| Exception | HTTP Status | Error Code |
|---|---:|---|
| `BondValidationError` | 400 | `VALIDATION_ERROR` |
| `UnsupportedCurrencyError` | 400 | `UNSUPPORTED_CURRENCY` |
| `CurveNotFoundError` | 404 | `CURVE_NOT_FOUND` |
| `CurveValidationError` | 400 | `CURVE_VALIDATION_ERROR` |
| `ExtrapolationError` | 422 | `EXTRAPOLATION_ERROR` |
| `CalculationError` | 500 | `CALCULATION_ERROR` |
| `ConfigurationError` | 500 | `CONFIGURATION_ERROR` |
| Other `BondForgeError` | 500 | `INTERNAL_ERROR` |

### Validation Errors

FastAPI `RequestValidationError` is transformed into structured format:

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
    "request_id": "..."
  }
}
```

Field paths are dot-separated (e.g., `("body", "bond", "coupon_rate")` → `bond.coupon_rate`).

### Non-Validation Errors

Errors with structured context include a `details.context` object.
Errors without additional context use `"details": null`.

```json
{
  "error": {
    "code": "CURVE_NOT_FOUND",
    "message": "Curve not found",
    "details": null,
    "request_id": "..."
  }
}
```

### Unexpected Errors

Unexpected exceptions return HTTP 500 with `INTERNAL_ERROR`.
Internal details and stack traces are never exposed to clients.
Full traceback is logged server-side with the request ID.

---

## 7. Calendar Provider

The `CalendarProvider` is an immutable, thread-safe registry of calendars.

### Usage

```python
from bondforge.calendars import standard_calendar
from bondforge.api.dependencies import CalendarProvider
from bondforge.enums import CalendarCode

provider = CalendarProvider([standard_calendar("CUSTOM")])

# Valid lookup
calendar = provider.get(CalendarCode.CUSTOM)

# Missing calendar
provider.get(CalendarCode.US)  # Raises CalendarNotFoundError
```

### Properties

- **Immutable**: No runtime registration/removal.
- **Thread-safe**: No locks needed after construction.
- **Explicit**: Never falls back to weekend-only calendars.
- **Validated**: Rejects invalid objects and duplicate codes.

### FastAPI Dependency

```python
from fastapi import Depends
from bondforge.api.dependencies import get_calendar_provider

@app.get("/my-endpoint")
def my_endpoint(provider = Depends(get_calendar_provider)):
    calendar = provider.get(CalendarCode.US)
    ...
```

---

## 8. Curve Registry

The `CurveRegistry` is provided by the core engine and is already thread-safe
using `threading.RLock`.

### Dependency

```python
from bondforge.market_data.registry import CurveRegistry
from bondforge.api.dependencies import get_curve_registry

@app.get("/curves")
def list_curves(registry = Depends(get_curve_registry)):
    return registry.list_curves()
```

### Properties

- **Thread-safe**: Uses `RLock` internally.
- **No shared state**: Each app instance gets its own registry.
- **In-memory**: No persistence.

---

## 8. OpenAPI Configuration

The FastAPI application is configured with:

- **Title**: `BondForge API`
- **Description**: `Fixed-income bond pricing, yield solving, financial analytics, and market-data API.`
- **Version**: From `bondforge.__version__` (currently `0.1.0`)
- **Tags**: `Health`, `Pricing`, `Yield`, `Analytics`, `Curves`
- **Contact/License**: From project metadata

Only the `Health` router is registered in Phase 5A. Other tags are reserved.

---

## 9. Health Endpoint

### `GET /health`

Returns service health status.

```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

- **HTTP 200** on success
- Version from `bondforge.__version__`
- Lightweight, no external dependency checks

---

## 9. Logging

Uses Python standard `logging` module.

### Features

- Request IDs included in diagnostic log records
- Invalid request IDs logged at `WARNING` level
- Unexpected exceptions logged with full traceback
- No financial request payloads logged
- No global logging configuration on package import

### Example Warning

```
WARNING - Invalid X-Request-ID header: invalid characters. Generated replacement request ID: 550e8400-e29b-41d4-a716-446655440000
```

---

## 10. OpenAPI Configuration

The API documents all endpoints via OpenAPI 3.0.

### Tags

| Tag | Description |
|---|---|
| `Health` | Health check endpoints |
| `Pricing` | Bond pricing endpoints |
| `Yield` | Yield solving endpoints |
| `Analytics` | Financial analytics endpoints |
| `Curves` | Yield curve management endpoints |

Only `Health` is active in Phase 5A.

### Documentation URLs

- Swagger UI: `/docs`
- ReDoc: `/redoc`

---

## 10. Synchronous Execution Strategy

The core financial engine exposes synchronous functions.

### Current Policy

- **Synchronous endpoints**: Use normal synchronous FastAPI path operations.
  FastAPI executes them in its worker thread pool.

```python
@router.post("/pricing/yield")
def calculate_price(request: PricingRequest):
    # Synchronous financial calculation
    result = price_bond(...)
    return result
```

### Future Async Endpoints

If an endpoint must be `async def` but invokes synchronous calculations:

```python
from starlette.concurrency import run_in_threadpool

@router.post("/async/pricing")
async def async_calculate_price(request: PricingRequest):
    result = await run_in_threadpool(price_bond, ...)
    return result
```

### Guidelines

- Do not convert core financial functions to async.
- Do not run expensive sync calculations directly on the event loop.
- Use `run_in_threadpool` for offloading when `async def` is required.

---

## 11. Core Package Import Isolation

FastAPI is an optional dependency.

### Without API Dependencies

```bash
pip install -e ".[dev]"
python -c "import bondforge; print(bondforge.__version__)"
# Works without FastAPI
```

### With API Dependencies

```bash
pip install -e ".[api,dev]"
```

### Isolation Rules

- `src/bondforge/__init__.py` does not import `bondforge.api`
- Core financial modules do not import FastAPI
- API modules are only imported when explicitly requested

### Test Verification

```bash
# In environment without FastAPI
python -c "import bondforge; print(bondforge.__version__)"
# Must succeed
```

---

## 12. Deferred Features

The following are explicitly **not** implemented in Phase 5A:

- CORS configuration
- Rate limiting
- Authentication/Authorization
- Database persistence
- External market-data integrations
- Pricing endpoints (`/pricing/*`)
- Yield-solving endpoints (`/yield/*`)
- Analytics endpoints (`/analytics/*`)
- Curve-management endpoints (`/curves/*`)
- Batch processing endpoints
- Dashboard
- Docker deployment

These will be implemented in subsequent phases.

---

## 13. Minimal Application Example

```python
from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar
from bondforge.market_data.registry import CurveRegistry

# Create app with custom calendars and curve registry
app = create_app(
    calendars=[standard_calendar("CUSTOM")],
    curve_registry=CurveRegistry(),
)

# For Uvicorn
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### With Explicit Dependencies

```python
from bondforge.api.app import create_app
from bondforge.calendars import standard_calendar, HolidayCalendar
from bondforge.market_data.registry import CurveRegistry
from bondforge.enums import CalendarCode

# Custom calendar with holidays
us_calendar = HolidayCalendar(
    code=CalendarCode.US,
    name="United States",
    weekend_days=(5, 6),
    holidays=["2025-01-01", "2025-12-25"]
)

app = create_app(
    calendars=[us_calendar],
    curve_registry=CurveRegistry(),
)
```

---

*Documentation for Phase 5A API Foundation. Subsequent phases will extend this document.*

