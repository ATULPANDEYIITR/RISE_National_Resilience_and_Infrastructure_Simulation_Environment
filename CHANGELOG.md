# Changelog

All notable RISE changes are recorded here.

## [1.5.0] - Unreleased

### Added

- Browser-based RISE operations console for scenario editing, validation, simulation, scenario comparison, resilience visualization, and JSON/CSV downloads.
- Authenticated FastAPI JSON API with scenario catalogue, validation, simulation, and comparison endpoints.
- Stateless in-memory request processing, bounded HTTP request bodies, security headers, and liveness/readiness probes.
- Pinned FastAPI/Uvicorn dependencies, non-root web container, loopback-only Compose deployment, and live HTTP integration tests.
- API and deployment documentation.

### Changed

- Docker now starts the browser application by default while retaining CLI access through an entrypoint override.
- Bumped engine and CMake project version to 1.5.0.

## [1.4.0] - Unreleased

### Added

- Configurable disruption classification threshold for Python API, `simulate`, and `compare` workflows.
- `RISE_DISRUPTION_THRESHOLD` environment configuration with CLI override.
- Explicit threshold provenance in simulation and comparison reports (simulation schema 1.2, comparison schema 1.1).
- Regression coverage for threshold validation, classification behaviour, comparison propagation, and CLI errors.

### Changed

- Bumped the engine and CMake project version to 1.4.0.
- Updated the security support statement to track the latest stable release instead of a stale hard-coded version.

## [1.3.0] - 2026-12-22

### Added

- Controlled what-if comparison for scenarios sharing the same infrastructure network and horizon.
- Network-level resilience and deficit deltas, plus per-asset minimum-service and disruption-day changes.
- A healthy six-asset reference scenario matching the national-resilience disruption example.
- CLI comparison tests and CI verification of the baseline-versus-disruption result.

## [1.2.0] - 2026-12-22

### Added

- Asset-level baseline, minimum, mean, final, worst-day, and disruption-day service summaries.
- Baseline-relative 95% recovery tracking and cumulative resilience-deficit measurement.
- Report schema version 1.1 and stable identifier-sorted node summaries.
- Deterministic synthetic scalability benchmark and dedicated CI smoke coverage.
- Regression tests for partial healthy baselines, recovery timing, asset summaries, and deterministic reports.

## [1.1.0] - 2026-12-22

### Added

- Non-root Docker image and restricted Compose runtime.
- Container build and simulation smoke test in GitHub Actions.
- Incremental event activity tracking to avoid repeated full event scans on every simulated day.
- Duplicate JSON object key rejection and bounded streaming scenario reads.
- Overflow-safe normalized criticality weights in the Python and C++ metric implementations.
- Additional tests for overlapping event windows, duplicate JSON keys, finite numeric thresholds, and extreme finite weights.
- CLI `--version` reporting and robust rejection of unrepresentably large threshold inputs.
- Security reporting policy and weekly Dependabot monitoring for GitHub Actions and the Docker base image.
- Python 3.15-slim container base, GitHub Actions checkout v7, and setup-python v7 after full CI verification.
- CI-gated annotated backup/release tags and GitHub Release creation.

## [1.0.0] - 2026-12-22

### Added

- Deterministic infrastructure resilience simulation with nodes, sectors, dependencies, disruption events, and gradual recovery.
- Strict scenario validation, dependency-cycle detection, and bounded input size.
- Daily resilience, average service, disrupted-node, and sector-service metrics.
- JSON report and CSV export with atomic file replacement.
- Demonstration national resilience scenario and JSON Schema.
- Optional C++17 weighted resilience metric kernel with CMake/CTest self-test.
- Python unit and command-line test suite.
- GitHub Actions CI for Python 3.11–3.13 and C++17.
- Documentation for setup, assumptions, usage, configuration, architecture, deployment posture, and troubleshooting.