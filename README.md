# RISE: National Resilience and Infrastructure Simulation Environment

RISE is a deterministic, scenario-driven command-line environment for exploring how disruptions to critical infrastructure can affect dependent services and how those services recover over time. The initial implementation focuses on transparent, configurable network dependencies rather than pretending to be a detailed physical engineering model.

## What it does

- Models infrastructure assets as nodes with sector, service capacity, demand, criticality, and recovery rate.
- Models directed dependencies between assets, including partial dependencies.
- Applies scheduled disruption events and damage to selected assets.
- Calculates cascading service impacts through the dependency network.
- Models gradual recovery after the disruption period ends.
- Reports daily network resilience, average service, disrupted node counts, and sector service levels.
- Exports deterministic JSON and optional CSV results.
- Validates scenario inputs, including duplicate JSON keys, bounded file reads, references, numeric bounds, duplicate identifiers, event windows, and dependency cycles.
- Uses incremental event-window tracking and overflow-safe criticality-weighted scoring.
- Includes an optional C++17 weighted-resilience metric kernel with an overflow-safe CMake/CTest self-test.
- Provides a non-root Docker image and restricted Docker Compose execution profile.

## Scope and model limits

RISE is a planning, education, and scenario-comparison prototype. It is **not** a certified engineering, public-safety, emergency-dispatch, or investment decision system. Do not use its output as the sole basis for real-world response, evacuation, infrastructure design, or life-safety decisions.

The current model does not calculate geographic distance, hydraulic or electrical power flows, structural damage, road traffic assignment, resource-constrained repair scheduling, population exposure, financial loss, or uncertainty distributions. Dependency links are abstract service relationships. A project-specific validated model and authoritative data are required before operational use.

## Requirements

- Python 3.11 or later. The simulation and test suite use only the Python standard library.
- CMake 3.20 or later and a C++17 compiler only when building the optional native metric tool.
- Docker Engine and Docker Compose v2 only when using the container profile.

No database, API key, external service, Python package installation, or paid service is required.

## Quick start

From the repository root:

```bash
python --version
python main.py --version
python main.py validate --scenario examples/national_resilience.json
python main.py simulate --scenario examples/national_resilience.json --output results/simulation.json --csv results/daily.csv
python main.py compare --baseline examples/national_resilience_baseline.json --scenario examples/national_resilience.json --output results/comparison.json
python main.py simulate --scenario examples/national_resilience.json --disruption-threshold 0.95 --output results/simulation-95.json
```

On Windows PowerShell, the same commands work with `python` available on `PATH`.

The JSON report contains the scenario metadata, summary metrics, and one daily record for each simulated day. The CSV contains daily metrics and one column per sector.

To print the JSON report to standard output for piping or automation:

```bash
python main.py simulate --scenario examples/national_resilience.json --output -
```

When JSON is written to standard output, status messages are written to standard error so the JSON stream remains parseable.

## Scenario format

A scenario is a UTF-8 JSON object. `scenario.schema.json` describes the structural format. The runtime validator also checks cross-field rules that a JSON Schema cannot fully express, including unique identifiers, valid node references, an acyclic dependency graph, and event windows within the selected horizon.

### Infrastructure nodes

Each node defines:

- `id`: unique identifier using letters, digits, `.`, `_`, or `-`.
- `name`: readable asset name.
- `sector`: sector identifier such as `energy`, `water`, or `healthcare`.
- `capacity`: available service capacity before disruption.
- `demand`: service demand; must be greater than zero.
- `criticality`: positive weight used in the network resilience score.
- `recovery_rate`: fraction of remaining lost condition restored per recovery day, from `0` to `1`. It defaults to `0.15`.

### Dependencies

A dependency has a `provider`, `consumer`, and optional `strength` from `0` to `1`. A value of `1` is a full dependency. A value of `0` means the link has no modeled service effect. The dependency graph must be directed and acyclic so that service can be calculated in a well-defined order.

### Events and impacts

An event has a unique `id`, a `name`, `start_day`, `duration_days`, and one or more `impacts`. Each impact identifies a node and a `damage` fraction from `0` to `1`. Damage is applied once at the start of the event. Recovery is paused for an impacted node while any event affecting that node remains active. Recovery starts on the next day after its final active event ends.

Overlapping events that affect the same node compound multiplicatively. For example, two separate 20% damage impacts leave 64% of the pre-event condition before recovery (`0.8 × 0.8`).

The example file `examples/national_resilience.json` demonstrates six assets, ten dependencies, and three disruption events across a 21-day horizon.

