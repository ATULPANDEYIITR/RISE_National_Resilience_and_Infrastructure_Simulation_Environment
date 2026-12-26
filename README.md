# RISE: National Resilience and Infrastructure Simulation Environment

RISE is a deterministic infrastructure resilience simulator with a command-line interface and a browser-based operations console. It supports scenario validation, cascading disruption analysis, recovery modelling, and controlled scenario comparison. Its multi-user application layer adds named accounts, role-based permissions, and PostgreSQL-backed investigation case management. The underlying model remains an explainable planning prototype rather than a detailed physical engineering model.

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
- Provides a responsive browser console and authenticated FastAPI JSON API.
- Supports named-user authentication with Argon2id password hashes, short-lived signed access tokens, account lockout, and forced first-login password changes.
- Implements role-based access control with administrator, case manager, investigator, analyst, and viewer roles.
- Stores investigation cases, assignments, case notes, user roles, and audit events in PostgreSQL.
- Supports case search, filters, pagination, status/priority/classification, optimistic concurrency, assignment, and append-only notes.
- Provides a non-root Docker image, PostgreSQL 19, persistent database volume, migrations, and restricted Docker Compose execution profile.

## Scope and model limits

RISE is a planning, education, and scenario-comparison prototype. It is **not** a certified engineering, public-safety, emergency-dispatch, or investment decision system. Do not use its output as the sole basis for real-world response, evacuation, infrastructure design, or life-safety decisions.

The current model does not calculate geographic distance, hydraulic or electrical power flows, structural damage, road traffic assignment, resource-constrained repair scheduling, population exposure, financial loss, or uncertainty distributions. Dependency links are abstract service relationships. A project-specific validated model and authoritative data are required before operational use.

## Requirements

- Python 3.11 or later.
- PostgreSQL 19 for the browser application, named-user authentication, and investigation case persistence.
- The Python command-line simulation engine remains standard-library-only.
- Install requirements.txt for the FastAPI application, SQLAlchemy, PostgreSQL driver, Alembic migrations, password hashing, and JWT support.
- CMake 3.20 or later and a C++17 compiler only when building the optional native metric tool.
- Docker Engine and Docker Compose v2 for the recommended local deployment.

The CLI simulation does not require PostgreSQL. The browser application requires PostgreSQL and the packages listed in requirements.txt.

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

## Browser application quick start

Copy .env.example to .env, then generate unique URL-safe database and signing secrets. In PowerShell:

~~~powershell
Copy-Item .env.example .env
$env:POSTGRES_ADMIN_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:RISE_JWT_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
Add-Content .env "POSTGRES_ADMIN_PASSWORD=$env:POSTGRES_ADMIN_PASSWORD"
Add-Content .env "POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD"
Add-Content .env "RISE_JWT_SECRET=$env:RISE_JWT_SECRET"
~~~

In Bash, use the same Python secrets generator and add all three independent values to your untracked .env. POSTGRES_ADMIN_PASSWORD is only for PostgreSQL bootstrap; the RISE API connects with the restricted rise_app database role using POSTGRES_PASSWORD.

Start PostgreSQL and the application:

~~~bash
docker compose up --build -d
docker compose ps
~~~

Create the first administrator account. The command prompts for the password twice and does not accept it as a command-line argument:

~~~bash
docker compose exec rise python -m rise_api.cli create-admin --username admin --email admin@example.org --full-name "RISE Administrator"
~~~

Open http://127.0.0.1:8000 and sign in with the administrator account. Create named users from User administration. Newly provisioned accounts receive a temporary password displayed once and must change it before accessing the application.

The initial roles are Administrator, Case manager, Investigator, Analyst, and Viewer. Only administrators can provision accounts or change role membership. Case managers can manage cases and assignments. Investigators can work on assigned internal and restricted cases. Analysts and viewers have narrower assigned-case read access.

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

Report schema versions are separate from the engine version. RISE 1.6.0 emits simulation report schema 1.2 and scenario-comparison report schema 1.1. Both report types record the disruption threshold used so results retain their classification settings.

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
| DATABASE_URL | PostgreSQL connection used by the web application and Alembic | Compose-managed |
| RISE_JWT_SECRET | JWT signing key; use at least 32 random bytes | Required for web app |
| POSTGRES_PASSWORD | PostgreSQL application database password | Required by Compose |
| RISE_ACCESS_TOKEN_MINUTES | Access token lifetime | 15 |
| RISE_LOGIN_MAX_FAILURES | Failed logins before temporary account lockout | 5 |
| RISE_LOGIN_LOCKOUT_MINUTES | Account lockout duration | 15 |
| RISE_ALLOWED_HOSTS | Hostnames accepted by the API | localhost,127.0.0.1 |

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
rise_api/                        Named-user API, identity, RBAC, and case services
migrations/                      Alembic PostgreSQL schema and role seed
alembic.ini                      Migration configuration
app.py                           ASGI application entry point
tests/test_rise_simulator.py     Unit, validation, export, and CLI tests
tests/test_web_app.py            PostgreSQL-backed auth and case integration tests
docs/IDENTITY_AND_CASES.md       Roles, case access, notes, and audit behaviour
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
DEPLOYMENT.md                    PostgreSQL and browser application deployment
docs/API.md                      Authentication, user, case, audit, and simulator endpoints
docs/ARCHITECTURE.md             Application and database architecture
```

The simulation engine and CLI use the Python standard library. The browser API uses FastAPI and SQLAlchemy, with PostgreSQL accessed through psycopg. Alembic owns database schema changes; apply migrations with alembic upgrade head before starting a directly hosted API process. The API validates a scenario before running the same simulation engine used by the CLI.

## Deployment

RISE's browser application is deployed with PostgreSQL 19 through Docker Compose. The service is published only on host loopback by default. Compose starts the database, waits for its health check, runs the Alembic migration, then starts the FastAPI application. The PostgreSQL data volume is persistent. The database container uses a bootstrap superuser only during initialization to create the separate, restricted rise_app role and rise_cases database. The RISE API never connects as the PostgreSQL bootstrap superuser.

### Configure secrets

Copy .env.example to .env. Generate independent URL-safe secrets:

~~~powershell
$env:POSTGRES_ADMIN_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:RISE_JWT_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
Add-Content .env "POSTGRES_ADMIN_PASSWORD=$env:POSTGRES_ADMIN_PASSWORD"
Add-Content .env "POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD"
Add-Content .env "RISE_JWT_SECRET=$env:RISE_JWT_SECRET"
~~~

Do not commit .env. Do not use production credentials in test or development environments.

### Start and bootstrap

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs -f rise
docker compose exec rise python -m rise_api.cli create-admin --username admin --email admin@example.org --full-name "RISE Administrator"
~~~

The bootstrap command prompts for a password; it does not print or store it as a command-line argument. Open http://127.0.0.1:8000 and sign in. Provision subsequent named users through User administration.

### Local API development

Use PostgreSQL 19 and set DATABASE_URL, RISE_JWT_SECRET, and RISE_ALLOWED_HOSTS in your shell. Install dependencies and migrate:

~~~bash
python -m venv .venv
python -m pip install -r requirements.txt
alembic upgrade head
python -m rise_api.cli create-admin --username admin --email admin@example.org --full-name "RISE Administrator"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
~~~

For production, run behind a TLS-terminating reverse proxy, use a secret manager, restrict network access, configure PostgreSQL backups and restore testing, and run migrations as a controlled deployment step. The bundled Compose configuration is a single-instance local deployment, not a multi-region or high-availability architecture.

See DEPLOYMENT.md and docs/IDENTITY_AND_CASES.md for operational details.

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