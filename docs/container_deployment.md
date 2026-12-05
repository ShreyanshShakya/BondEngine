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

The Compose service sets `BONDFORGE_WEEKEND_ONLY_CALENDARS` to `CUSTOM` by default. Override it with a comma-separated list of calendar codes (`US`, `UK`, `TARGET`, `CUSTOM`) when starting Compose:

```bash
BONDFORGE_WEEKEND_ONLY_CALENDARS="CUSTOM,US" docker compose up --build -d
```

Set the variable to an empty string to disable bootstrap calendars. In Python, passing `calendars=[]` to `create_app()` also explicitly disables them; passing populated `HolidayCalendar` objects overrides the environment setting.

**Important financial limitation:** environment-created calendars contain weekend rules only and no public-holiday dates. The default `CUSTOM` calendar is suitable for local smoke tests and development, not for representing an authoritative US, UK, TARGET, or other market holiday schedule. Production integrations must inject calendars populated from an authoritative holiday source. The API intentionally does not invent or bundle incomplete holiday tables.

## Configuration and observability

No application secrets or environment-specific credentials are required by the current API startup path. Do not bake credentials into the image. Route logs to the container runtime's protected logging facility and configure retention/redaction there. Monitor container health, restart count, CPU/memory, request latency, and API 4xx/5xx rates at the ingress layer.

## Image build

```bash
docker build --pull -t bondforge-api:local .
docker image inspect bondforge-api:local
```

The repository's normal Python test, lint, type-check, packaging, and QuantLib validation workflows remain separate from this container build. The final validation pass should build and run this image, verify the health endpoint and security headers, and record the image digest and base-image version.