## Calculation rules

For each node, local service is calculated as:

`local_service = min(1, capacity × condition / demand)`

For each dependency, the service multiplier is:

`dependency_multiplier = 1 - strength × (1 - provider_service)`

A consumer's service is its local service multiplied by the dependency multipliers for all of its providers. Values are bounded between zero and one.

The network resilience score is the criticality-weighted mean of node service, expressed as a percentage. Average service and sector service are unweighted means. A node is counted as disrupted when its service fraction is strictly below the configurable disruption threshold. The default is `0.999999`. Set `--disruption-threshold` on `simulate` or `compare`, or set `RISE_DISRUPTION_THRESHOLD` in the process environment. This setting changes disruption counts only; it does not change calculated service, resilience scores, or recovery calculations.

The JSON report includes a sorted `node_summary` for every asset with baseline, minimum, mean, and final service, worst-service day, and disrupted-day count. Network summary metrics include cumulative resilience deficit in percentage-point-days.

Recovery is measured against 95% of the healthy scenario baseline, not against an assumed 100% service level. The report gives the recovery target, first recovery day after the worst day, days to recovery, and a status distinguishing successful recovery, no disruption below the threshold, no measurable baseline, and failure to recover within the horizon.

Report schema versions are separate from the engine version. RISE 1.5.0 emits simulation report schema 1.2 and scenario-comparison report schema 1.1. Both report types record the disruption threshold used so results retain their classification settings.

The simulation is deterministic: the same validated scenario produces the same report. Recovery rates are simple per-day fractions, not repair-resource or engineering restoration curves.

## Scenario comparison

Use the `compare` command to compare a reference scenario with a disruption scenario on the same infrastructure network:

```bash
python main.py compare \
  --baseline examples/national_resilience_baseline.json \
  --scenario examples/national_resilience.json \
  --output results/comparison.json
```

The comparison validator requires both files to have the same simulation horizon, identical node IDs and node definitions, and identical dependency links and strengths. Scenario identifiers, descriptions, and event schedules may differ. The supplied baseline example uses the same six assets and ten dependencies as the disruption example but contains no events.

The JSON report contains the baseline and scenario summaries, network-level metric changes, and per-node minimum-service and disrupted-day deltas. Service changes are calculated as scenario minus baseline: negative values indicate reduced service. Resilience-deficit changes are calculated the same way: positive values indicate more cumulative resilience loss. Recovery-time change is populated only when both scenarios have a measurable recovery duration.

Comparison is deterministic and describes the difference between the supplied event schedules under the current model. It does not estimate probabilities or uncertainty.

## Configuration

`.env.example` lists optional environment variables. RISE does not automatically parse `.env` files; set these values in the process environment or pass explicit command-line arguments.

| Variable | Purpose | Default |
|---|---|---|
| `RISE_DEFAULT_SCENARIO` | Scenario path used when `--scenario` is omitted | Not set |
| `RISE_DISRUPTION_THRESHOLD` | Service fraction below which a node is classified as disrupted | `0.999999` |
| `RISE_OUTPUT_DIR` | Directory for the default JSON output | `results` |

Example in PowerShell:

```powershell
$env:RISE_DEFAULT_SCENARIO = "examples/national_resilience.json"
$env:RISE_DISRUPTION_THRESHOLD = "0.95"
$env:RISE_OUTPUT_DIR = "results"
python main.py validate
python main.py simulate
```

The `.env` file is ignored by Git. Never place credentials or private data in scenario files committed to this repository. The CLI option overrides the environment default. The threshold must be finite and greater than 0 and at most 1.

## Tests and native build

Run the Python validation and command-line tests:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

Build and test the optional C++17 metric tool:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
ctest --test-dir build --output-on-failure
```

The C++ executable validates the same criticality-weighted resilience formula as a small native reference kernel. The Python application remains the primary scenario simulation interface.

## Scalability benchmark

Run the deterministic synthetic workload benchmark:

```bash
python tools/benchmark_simulator.py --nodes 100 --days 365 --events 200
```

The benchmark prints workload dimensions, elapsed simulation time, and resilience summary as JSON. It has no third-party dependencies and is executed as a CI smoke test. Timing is recorded for comparison and is not used as a machine-dependent pass/fail threshold.

## Architecture

```text
main.py                         CLI entry point
rise_simulator.py               Validation, dependency ordering, simulation, and exports
examples/national_resilience.json
                                Demonstration disruption scenario
examples/national_resilience_baseline.json
                                Matching healthy reference scenario for comparisons
