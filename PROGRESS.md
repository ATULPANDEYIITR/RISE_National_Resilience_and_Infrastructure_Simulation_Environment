# RISE progress log

## Current state

RISE 1.3.0 remains the latest published release. The open development pull request carries the 1.4.0 configurable-threshold work and a 1.5.0 browser-application deployment slice. The new app is layered over the existing simulation engine and retains the CLI.

## 1.5.0 application development

- Added a responsive browser console with built-in scenario selection and editable JSON input.
- Added in-browser validation, simulation, controlled scenario comparison, resilience time-series chart, sector service display, asset-level tables, and JSON/CSV downloads.
- Added FastAPI routes for health/readiness, configuration, scenario catalogue/retrieval, validation, simulation, and comparison.
- Added shared bearer-token authentication, constant-time secret comparison, 10 MiB request-body bounds, restrictive security headers, and no-store responses.
- Kept scenario/report handling stateless; the web service does not persist user scenario or report data.
- Added pinned FastAPI/Uvicorn runtime dependencies and live HTTP integration tests.
- Reworked Docker/Compose for the web app, loopback-only host publishing, an internal network, resource limits, read-only rootfs, health checks, and a CLI entrypoint override.
- Added API, architecture, and deployment documentation.

Final application CI verification: [run 51912585874](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51912585874) passed on commit `c92e978fb27be974c5e72dbae3581e1993fb7c8a` on 2026-12-26:
- Python 3.11: 46 tests passed.
- Python 3.12: 46 tests passed.
- Python 3.13: 46 tests passed.
- C++17 configure/build and CTest passed.
- Container image build, non-root identity, Compose config, loopback binding, secret/threshold forwarding, readiness, authenticated scenario catalogue, and real container simulation passed.
- Deterministic benchmark (100 nodes, 365 days, 200 events) passed.

The app is a tested local/loopback deployment slice, not a multi-user public production service or certified decision-support system.

## 1.4.0 development branch

- Added `--disruption-threshold` to `simulate` and `compare`, retaining the existing Python API default.
- Added `RISE_DISRUPTION_THRESHOLD` environment configuration; explicit CLI values take precedence, and Compose forwards the setting into the container.
- Recorded the normalized threshold in simulation and comparison reports.
- Advanced the simulation report schema to 1.2 and comparison report schema to 1.1.
- Added tests for threshold-driven disruption classification, comparison propagation, CLI parsing, and invalid non-finite input.
- Corrected the security policy so it follows the latest stable release instead of a stale 1.1.x version.
- Updated CLI, environment, report, and security documentation.

Pull request CI verification: [run 51908621433](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51908621433) completed successfully on 2026-12-26. All six jobs passed:
- Python 3.11, 3.12, and 3.13: compilation, 39 unit/CLI tests per version, scenario validation, simulation, comparison, and threshold-provenance smoke checks.
- C++17: CMake configure/build and CTest.
- Container: Docker image build, non-root identity check, Compose validation, and restricted runtime simulation.
- Benchmark: 100 nodes, 365 days, and 200 events.

## Completed in 1.3.0

- Added a compare_scenarios API and a CLI compare command.
- Required the same simulation horizon, identical node IDs and full node definitions, and identical directed dependency links and strengths.
- Added network-level changes for minimum, mean, and final resilience and cumulative resilience deficit.
- Added per-node changes in minimum service and disrupted days.
- Added a healthy reference example that matches the six nodes and ten dependencies of the disruption example.
- Added tests for successful comparisons, incompatible horizons, changed node sets, changed dependency networks, CLI execution, and input overwrite protection.
- Expanded the test suite to 36 Python test methods.
- Added comparison execution and assertions to the Python CI matrix.
- Bumped the engine and CMake project version to 1.3.0.
- Updated README, CHANGELOG, PLAN, and PROGRESS.
- Published the v1.3.0 annotated tag and GitHub Release after release-commit CI passed.

## Verification

The v1.3.0 feature commit `2c0c7382acb289e2efb7d215a649f2ec08bad5ec` passed all six GitHub Actions jobs in [run 51090539642](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51090539642).

The v1.3.0 documentation update `f0b531c28d983dbb145f23da2df61f1029e055ba` passed all six jobs in [run 51090835967](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51090835967).

The v1.3.0 release commit `630bd6b83a0383099e5ffc36216765e5ce8ad83c` passed all six jobs in [run 51091108405](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51091108405):
- Python 3.11, 3.12, and 3.13 — compile, 36 tests, example validation, simulation, scenario comparison, and comparison-result assertions passed.
- C++17 configure, build, and CTest — passed.
- Restricted Docker build, Compose validation, and no-network/read-only container simulation — passed.
- Deterministic scalability benchmark — 100 nodes, 365 days, and 200 events — passed.

The comparison example reported the event scenario at 13.59 percentage points below the healthy baseline on mean resilience, with 285.30 additional percentage-point-days of resilience deficit. These are synthetic example outputs, not real-world infrastructure estimates.

The release automation [run 51091248551](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51091248551) completed successfully and published [RISE v1.3.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.3.0). The annotated tag points to release commit `630bd6b83a0383099e5ffc36216765e5ce8ad83c`.

The original-state backup tag `backup-before-agent` remains at original commit `f17ae26ae2f934355f3f8fcef77b1c714e170e3b`.

Earlier releases remain available at [v1.2.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.2.0) and [v1.1.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.1.0).

## Model boundaries

RISE remains an explanatory planning prototype. It does not simulate physical hydraulic/electrical flow, structural failure, geographic spread, road traffic assignment, repair-resource scheduling, population exposure, uncertainty distributions, or operational emergency response. Scenario comparisons are meaningful only when the shared network definition is identical.

## Constraints

- The Python runtime remains standard-library-only.
- Dependencies remain a directed acyclic graph.
- A separate local clone-based reproduction may remain blocked because the execution environment has previously been unable to resolve github.com; CI performs clean repository checkouts.

## Remaining

- A separate local clone-based README smoke test remains dependent on working GitHub network resolution in the execution environment. GitHub Actions clean-checkout and full CI workflows passed.
