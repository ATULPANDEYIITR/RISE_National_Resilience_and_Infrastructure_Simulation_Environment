# RISE implementation plan

## Definition of done

- [x] Establish and document the project purpose and operating boundaries.
- [x] Validate scenario identifiers, numeric limits, references, duplicate JSON keys, event windows, and dependency cycles.
- [x] Simulate deterministic cascading service disruption and gradual recovery.
- [x] Report network, sector, and asset-level service metrics.
- [x] Calculate cumulative resilience deficit and baseline-relative recovery time.
- [x] Use incremental event-window tracking and overflow-safe weighted scoring.
- [x] Add JSON/CSV exports and a documented report schema version.
- [x] Add automated Python tests for validation, model behavior, exports, recovery metrics, and determinism.
- [x] Add a deterministic synthetic scalability benchmark.
- [x] Verify Python 3.11–3.13, C++17, restricted Docker execution, and benchmark smoke tests in CI.
- [x] Keep Python runtime free of third-party dependencies.
- [x] Maintain non-root Docker execution, security guidance, Dependabot, and CI-gated release tagging.
- [x] Publish README, architecture, model assumptions, configuration, deployment, troubleshooting, CHANGELOG, and PROGRESS.
- [ ] Complete a separate local clone-based README reproduction. The execution environment cannot resolve `github.com`; the GitHub Actions fresh-checkout workflow is the substitute verification.

## M1. Scenario contract

Keep the scenario format strict and bounded. Cross-field validation remains in the runtime validator; the JSON Schema documents the structural contract.

## M2. Simulation and resilience measurement

Calculate node services in topological order, apply scheduled damage, pause recovery during active impact windows, and report daily network and sector service. Asset summaries capture baseline, minimum, mean, final, worst day, and disruption days. Recovery is measured relative to 95% of the healthy scenario baseline.

## M3. Quality and performance

Exercise boundary inputs, duplicate JSON keys, cascading effects, overlapping events, recovery, extreme finite weights, deterministic output, safe exports, and command-line behavior. Benchmark a fixed synthetic workload without relying on unstable wall-clock thresholds.

## M4. Delivery

Verify Python, native C++, Docker, and benchmark checks in CI. Keep the release workflow CI-gated and preserve existing backup and release tags.