scenario.schema.json            JSON Schema for scenario structure
tests/test_rise_simulator.py     Unit, validation, export, and CLI tests
tools/benchmark_simulator.py      Deterministic scalability benchmark
main.cpp                         Optional C++17 weighted metric kernel
CMakeLists.txt                  Native build and CTest configuration
Dockerfile                       Non-root runtime image
compose.yaml                     Restricted local container execution
.dockerignore                    Container build-context exclusions
.github/workflows/ci.yml        Python matrix, native, and container CI
.github/workflows/release-tags.yml
                                CI-gated backup tag and GitHub release workflow
.github/dependabot.yml           Weekly action and Docker base-image updates
SECURITY.md                     Vulnerability reporting and safe data guidance
```

The Python runtime has no third-party dependencies. The simulation engine validates a scenario before running it, topologically sorts the dependency graph, applies event damage and recovery, calculates per-day service metrics, and writes outputs through temporary files followed by an atomic replacement.

## Deployment

RISE is a command-line application. It now supports reproducible container execution, but it does not expose a web service or hosted dashboard. No cloud provider, registry, account credential, or paid deployment target is configured, so there is no live URL.

### Run with Docker Compose

Create the output directory, then build and run the example scenario:

```powershell
New-Item -ItemType Directory -Force results | Out-Null
docker compose run --rm rise
```

To override disruption classification in the container, set the process environment before invoking Compose:

```powershell
$env:RISE_DISRUPTION_THRESHOLD = "0.95"
docker compose run --rm rise
```

On Linux and macOS, use `RISE_DISRUPTION_THRESHOLD=0.95 docker compose run --rm rise`.

The Compose profile mounts example scenarios read-only and writes reports to the local `results/` directory. It disables network access, uses a read-only container root filesystem, drops Linux capabilities, enables `no-new-privileges`, limits process count, and runs as an unprivileged UID/GID (10001 by default). Report files are created with private permissions.

On Linux and macOS, map the container process to your host user so the bind-mounted reports are writable and readable by your account:

```bash
RISE_UID=$(id -u) RISE_GID=$(id -g) docker compose run --rm rise
```

On Windows with Docker Desktop, the default UID/GID is generally suitable for bind-mounted NTFS paths.

To validate a different scenario stored under `examples/`:

```powershell
docker compose run --rm rise validate --scenario /scenarios/your-scenario.json
```

To run a custom simulation:

```powershell
docker compose run --rm rise simulate --scenario /scenarios/your-scenario.json --output /data/custom-report.json --csv /data/custom-daily.csv
```

### Build and run Docker directly

```bash
docker build -t rise:local .
docker run --rm --read-only --network none --cap-drop=ALL --security-opt=no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  -v "$PWD/examples:/scenarios:ro" -v "$PWD/results:/data" \
  rise:local validate --scenario /scenarios/national_resilience.json
```

The GitHub Actions workflow tests the Python application, native C++ metric kernel, and container image on repository pushes and pull requests. A hosted deployment should only be introduced with a defined user interface, data-governance requirements, and an approved hosting target.

## Troubleshooting

- **`--scenario is required`**: pass `--scenario path/to/scenario.json` or set `RISE_DEFAULT_SCENARIO`.
- **Unknown node reference**: check that each dependency provider/consumer and each event impact `node_id` exactly matches a node `id`.
- **Dependency cycle detected**: make dependencies a directed acyclic graph. A provider may feed a consumer, but a circular service dependency is rejected.
- **Cannot compare scenarios**: ensure both inputs use the same horizon, node IDs and definitions, and dependency links and strengths. Only metadata and event schedules may differ.
- **Event ends after the simulation horizon**: increase `horizon_days` or adjust the event start/duration.
- **Output cannot be written**: choose a writable output directory and ensure the JSON and CSV paths are different from each other and from the source scenario.
- **CMake or C++ build failure**: confirm CMake 3.20+ and a compiler with C++17 support are installed. The Python simulation does not require CMake.
- **Docker cannot write reports**: create the local `results/` directory before running Compose and ensure the bind-mounted directory is writable by container UID/GID 10001.
- **Docker cannot find a scenario**: mount the scenario directory and use its in-container path, such as `/scenarios/national_resilience.json`.

## Security

See [SECURITY.md](SECURITY.md) for private vulnerability-reporting guidance and safe handling of scenario data. Dependabot is configured to monitor GitHub Actions and the Docker base image.

## Project status

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [CHANGELOG.md](CHANGELOG.md) for milestones, verification records, and release history.