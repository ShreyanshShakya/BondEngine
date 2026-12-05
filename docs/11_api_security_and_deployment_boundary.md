# API Security and Deployment Boundary

**Status:** baseline application-level hardening implemented; production deployment controls remain environment-specific.

## Application-level controls

BondForge applies the following controls in its FastAPI application:

- Request correlation IDs are accepted only when they match a bounded ASCII allowlist; invalid values are replaced and never written to logs.
- Framework HTTP errors, including unknown routes and unsupported methods, use the standard error envelope. Arbitrary exception detail text is not returned to clients.
- Unexpected exceptions return sanitized messages. Full exception diagnostics remain server-side and should be protected by the deployment's log access controls.
- API responses set `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`.

## Deployment responsibilities

The application does not currently define an authentication or authorization contract. Do not expose pricing, analytics, or batch endpoints to untrusted networks until an appropriate identity and access-control layer is selected and deployed. Authentication should be enforced by a trusted gateway or a separately specified application integration; a caller-supplied request ID is only a correlation value and is not an identity credential.

A production deployment must also provide:

1. TLS termination and secure upstream transport.
2. Authentication and authorization appropriate to the consuming systems.
3. Gateway-level request/body size limits, rate limiting, connection/time limits, and concurrency controls.
4. Network restrictions for administrative and operational interfaces.
5. Secret management, least-privilege service identities, and log redaction/access controls.
6. Monitoring and alerting for elevated 4xx/5xx rates, latency, saturation, and repeated client failures.
7. A documented retention policy for request and application logs.

CORS is intentionally not enabled by default. If browser clients are introduced, configure an explicit allowlist of trusted origins and methods; do not combine wildcard origins with credentialed requests.

## Operational limitations

The response headers above are baseline browser/cache protections, not a substitute for a deployment security review. They do not provide authentication, rate limiting, request-body size enforcement, DDoS protection, or network isolation. The 10,000-item batch schema limit is an application-level item-count limit, not a byte-level HTTP body limit. Enforce byte limits at the ingress/gateway until a deployment-specific application limit is designed and tested.

OpenAPI documentation remains enabled at `/docs` and `/redoc` for the current developer-facing API. Production operators should decide whether these routes are publicly reachable or restricted at the gateway.
