# Container Deployment

This is a minimal container runtime for the BondForge FastAPI service. It is intended for local integration and controlled environments; it is not a complete public-production deployment.

## Build and start

Requirements: Docker Engine with the Compose plugin.

```bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 bondforge-api
```

The service is published on loopback only:

```bash
curl --fail http://127.0.0.1:8000/health
```

Expected response shape:

```json
{"status":"healthy","version":"0.1.0"}
```

The container health check polls the same process health endpoint. Stop the service with:

```bash
docker compose down
```

## Image/runtime properties

- Python 3.12 slim base image.
- Installs the package with the `api` extra only; QuantLib and development dependencies are excluded.
- Runs as UID/GID 10001 rather than root.
- Uses a read-only root filesystem, a small `/tmp` tmpfs, drops Linux capabilities, and enables `no-new-privileges`.
- Exposes port 8000 inside the container; Compose binds it to `127.0.0.1` on the host.
- Starts one Uvicorn worker. Calendar and curve registries are in-memory and process-local; multiple workers would create independent registry state.
- Bootstraps a weekend-only `CUSTOM` calendar by default so the standard local Docker request can execute without custom startup code.

## Production boundary

Do not change the Compose bind address to `0.0.0.0` or expose this container directly to an untrusted network. Before remote access, deploy a trusted ingress/reverse proxy that provides TLS, authentication/authorization, request-body byte limits, rate limiting, connection/time limits, and network policy. Review the operational controls in [API Security and Deployment Boundary](11_api_security_and_deployment_boundary.md).

The current API creates an empty in-memory curve registry at process startup and has no public curve-management/persistence endpoint. Container restart loses any runtime state held in memory. This image therefore validates the API runtime/deployment shape; it does not by itself provide durable market-data ingestion or a production curve lifecycle.

## Calendar bootstrap

The Compose service sets `BONDFORGE_WEEKEND_ONLY_CALENDARS` to `CUSTOM` by default. Override it with a comma-separated list of weekend-only calendar codes (`US`, `UK`, `TARGET`, `CUSTOM`) when starting Compose:

```bash
BONDFORGE_WEEKEND_ONLY_CALENDARS="CUSTOM" docker compose up --build -d
```

To load the bundled, source-attributed market datasets, set the separate `BONDFORGE_OFFICIAL_CALENDARS` variable:

```bash
BONDFORGE_WEEKEND_ONLY_CALENDARS="CUSTOM" BONDFORGE_OFFICIAL_CALENDARS="US,UK,TARGET" docker compose up --build -d
```

The official dataset definitions and coverage are deliberately specific: US is SIFMA-recommended US-dollar fixed-income full closes (2024–2027), UK is England and Wales bank holidays (2024–2028), and TARGET is only the ECB dates marked as TARGET closing days (2024–2028). These are not NYSE, all-UK-jurisdiction, or all-ECB-public-holiday calendars. Early closes are not encoded as holidays.

Do not select the same code in both environment variables. Set either variable to an empty string to disable that bootstrap. In Python, passing `calendars=[]` to `create_app()` explicitly disables both settings; explicit populated `HolidayCalendar` injection overrides them.

**Coverage boundary:** official calendars fail closed with HTTP 422 / `CALENDAR_DATA_OUT_OF_RANGE` outside their published date range. Schedule generation adjusts every coupon payment date, including dates before settlement, so the entire schedule must fit within the dataset coverage. Extend the versioned data files before pricing a schedule that crosses a boundary. These bundled snapshots require annual source review and do not update automatically.

## Configuration and observability

No application secrets or environment-specific credentials are required by the current API startup path. Do not bake credentials into the image. Route logs to the container runtime's protected logging facility and configure retention/redaction there. Monitor container health, restart count, CPU/memory, request latency, and API 4xx/5xx rates at the ingress layer.

## Image build

```bash
docker build --pull -t bondforge-api:local .
docker image inspect bondforge-api:local
```

The repository's normal Python test, lint, type-check, packaging, and QuantLib validation workflows remain separate from this container build. The final validation pass should build and run this image, verify the health endpoint and security headers, and record the image digest and base-image version.
