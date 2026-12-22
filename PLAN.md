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
- [x] Create and verify the original-state backup tag `backup-before-agent` at the original commit.
- [x] Create and verify the annotated release tag `v1.1.0` and published GitHub Release.
- [x] Verify the release commit with the complete five-job GitHub Actions CI workflow.
- [ ] Run a separate local `git clone`-based README-only smoke test. The local execution environment cannot resolve `github.com`; a clean GitHub Actions checkout provides fresh-checkout verification instead.

## Prioritized milestones

### M1. Scenario contract and model

Define nodes, dependencies, events, validation constraints, and explicit modeling assumptions. Preserve a standard-library-only runtime.

### M2. Simulation engine

Implement topological dependency evaluation, one-time event damage, incremental active-event tracking, gradual recovery, overflow-safe weighted system resilience, and sector-level reporting.

### M3. Quality and exports

Cover input boundaries, duplicate JSON keys, cascading outages, overlapping event windows, recovery, extreme numeric values, deterministic output, JSON/CSV writing, and CLI behavior with automated tests.

### M4. Delivery and maintainability

Document usage and model limits, add native C++ metric checks, secure container execution, Python/native/container CI, security guidance, dependency updates, and CI-gated release tagging.

## Release process and verified release

The release commit must use a message beginning with `release:`. CI runs first. Only after all CI jobs pass does the Release tags workflow create the original-state backup tag, the version tag from CMake's project version, and the GitHub release. The workflow does not force-push or move existing tags; unexpected tag targets fail safely.

- Backup tag: `backup-before-agent` → `f17ae26ae2f934355f3f8fcef77b1c714e170e3b`.
- Release tag: `v1.1.0` → `0076dbb758895241f222e0a8450c0245d25a0045`.
- GitHub Release: [RISE v1.1.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.1.0).
- Release CI: [run 51087199999](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51087199999), all five jobs passed.
- Tag and release workflow: [run 51087308684](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51087308684), successful.
