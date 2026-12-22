# RISE implementation plan

## Definition of done

- [x] Establish and document the project purpose and operating boundaries.
- [x] Provide a validated scenario format for infrastructure nodes, dependencies, and disruption events.
- [x] Reject malformed input, invalid references, duplicate identifiers, impossible event windows, and dependency cycles.
- [x] Simulate local capacity loss, cascading dependency effects, and gradual recovery deterministically.
- [x] Produce daily network and sector metrics with JSON and CSV export.
- [x] Add unit, validation, export, and command-line tests.
- [x] Keep the runtime free of third-party dependencies.
- [x] Provide an optional C++17 weighted-metric reference kernel and native test.
- [x] Add CI for Python versions 3.11–3.13 and the C++17 build.
- [x] Document setup, scenario configuration, calculation rules, limitations, deployment posture, and troubleshooting.
- [x] Verify a fresh GitHub Actions checkout with Python compilation, the test suite, sample scenario validation and simulation, plus the C++17 build and CTest.
- [ ] Run a separate local `git clone`-based README-only smoke test. The local execution environment cannot resolve `github.com`; the clean GitHub Actions checkout provides fresh-checkout verification instead.
- [ ] Create and push the requested backup and release tags. The available GitHub connection does not expose a Git tag/reference creation action; the original state is preserved on the `backup-before-agent` branch.

## Prioritized milestones

### M1. Scenario contract and model

Define nodes, dependencies, events, validation constraints, and explicit modeling assumptions. Preserve a standard-library-only runtime.

### M2. Simulation engine

Implement topological dependency evaluation, one-time event damage, active disruption windows, gradual recovery, weighted system resilience, and sector-level reporting.

### M3. Quality and exports

Cover input boundaries, cascading outages, recovery, deterministic output, JSON/CSV writing, and CLI behavior with automated tests.

### M4. Delivery and maintainability

Document usage and model limits, add native C++ metric checks, configure CI, and record the verified project state.
