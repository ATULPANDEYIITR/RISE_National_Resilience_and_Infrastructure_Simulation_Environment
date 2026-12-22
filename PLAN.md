# RISE implementation plan

## Definition of done

- [x] Establish and document the project purpose and operating boundaries.
- [x] Provide a validated scenario format for infrastructure nodes, dependencies, and disruption events.
- [x] Reject malformed input, invalid references, duplicate identifiers, impossible event windows, duplicate JSON keys, and dependency cycles.
- [x] Bound scenario file reads and validate numeric inputs, including extreme finite values.
- [x] Simulate local capacity loss, cascading dependency effects, overlapping disruption windows, and gradual recovery deterministically.
- [x] Use incremental event-window tracking instead of rescanning all event impacts on every day.
- [x] Produce daily network and sector metrics with JSON and CSV export.
- [x] Add 27 unit, validation, export, edge-case, and command-line tests.
- [x] Keep the Python runtime free of third-party dependencies.
- [x] Provide an optional C++17 weighted-metric reference kernel with overflow-safe weights and native self-tests.
- [x] Add CI for Python 3.11–3.13, the C++17 build, and the container image/runtime.
- [x] Provide a non-root container and restricted Docker Compose profile.
- [x] Add security reporting guidance and weekly Dependabot monitoring for GitHub Actions and the Docker base image.
- [x] Document setup, scenario configuration, calculation rules, limitations, container execution, and troubleshooting.
- [x] Verify a clean GitHub Actions checkout with compilation, tests, sample scenario validation and simulation, native build, container build, and restricted container smoke test.
- [x] Merge the three Dependabot upgrades after their full CI matrices passed: Docker Python 3.15-slim, checkout v7, and setup-python v7.
- [x] Configure CI-gated creation of the original-state backup tag and the versioned GitHub release.
- [ ] Run a separate local `git clone`-based README-only smoke test. The local execution environment cannot resolve `github.com`; the clean GitHub Actions checkout provides fresh-checkout verification instead.
- [ ] Verify the `backup-before-agent` tag and `v1.1.0` GitHub release after the release commit's CI run completes.

## Prioritized milestones

### M1. Scenario contract and model

Define nodes, dependencies, events, validation constraints, and explicit modeling assumptions. Preserve a standard-library-only runtime.

### M2. Simulation engine

Implement topological dependency evaluation, one-time event damage, incremental active-event tracking, gradual recovery, overflow-safe weighted system resilience, and sector-level reporting.

### M3. Quality and exports

Cover input boundaries, duplicate JSON keys, cascading outages, overlapping event windows, recovery, extreme numeric values, deterministic output, JSON/CSV writing, and CLI behavior with automated tests.

### M4. Delivery and maintainability

Document usage and model limits, add native C++ metric checks, secure container execution, Python/native/container CI, security guidance, dependency updates, and CI-gated release tagging.

## Release process

A commit whose message starts with `release:` triggers the CI workflow. Only after all CI jobs pass does the Release tags workflow create the `backup-before-agent` tag at the original commit, create the version tag from CMake's project version, and publish the GitHub release. It never force-pushes or moves an existing tag; an unexpected existing tag causes the job to fail safely.
