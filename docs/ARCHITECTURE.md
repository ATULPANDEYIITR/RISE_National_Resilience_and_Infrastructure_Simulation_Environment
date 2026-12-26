# RISE application architecture

## Runtime composition

The deterministic simulation engine remains the domain core. The CLI and FastAPI application are delivery adapters over the same validation and simulation functions. The browser UI does not implement authorization; the API enforces every permission.

~~~text
Browser console (web/)
        |
        | same-origin HTTP + short-lived bearer JWT
        v
FastAPI application (app.py -> rise_api/main.py)
  |-- request-body bounds, trusted hosts, security headers
  |-- login, password change, session revocation
  |-- permission dependencies and case-level access checks
  |-- user/role administration
  |-- investigation case / assignment / notes / audit APIs
  |-- scenario validation / simulation / comparison
        |
        +---- SQLAlchemy ORM / psycopg
        |         |
        |         v
        |     PostgreSQL 19
        |       users, roles, permissions
        |       user_roles, role_permissions
        |       investigation_cases, case_notes
        |       audit_events, alembic_version
        |
        +---- rise_simulator.py
        |       deterministic scenario validator
        |       dependency ordering / cascading service
        |       event damage / recovery / metrics
        |       comparison reports
        |
        +---- examples/ (built-in synthetic scenarios)

CLI main.py --------------------------> rise_simulator.py
Optional C++17 metric kernel ---------> CMake / CTest
Alembic migrations -------------------> PostgreSQL schema and role seed
~~~

## Identity and authentication

- Named accounts use a unique lowercase username and unique normalized email.
- Passwords are hashed with Argon2id. Plaintext credentials are never stored.
- Login returns a short-lived HS256 JWT with issuer, audience, subject, expiry, token ID, and account auth-version claims.
- Each request reloads the user and current role permissions from PostgreSQL. Tokens are rejected after deactivation, password change, logout, or role change because the account auth version no longer matches.
- Five failed attempts trigger a configurable temporary account lockout. Unknown usernames receive a generic authentication response.
- New and administrator-reset accounts must change the temporary password before accessing operational APIs.
- Self-registration is disabled. The initial administrator is created through a local CLI prompt.

## Authorization model

Roles are seeded as system roles and are mapped to explicit permission codes through relational tables. API endpoints use permission checks; case endpoints additionally apply row-level rules based on assigned user, creator, and classification.

The default roles are Administrator, Case manager, Investigator, Analyst, and Viewer. See docs/IDENTITY_AND_CASES.md for the detailed permission matrix. A role name shown in the browser is not treated as an authorization decision.

## Relational data model

- users: account identity, Argon2id hash, activation, lockout, forced-password-change, and token version.
- roles / permissions: system role and permission catalogs.
- user_roles / role_permissions: many-to-many grants.
- investigation_cases: case number, title, summary, category, status, priority, classification, creator, assignee, version, and timestamps.
- case_notes: author-attributed append-only notes associated with a case.
- audit_events: actor, action, resource, small structured details, timestamp.
- alembic_version: migration state.

Foreign keys, unique constraints, status/priority/classification checks, and indexes support consistency and common case filters. SQLAlchemy optimistic versioning protects concurrent case updates. No API route physically deletes a case or audit event.

## Case data boundaries

- Administrator and Case manager roles have cases:read:any.
- Investigators may read/update assigned or created internal and restricted cases.
- Analysts and Viewers may read assigned or created internal cases.
- Confidential cases are not visible to investigator/analyst/viewer roles.
- Assignments are restricted to active Investigator, Analyst, or Viewer accounts.
- Notes have separate create/read permission checks and inherit the case access boundary.

The API returns 404 for cases a user cannot see to avoid confirming that a protected record exists.

## Audit behaviour

The application writes audit events in the same database transaction as the related operation. Events cover authentication, account provisioning and changes, case creation/update/assignment, and note creation. Note contents and case summary text are not copied into audit details. The API exposes read-only audit queries to users with audit:read.

This is application-level append-only behaviour, not database-enforced immutability or WORM storage. A database owner can alter records. Production deployments that require stronger evidence retention need separately controlled database privileges, off-host log shipping, monitoring, backup retention, and independent audit review.

## Configuration and deployment

- DATABASE_URL: PostgreSQL SQLAlchemy URL using psycopg.
- RISE_JWT_SECRET: random signing secret of at least 32 bytes.
- POSTGRES_PASSWORD: application database password.
- RISE_ACCESS_TOKEN_MINUTES: 5-60 minute token lifetime, default 15.
- RISE_LOGIN_MAX_FAILURES: 3-20 failed attempts, default 5.
- RISE_LOGIN_LOCKOUT_MINUTES: 1-120 minute lockout, default 15.
- RISE_ALLOWED_HOSTS: comma-separated request host allow-list.
- RISE_DISRUPTION_THRESHOLD: default model threshold.

Docker Compose uses PostgreSQL 19 with a persistent named volume and an internal network. The app is loopback-published, runs as non-root with a read-only root filesystem and dropped capabilities, and applies Alembic migrations before starting. The bundled setup is a single-instance local deployment, not a multi-node high-availability design.

## Operating limits

The application does not currently provide SSO/OIDC, MFA, email delivery, external identity federation, file attachments, or a multi-tenant boundary. Temporary passwords must be delivered using an approved secure channel. Public deployment requires TLS, an approved operational environment, secret management, rate limiting at the edge, monitoring, PostgreSQL backup/restore exercises, and independent security review.

The model remains deterministic and abstract. A browser console and case database do not certify infrastructure decisions or emergency response.
