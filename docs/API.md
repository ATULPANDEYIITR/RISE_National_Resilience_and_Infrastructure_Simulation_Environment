# RISE Web API

The browser console and JSON API are served by the same FastAPI process. All `/api/*` routes require an operator bearer token. The token is supplied through the `RISE_API_TOKEN` environment variable and must contain at least 32 characters.

## Endpoints

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| GET | `/healthz` | No | Liveness probe |
| GET | `/readyz` | No | Readiness probe; checks token, threshold and built-in scenarios |
| GET | `/api/config` | Bearer | App/engine versions and runtime limits |
| GET | `/api/scenarios` | Bearer | Built-in scenario catalogue |
| GET | `/api/scenarios/{scenario_id}` | Bearer | Retrieve one built-in scenario |
| POST | `/api/scenarios/validate` | Bearer | Validate a scenario JSON object |
| POST | `/api/simulations` | Bearer | Run a simulation |
| POST | `/api/comparisons` | Bearer | Compare scenarios with matching networks |

## Simulation request

```json
{
  "scenario": {
    "id": "sample",
    "name": "Sample network",
    "horizon_days": 1,
    "nodes": [
      {
        "id": "power",
        "name": "Power",
        "sector": "energy",
        "capacity": 100,
        "demand": 100,
        "criticality": 1
      }
    ]
  },
  "disruption_threshold": 0.95
}
```

The complete scenario contract and cross-field validation rules are defined in `scenario.schema.json` and `rise_simulator.py`. Request bodies are bounded by the same 10 MiB maximum as scenario files.

## Authentication

Send `Authorization: Bearer <RISE_API_TOKEN>` to every `/api/*` route. Tokens are compared using a constant-time comparison and are never returned by the API. Generate a unique token for each deployment. The browser keeps the token in memory only; re-enter it after refreshing the page or opening a new tab.

## Responses and errors

Successful simulation and comparison calls return the engine's JSON report. Invalid scenario content returns HTTP 422 with an `error` and `detail` field. Invalid authentication returns 401. A missing or too-short server token returns 503. Oversized bodies return 413.

The server does not save scenarios or reports. Export is handled by the browser after receiving the report.
