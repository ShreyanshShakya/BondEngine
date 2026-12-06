# Problem 1 – High-Precision Bond Pricing Engine

**Candidate Name:** Shreyansh Shakya  
**Institution & Roll Identifier:** VIT Bhopal University | [INSERT COLLEGE ROLL NUMBER]  
**GitHub Repository Link:** https://github.com/ShreyanshShakya/BondEngine  
**Target Commit Hash:** [INSERT FINAL FROZEN COMMIT SHA]

## 1. Problem Definition
Build a deterministic fixed-income engine that prices bonds while respecting market inputs, instrument terms, day-count conventions, cash-flow schedules and price elasticity of demand. Financial results must be reproducible, explainable and robust to invalid or boundary inputs.

## 2. Solution Approach with Use Case
An analyst submits a bond's terms, settlement date and market yield to the API. BondForge validates the request, resolves the calendar and financial conventions, generates eligible cash flows, discounts them, and returns clean price, dirty price, accrued interest and cash-flow details. Users can also solve yield from a market dirty price, request risk analytics, price against a registered discount curve when the application is provisioned with one, and submit ordered batches. Optional demand analytics accept reference price, quantity and elasticity and return theoretical implied demand and revenue.

The engine separates domain calculations from HTTP concerns. Decimal values are used at monetary boundaries; numerical pricing and analytics use floating-point calculations. QuantLib is used as an independent validation reference, not as a runtime pricing dependency.

## 3. User Interface
The primary interface is a documented REST API with interactive OpenAPI documentation at /docs. The repository includes a sample request and a one-command Docker demonstration.

## 4. System Architecture & Technical Approach
The modular Python package separates instruments, conventions, schedules, cash flows, pricing, market data, analytics and API schemas/services/routers. Curve data is currently supplied and registered by the integrator; vendor ingestion and durable market-data persistence are not implemented. FastAPI and Pydantic enforce typed request contracts. Curves support zero-rate and discount-factor representations, four implemented interpolation methods, validation, an in-memory registry and curve-based pricing. The engine implements fixed-rate and zero-coupon instruments, seven day-count conventions, business-day adjustments, stubs, ex-coupon eligibility, yield solving, duration, convexity, DV01, sensitivities and ordered batch endpoints.

For a yield-based bond, dirty price is the present value of eligible future cash flows under the supplied yield and compounding convention; clean price is derived using the engine's specified accrued-interest and rounding sequence. Demand analytics use the caller-parameterized constant-elasticity relation Q(P)=Q0(P/P0)^ε and R(P)=P×Q(P). This is a theoretical model, not empirical calibration or price optimization.

## 5. Invariants, Concurrency & Edge Conditions
Tests cover schedule ordering, convention boundaries, ex-coupon treatment, finite numerical outputs, yield-domain limits, solver convergence, batch item isolation/order, response accounting and pricing identities. Day-count validation contains 86 cases, including 39 QuantLib-mapped numeric comparisons. The PR #57 merge commit (`b56b9f745735f6f7622940b314e7faed37e78f19`) main-branch Tests workflow completed with 468 passed and 7 skipped (workflow run [47607765390](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765390)). The separate Day-count validation workflow completed with 576 package tests passed and the dedicated QuantLib day-count harness at 86/86 passed (workflow run [47607765343](https://github.com/ShreyanshShakya/BondEngine/actions/runs/47607765343)). API batch processing preserves per-item outcomes; invalid items do not suppress valid items. The API currently uses a process-local curve registry and one Uvicorn worker; shared-state multi-worker deployment is not claimed.

## 6. Empirical Benchmarks & Performance Metrics
The recorded benchmark evidence is workflow 47546591625 on commit 4f7fac943f8d3dde440f49b2ce52b5e355a441d2. It used Python 3.12.16 on Linux x86_64, an AMD EPYC 9V74 virtualized runner, four visible CPUs and 15 GiB reported memory. It completed 32 benchmark cases and four of four registry-memory measurements. In-process TestClient batch means were 8.24 ms (25 yield items), 8.52 ms (25 curve items), 114.24 ms (500 yield items), and 121.37 ms (500 curve items). At 1,000 items, means were 225.74 ms and 235.56 ms respectively. The benchmark fixtures are generated in-memory bond requests through FastAPI TestClient; no live market feed or network latency is measured. These are single-run, environment-specific measurements, not production SLOs.

## 7. Trade-Off Analysis & Scalability Limits
The implementation prioritizes explicit convention handling, numerical auditability and per-item batch isolation over distributed state complexity. At 10× workload, likely pressure points are Python request validation/serialization, CPU-bound pricing, process-local curve storage and memory use. Remediation would include profiling-driven vectorization, bounded worker queues, shared versioned curve storage, horizontal API workers behind authenticated TLS ingress, and repeatable network-level load tests. These are proposed scaling steps, not currently deployed capabilities.

## 8. AI Assistance Audit Log
Development used ChatGPT (GPT-6) and GitHub-integrated coding-agent tooling for code review, implementation planning and test generation. AI-generated financial-convention assumptions were not accepted without verification: an initial 30/360 US mapping conflated the US convention with related NASD/BondBasis variants. The issue was checked against the convention specification and QuantLib 1.44, corrected to the USA convention mapping, and guarded with boundary/reference cases. Human review and automated tests were used before merging changes.
