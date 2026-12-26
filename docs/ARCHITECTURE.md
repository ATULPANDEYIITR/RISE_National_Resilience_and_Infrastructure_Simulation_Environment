# RISE application architecture

## Runtime composition

RISE keeps the deterministic simulation engine as the domain core. The CLI and web application are delivery adapters over the same validation and simulation functions.

```text
Browser
  |
  | same-origin HTTP (loopback default; terminate TLS before remote deployment)
  v
FastAPI application (app.py)
  |-- bearer-token dependency
  |-- request-body limit / response security headers
  |-- built-in scenario catalogue
  |-- validation / simulation / comparison endpoints
  |
  +--> rise_simulator.py
  |      |-- strict scenario parser
  |      |-- dependency topological ordering
  |      |-- event damage and recovery model
  |      |-- resilience and asset metrics
  |      +-- deterministic comparison
  |
  +--> web/
         |-- index.html
         |-- styles.css
         +-- app.js
```

The original `main.py` CLI remains available and calls the same engine. The optional C++17 metric kernel remains separate and is not required by the web app.

## API boundaries

The browser is served from the same origin as the JSON API. No CORS policy or third-party browser script is needed. All `/api/*` routes require a bearer token. `/healthz` is a liveness endpoint; `/readyz` checks the access token, threshold configuration, and built-in scenarios.

The API accepts bounded JSON requests, validates each scenario before calculations, and moves simulation work to a worker thread so the ASGI event loop can continue serving requests. The API does not write submitted scenarios or reports to disk. The browser owns JSON/CSV downloads.

## Configuration and deployment

- `RISE_API_TOKEN`: required shared operator token, minimum 32 characters.
- `RISE_DISRUPTION_THRESHOLD`: default classification threshold; individual requests may override it.
- `RISE_PORT`: host port published by Compose, default 8000.
- `RISE_DEFAULT_SCENARIO` and `RISE_OUTPUT_DIR`: retained for CLI usage.

The Compose service publishes only on `127.0.0.1`, uses an internal network, non-root UID/GID, read-only root filesystem, dropped capabilities, no-new-privileges, process/memory/CPU limits, and a readiness-based health check.

## Trust and operating limits

The shared bearer token is a single-operator access control, not an identity provider, role model, tenant boundary, or audit trail. A multi-user or publicly reachable deployment needs an approved identity provider, TLS termination, per-user authorization, audit logging, network restrictions, monitoring, and operational review.

The model remains deterministic and abstract. A browser interface does not establish physical-model validity or certify infrastructure decisions.
