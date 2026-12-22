# Changelog

All notable RISE changes are recorded here.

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