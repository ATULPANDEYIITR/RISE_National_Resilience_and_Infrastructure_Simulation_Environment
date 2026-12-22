# RISE progress log

## Current state

RISE 1.2.0 adds asset-level resilience reporting, baseline-relative recovery metrics, and a deterministic scalability benchmark to the released 1.1.0 simulator. The project remains a Python-first, standard-library CLI with an optional C++17 metric kernel and a restricted Docker runtime.

## Completed in 1.2.0

- Added sorted per-node baseline, minimum, mean, and final service metrics, worst-service day, and disrupted-day counts.
- Added cumulative resilience deficit in percentage-point-days.
- Added recovery target and recovery day based on 95% of the healthy scenario baseline, including explicit recovery status values.
- Fixed worst-day selection to use unrounded internal resilience scores rather than rounded display values.
- Bumped engine and CMake project version to 1.2.0 and report schema version to 1.1.
- Added tests for per-node reports, partial healthy baselines, recovery timing, cumulative deficit, and simulation determinism. The suite contains 30 test methods.
- Added a standard-library synthetic scalability benchmark with configurable node, day, and event counts.
- Added a dedicated benchmark smoke job to GitHub Actions.
- Updated README, CHANGELOG, PLAN, and PROGRESS.

## Verification

The v1.2.0 feature commit [b8d79e0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/commit/b8d79e0a65b55dcef9dc4b0b9d6807ef302756ac) passed all six GitHub Actions jobs in [run 51089271207](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51089271207):

- Python 3.11, 3.12, and 3.13 — compilation, 30 tests, sample validation, and simulation passed.
- C++17 configure, build, and CTest — passed.
- Restricted Docker build, Compose validation, and no-network/read-only container simulation — passed.
- Deterministic benchmark — 100 nodes, 365 days, 200 events — passed.

The v1.1.0 release remains available at [v1.1.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.1.0). Its original backup tag and release tag remain preserved.

## Model boundaries

RISE remains an explanatory planning prototype. It does not simulate physical hydraulic/electrical flow, structural failure, geographic spread, road traffic assignment, repair-resource scheduling, population exposure, uncertainty distributions, or operational emergency response. Metrics depend on the submitted scenario and model assumptions.

## Constraints

- The Python runtime remains standard-library-only.
- Dependencies remain a directed acyclic graph.
- A separate local clone-based reproduction may remain blocked because the execution environment has previously been unable to resolve `github.com`; CI performs clean repository checkouts.

## Remaining

- Verify the v1.2.0 release commit across all six CI jobs.
- Verify the v1.2.0 annotated tag and GitHub Release created by the CI-gated release workflow.
- A local clone-based README smoke test remains dependent on working GitHub network resolution in the execution environment.
