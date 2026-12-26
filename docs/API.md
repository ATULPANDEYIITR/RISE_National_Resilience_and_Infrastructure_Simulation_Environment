# RISE Web API

The browser console and JSON API are served by one FastAPI application. Identity, authorization, investigation cases, notes, and audit events are persisted in PostgreSQL. All application endpoints use short-lived JWT bearer access tokens except liveness/readiness probes and login.

## Base behaviour

- API prefix: /api
- Authentication header: Authorization: Bearer <access_token>
- Access tokens are signed with HS256, carry issuer/audience/expiry/subject/auth-version claims, and default to a 15-minute lifetime.
- The browser stores the token in memory only. Refreshing the page requires a new sign-in.
- Request bodies are bounded at 10 MiB.
- Unknown or inaccessible case IDs return 404 to avoid disclosing case existence.
- Request models reject unknown JSON fields.

## Public and authentication endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /healthz | Liveness probe |
| GET | /readyz | Checks PostgreSQL, JWT configuration, and built-in scenarios |
| POST | /api/auth/token | Authenticate a named username/password |
| GET | /api/auth/me | Return the current user's profile, roles, and permissions |
| POST | /api/auth/change-password | Change current password and revoke existing tokens |
| POST | /api/auth/logout | Revoke all active access tokens for the current account |

### Login request

~~~json
{
  "username": "investigator01",
  "password": "A-long-password-of-at-least-12-chars"
}
~~~

A successful response contains access_token, token_type, expires_in, and the authenticated user profile. It does not include a password or password hash. Invalid credentials use a generic 401 response. Five consecutive failed attempts trigger a configurable account lockout (default 15 minutes).

## User and role administration

| Method | Path | Required permission |
|---|---|---|
| GET | /api/roles | roles:read |
| GET | /api/users | users:read |
| POST | /api/users | users:create |
| PATCH | /api/users/{user_id}/status | users:update |
| PUT | /api/users/{user_id}/roles | users:update |
| POST | /api/users/{user_id}/reset-password | users:update |

GET /api/users supports q, active, limit (1-100), and offset. Account creation and reset return a cryptographically random temporary password once. New/reset accounts must change that password before using operational APIs. There is no public self-registration endpoint.

The first administrator is bootstrapped through python -m rise_api.cli create-admin. The CLI prompts for the password and refuses to create a second administrator through the bootstrap path.

## Investigation case endpoints

| Method | Path | Required permission |
|---|---|---|
| GET | /api/cases | cases:read:any or cases:read:assigned |
| POST | /api/cases | cases:create |
| GET | /api/cases/{case_id} | Case-scoped read access |
| PATCH | /api/cases/{case_id} | Case-scoped update access |
| POST | /api/cases/{case_id}/assignment | cases:assign |
| GET | /api/cases/{case_id}/notes | notes:read:any or notes:read:assigned, plus case access |
| POST | /api/cases/{case_id}/notes | notes:create:any or notes:create:assigned, plus case access |

GET /api/cases supports q, status, priority, classification, limit (1-100), and offset.

### Create a case

~~~json
{
  "title": "Regional water utility resilience review",
  "summary": "Synthetic scenario description; do not include operational secrets.",
  "category": "infrastructure-resilience",
  "priority": "high",
  "classification": "internal",
  "assigned_to_user_id": null
}
~~~

The server assigns a RISE case number and records the creator. Cases can be assigned to active investigators, analysts, or viewers. Case managers and administrators can assign cases and work across all classifications. Investigator access to restricted cases is limited to cases assigned to or created by that investigator. Analysts and viewers can read only assigned/created internal cases.

### Optimistic updates

Case updates require the version observed by the client:

~~~json
{
  "expected_version": 3,
  "status": "in_progress",
  "priority": "critical"
}
~~~

The version is incremented by the database-backed ORM update. A stale version returns HTTP 409 so the client must reload before retrying. Archived cases cannot be reopened. Cases are not physically deleted through the API.

### Append-only notes

~~~json
{
  "body": "Verified the synthetic network dependency assumptions."
}
~~~

Case notes carry their author and creation timestamp. No edit or delete endpoint is exposed. Audit events record that a note was added and its length, not its body.

## Audit events

| Method | Path | Required permission |
|---|---|---|
| GET | /api/audit-events | audit:read |

Filters: resource_type, resource_id, limit (1-100), and offset. Audit events cover login success/failure, logout, password changes/resets, account provisioning/status/role changes, case creation/updates/assignment, and note creation. The application does not provide audit-event update or delete routes. Audit records are not tamper-proof against a database administrator.

## Simulation endpoints

| Method | Path | Required permission |
|---|---|---|
| GET | /api/config | Authenticated active user |
| GET | /api/scenarios | simulations:run |
| GET | /api/scenarios/{scenario_id} | simulations:run |
| POST | /api/scenarios/validate | simulations:run |
| POST | /api/simulations | simulations:run |
| POST | /api/comparisons | simulations:run |

The simulation request accepts a scenario object and optional disruption_threshold in (0, 1]. The complete scenario contract and cross-field validation are defined in scenario.schema.json and rise_simulator.py.

## Status codes

| Status | Meaning |
|---|---|
| 200 / 201 | Successful read / creation |
| 401 | Missing, invalid, revoked, or expired token; invalid login |
| 403 | Authenticated account lacks the required permission or must change password |
| 404 | Resource absent or case not visible to the user |
| 409 | Duplicate account, stale case version, locked system invariant, or conflict |
| 413 | Request body exceeds the configured limit |
| 422 | Invalid request, case state, or scenario |
| 503 | Application configuration or readiness problem |

## Database and migrations

Set DATABASE_URL to a PostgreSQL 19 SQLAlchemy URL using psycopg, then run:

~~~bash
alembic upgrade head
alembic current
~~~

Migrations create identity, permission, case, note, and audit tables and seed the predefined roles and permission catalog. The web process does not run automatic schema creation. Docker Compose waits for PostgreSQL health and applies the migration before starting the API.
