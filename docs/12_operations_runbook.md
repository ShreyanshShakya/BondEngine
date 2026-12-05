# Operations Runbook

**Scope:** current BondForge FastAPI container baseline. This runbook supports local and controlled-environment operation; it is not authorization to expose the service publicly.

## 1. Deployment preflight

Before starting or upgrading the service:

- Confirm the deployment host has a supported Docker Engine and Compose plugin.
- Review the exact image tag/digest and source commit being deployed. Avoid relying on a mutable tag as the only release identifier.
- Confirm host port 8000 is available and that the service is intended to remain bound to loopback.
- Confirm a trusted ingress is configured before any remote consumer can reach the API. The ingress must provide TLS, authentication/authorization, request-body byte limits, rate limiting, connection/time limits, and network restrictions.
- Confirm log access, retention, redaction, disk capacity, and alert ownership.
- Review the in-memory curve/calendar state limitation in the deployment guide. Do not schedule a restart or scale-out on the assumption that runtime registry state is durable or shared.

Do not proceed with a public-network exposure if identity/access control or gateway protections are absent.

## 2. Start, inspect, and stop

From the repository root:

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 bondforge-api
curl --fail http://127.0.0.1:8000/health
~~~

Expected health payload shape:

~~~json
{"status":"healthy","version":"0.1.0"}
~~~

Follow logs during startup and investigate repeated restarts or a container that remains unhealthy:

~~~bash
docker compose logs --follow --tail=200 bondforge-api
docker inspect --format '{{json .State}}' "$(docker compose ps -q bondforge-api)"
~~~

Stop the service with:

~~~bash
docker compose down
~~~

The Compose service uses a read-only root filesystem, a bounded temporary filesystem, dropped Linux capabilities, no-new-privileges, and a non-root process. Preserve these controls when adapting the deployment.

## 3. Health, readiness, and monitoring

- **Liveness:** GET /health confirms that the API process can answer its health request. It does not validate market-data freshness, curve availability, downstream dependencies, or business readiness.
- **Container health:** Docker's health check polls the same endpoint. Treat repeated unhealthy status as an operational incident; inspect logs and container state before restarting.
- **Ingress telemetry:** collect request count, latency distributions, 4xx/5xx rates, timeout rates, rejected requests, and authentication/authorization failures at the gateway.
- **Runtime telemetry:** monitor CPU, memory, disk, container restart count, host pressure, and log volume.
- **Alerting:** define service-specific thresholds and owners before production use. Do not infer production SLOs from the repository's non-gating microbenchmarks.
- **Logs:** retain logs in a protected runtime facility. Apply access controls, retention limits, and redaction appropriate to request and exception data. Do not enable verbose request-body logging by default.

The current health endpoint is a process-level check, not a readiness contract for a populated pricing environment.

## 4. State lifecycle and scaling constraints

The current application initializes an empty in-memory curve registry. The default Docker configuration bootstraps a weekend-only `CUSTOM` calendar through `BONDFORGE_WEEKEND_ONLY_CALENDARS`; calendar and curve registries are process-local, and there is no public curve-management or durable persistence endpoint.

The weekend-only bootstrap setting accepts comma-separated calendar codes (`US`, `UK`, `TARGET`, `CUSTOM`) and remains intended for local smoke tests. The separate `BONDFORGE_OFFICIAL_CALENDARS` setting can load bundled, bounded datasets: US SIFMA fixed-income full closes (2024–2027), UK England and Wales bank holidays (2024–2028), and TARGET ECB closing days (2024–2028). Do not select the same code in both settings. Explicit `create_app(calendars=...)` injection takes precedence over both.

Official datasets fail closed outside their coverage with `CALENDAR_DATA_OUT_OF_RANGE` (HTTP 422). Since schedule generation adjusts every coupon payment date, the entire schedule must fit within the selected dataset's coverage, including dates before settlement. Extend the source-backed dataset before pricing bonds whose issue/maturity schedule crosses the coverage boundary. The files are snapshots, not auto-updating feeds; assign an owner to review SIFMA, GOV.UK and ECB sources and version annual updates. SIFMA early closes are not encoded as holidays.

Consequences:

1. Restarting or replacing the container loses runtime state held in memory.
2. A second Uvicorn worker has a separate registry and is not a safe way to increase capacity.
3. Multiple replicas do not share curve/calendar state and may return inconsistent results if callers assume state has been loaded.
4. The current API health response does not prove that a required curve exists or is current.

Keep one worker and one instance unless the deployment has an explicitly designed and tested state distribution/lifecycle mechanism. Before introducing persistent curves, define ownership, source/version metadata, effective timestamps, validation, atomic publication, rollback, and recovery procedures.

## 5. Incident triage

### Health check fails or container restarts

1. Inspect docker compose ps and the container state.
2. Review recent logs for startup/import/configuration errors.
3. Confirm host resources and port availability.
4. Verify the deployed image tag/digest and source commit.
5. Roll back to the last known-good image if the new release caused the failure; preserve logs and the failed image identity for investigation.

### Elevated API 5xx or latency

1. Separate ingress/gateway failures from application responses using gateway status and latency telemetry.
2. Correlate requests using the response/request ID; do not treat that identifier as authentication.
3. Inspect exception logs under restricted access and check CPU/memory saturation.
4. Reduce or stop incoming traffic at the gateway if the service is unstable.
5. Record representative request shape and timing without retaining sensitive payloads unnecessarily.

### Pricing results are unavailable or inconsistent

1. Verify which process/instance handled the request.
2. Confirm whether the required curve/calendar state was loaded into that process.
3. Check whether a restart or deployment replaced the process and cleared memory.
4. Do not mask missing state by increasing worker or replica count.
5. Escalate to the owner of market-data ingestion/state lifecycle; the current API does not provide durable curve recovery.

## 6. Release, rollback, and recovery

- Build and identify an immutable image for each release; record its digest and source commit.
- Run the repository's test, lint, type-check, packaging, reference-validation, and container smoke-test workflows before promotion.
- Deploy the candidate in a controlled environment and verify process health, ingress controls, response headers, logs, and representative pricing behavior.
- Promote only after operational checks and domain-owner acceptance.
- For rollback, redeploy the previous immutable image and verify health and representative requests.
- Treat rollback as a process-code rollback only. It does not restore in-memory curves lost during replacement, nor does the current service have a durable curve-state backup to restore.

## 7. Load and capacity testing

Run the dedicated Phase 8.7 benchmark suite during the final validation/capacity exercise and retain the raw outputs with the tested commit, Python/dependency versions, OS, CPU, memory, and command line. Interpret in-process microbenchmarks as comparative engineering evidence only.

Before setting capacity limits or production SLOs, perform environment-representative tests through the actual ingress and container runtime. Include realistic request mixes, payload sizes, concurrency, warm/cold behavior, failure/recovery, and sustained-load duration. Establish explicit latency/error/resource acceptance criteria with the service owner; do not treat a successful CI smoke test as load certification.

## 8. Related controls

- [Container Deployment](container_deployment.md)
- [API Security and Deployment Boundary](11_api_security_and_deployment_boundary.md)
- [Phase 8.7 Performance Benchmark Register](10_phase_8_7_performance_benchmarks.md)
