# RISE implementation plan

## Definition of done

- [x] Establish and document the project purpose and operating boundaries.
- [x] Validate scenario identifiers, numeric limits, references, duplicate JSON keys, event windows, and dependency cycles.
- [x] Simulate deterministic cascading service disruption and gradual recovery.
- [x] Report network, sector, and asset-level service metrics.
- [x] Calculate cumulative resilience deficit and baseline-relative recovery time.
- [x] Compare event scenarios only when horizon, nodes, and dependency definitions match.
- [x] Report network and per-node comparison deltas with documented sign conventions.
- [x] Use incremental event-window tracking and overflow-safe weighted scoring.
- [x] Add JSON/CSV exports and report schema version 1.1.
- [x] Expose the disruption-classification threshold through the Python API, CLI, and environment configuration; record it in simulation and comparison reports.
- [x] Add 39 automated Python tests for validation, simulation, comparison, exports, recovery metrics, determinism, and configurable threshold behaviour.
- [x] Add a deterministic synthetic scalability benchmark.
- [x] Verify Python 3.11–3.13, C++17, restricted Docker execution, and benchmark smoke tests in CI.
- [x] Keep Python runtime free of third-party dependencies.
- [x] Maintain non-root Docker execution, security guidance, Dependabot, and CI-gated release tagging.
- [x] Publish README, model assumptions, configuration, deployment, troubleshooting, CHANGELOG, PLAN, and PROGRESS.
- [x] Verify all six CI jobs on the v1.3.0 feature commit.
- [x] Verify all six CI jobs on the v1.3.0 documentation update.
- [x] Verify all six CI jobs on the v1.3.0 release commit.
- [x] Create and verify the annotated v1.3.0 tag and published GitHub Release.
- [ ] Complete a separate local clone-based README reproduction. The execution environment cannot resolve github.com; GitHub Actions performs clean-checkout verification instead.

## M1. Scenario contract

Keep the scenario format strict and bounded. Cross-field validation remains in the runtime validator; the JSON Schema documents the structural contract.

## M2. Simulation and resilience measurement

Calculate node services in topological order, apply scheduled damage, pause recovery during active impact windows, and report daily network and sector service. Asset summaries capture baseline, minimum, mean, final, worst day, and disruption days. Recovery is measured relative to 95% of the healthy scenario baseline.

## M3. Controlled scenario comparison

Compare two scenarios only when horizon, node definitions, and dependency links match exactly. Report baseline/scenario summaries, network deltas, and per-node minimum-service and disruption-day differences. Positive/negative conventions are documented in the README.

## M4. Quality and delivery

Exercise boundary inputs, duplicate JSON keys, cascading effects, overlapping events, recovery, extreme finite weights, deterministic output, safe exports, comparison validation, and CLI behavior. Benchmark a fixed synthetic workload without relying on unstable wall-clock thresholds. Verify Python, native C++, Docker, and benchmark checks in CI.

## v1.5.0 application development scope

- Browser console and authenticated API layered over the existing deterministic engine.
- Built-in scenario catalogue, JSON editing, runtime validation, simulation, matched-network comparison, time-series visualization, sector/asset output, and JSON/CSV downloads.
- Stateless in-memory request processing; the web server does not persist submitted scenarios or generated reports.
- Shared operator bearer token, constant-time comparison, 10 MiB request-body bounds, restrictive security headers, and health/readiness probes.
- Docker web service defaults, loopback-only host publishing, internal network, non-root identity, read-only root filesystem, resource limits, and CLI entrypoint override.
- Live HTTP integration tests cover authentication, validation, simulation, comparison, request bounds, and container-facing endpoints.
- Final application CI run 51912585874 passed all six jobs on commit c92e978fb27be974c5e72dbae3581e1993fb7c8a: 46 Python tests on each supported CI interpreter, native C++17/CTest, the restricted browser container end-to-end test, and the deterministic benchmark.

## v1.4.0 development scope

- Engine and CMake project version: 1.4.0.
- Simulation report schema: 1.2; comparison report schema: 1.1.
- Threshold range: finite fraction greater than 0 and at most 1; default 0.999999.
- Threshold affects only the disrupted-node and disruption-day classification metrics. Service values, weighted resilience scores, and recovery calculations remain unchanged.
- Pull request CI run 51908621433 passed all six jobs, including 39 Python tests on each supported CI version, native C++ tests, restricted Docker execution, and the benchmark.

## v1.3.0 release verification

- Release commit: `630bd6b83a0383099e5ffc36216765e5ce8ad83c`.
- Annotated version tag: `v1.3.0` points to the release commit above.
- GitHub Release: [RISE v1.3.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.3.0).
- Release commit CI: [run 51091108405](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51091108405), all six jobs passed.
- Tag/release automation: [run 51091248551](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51091248551), successful.
- Original-state backup tag `backup-before-agent` remains at `f17ae26ae2f934355f3f8fcef77b1c714e170e3b`.
