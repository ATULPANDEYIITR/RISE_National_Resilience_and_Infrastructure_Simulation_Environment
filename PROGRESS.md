# RISE progress log

## Current state

RISE 1.2.0 has been implemented, tested, tagged, and published. It adds asset-level resilience reporting, baseline-relative recovery metrics, cumulative resilience deficit, and a deterministic scalability benchmark to the Python-first simulator.

## Completed in 1.2.0

- Added sorted per-node baseline, minimum, mean, and final service metrics, worst-service day, and disrupted-day counts.
- Added cumulative resilience deficit in percentage-point-days.
- Added recovery target and recovery day based on 95% of the healthy scenario baseline, including explicit recovery status values.
- Corrected worst-day selection to use unrounded internal resilience scores instead of rounded display values.
- Bumped engine and CMake project version to 1.2.0 and report schema version to 1.1.
- Added 30 Python unit and CLI test methods covering validation, model behavior, exports, partial healthy baselines, recovery timing, cumulative deficit, and determinism.
- Added a standard-library synthetic scalability benchmark with configurable node, day, and event counts.
- Added a dedicated benchmark smoke job to GitHub Actions.
- Kept the Python runtime standard-library-only and the container restricted/non-root.
- Preserved the backup-before-agent tag and published the v1.2.0 release.

## Verification

The v1.2.0 feature commit passed all six GitHub Actions jobs in [run 51089271207](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51089271207).

The v1.2.0 release commit 65ed449eb053ad423d3497c5e1005602871a2508 passed all six jobs in [run 51089585003](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51089585003):

- Python 3.11, 3.12, and 3.13 — compile, 30 tests, sample validation, and simulation passed.
- C++17 configure, build, and CTest — passed.
- Restricted Docker build, Compose validation, and no-network/read-only container simulation — passed.
- Deterministic scalability benchmark — 100 nodes, 365 days, and 200 events — passed.

The release automation [run 51089739540](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/actions/runs/51089739540) completed successfully.

Verified version tag:
- v1.2.0 points to 65ed449eb053ad423d3497c5e1005602871a2508.
- Published release: [RISE v1.2.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.2.0).

Verified original-state backup:
- backup-before-agent still points to original commit f17ae26ae2f934355f3f8fcef77b1c714e170e3b.

The previous v1.1.0 release remains available at [v1.1.0](https://github.com/ATULPANDEYIITR/RISE_National_Resilience_and_Infrastructure_Simulation_Environment/releases/tag/v1.1.0).

## Model boundaries

RISE remains an explanatory planning prototype. It does not simulate physical hydraulic/electrical flow, structural failure, geographic spread, road traffic assignment, repair-resource scheduling, population exposure, uncertainty distributions, or operational emergency response. Metrics depend on the submitted scenario and model assumptions.

## Constraints

- The Python runtime remains standard-library-only.
- Dependencies remain a directed acyclic graph.
- A separate local clone-based reproduction may remain blocked because the execution environment has previously been unable to resolve github.com; CI performs clean repository checkouts.

## Remaining

- A separate local clone-based README smoke test remains dependent on working GitHub network resolution in the execution environment. GitHub Actions clean-checkout and full CI workflows passed.
