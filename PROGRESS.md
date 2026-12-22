# RISE progress log

## Current state

RISE 1.3.0 adds controlled what-if scenario comparison to the 1.2.0 asset-level resilience simulator. Users can compare a healthy reference scenario with an event scenario while keeping the underlying network definition fixed.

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

## Verification

The v1.3.0 feature commit 2c0c7382acb289e2efb7d215a649f2ec08bad5ec passed all six GitHub Actions jobs in [run 51090539642](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51090539642).

The v1.3.0 documentation update f0b531c28d983dbb145f23da2df61f1029e055ba passed all six jobs in [run 51090835967](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51090835967).

Each run verified:
- Python 3.11, 3.12, and 3.13 — compile, 36 tests, example validation, simulation, scenario comparison, and comparison-result assertions passed.
- C++17 configure, build, and CTest — passed.
- Restricted Docker build, Compose validation, and no-network/read-only container simulation — passed.
- Deterministic scalability benchmark — 100 nodes, 365 days, and 200 events — passed.

The comparison example reported the event scenario at 13.59 percentage points below the healthy baseline on mean resilience, with 285.30 additional percentage-point-days of resilience deficit. These are synthetic example outputs, not real-world infrastructure estimates.

The v1.2.0 release remains available at [v1.2.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.2.0).

## Model boundaries

RISE remains an explanatory planning prototype. It does not simulate physical hydraulic/electrical flow, structural failure, geographic spread, road traffic assignment, repair-resource scheduling, population exposure, uncertainty distributions, or operational emergency response. Scenario comparisons are meaningful only when the shared network definition is identical.

## Constraints

- The Python runtime remains standard-library-only.
- Dependencies remain a directed acyclic graph.
- A separate local clone-based reproduction may remain blocked because the execution environment has previously been unable to resolve github.com; CI performs clean repository checkouts.

## Remaining

- Verify the v1.3.0 release commit and the CI-gated annotated tag/GitHub Release.
- A separate local clone-based README smoke test remains dependent on working GitHub network resolution in the execution environment.
