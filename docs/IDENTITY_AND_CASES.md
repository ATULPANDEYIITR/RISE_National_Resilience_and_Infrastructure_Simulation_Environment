# Named users, permissions, and investigation cases

## First-time bootstrap

The first administrator is created after the database migration:

~~~bash
docker compose exec rise python -m rise_api.cli create-admin \
  --username admin \
  --email admin@example.org \
  --full-name "RISE Administrator"
~~~

The command prompts for a password twice. It refuses to bootstrap another administrator if an administrator already exists. Do not pass passwords as command-line arguments.

Administrators create named accounts in the User administration view or through POST /api/users. Account provisioning returns a cryptographically generated temporary password once. Share it only through an approved secure channel. The user must set their own password at first login.

## Password and token policy

- Password length: 12-128 characters.
- Password hashing: Argon2id with 19 MiB memory, 2 iterations, and 1 lane.
- Access token: HS256 JWT, default 15-minute lifetime, issuer and audience validation.
- Token revocation: account auth-version increment after password change, logout, deactivation, or role membership change.
- Lockout: default 5 failed attempts, 15-minute lockout. Both settings are configurable within enforced bounds.
- Unknown and incorrect usernames return the same public error.
- No self-service registration, MFA, SSO, email reset, or external identity provider is included.

## Default role matrix

Permissions are grants stored in PostgreSQL. A user can have more than one role; effective permissions are the union of grants. The default user management screen assigns one system role at a time, while the API accepts multiple role slugs.

| Capability | Administrator | Case manager | Investigator | Analyst | Viewer |
|---|---:|---:|---:|---:|---:|
| Create users | Yes | No | No | No | No |
| Read user directory | Yes | Yes | No | No | No |
| Change roles/status/reset password | Yes | No | No | No | No |
| Read role catalog | Yes | Yes | No | No | No |
| Create cases | Yes | Yes | No | No | No |
| Read any case/classification | Yes | Yes | No | No | No |
| Read assigned/created internal cases | Yes | Yes | Yes | Yes | Yes |
| Read assigned/created restricted cases | Yes | Yes | Yes | No | No |
| Update any case | Yes | Yes | No | No | No |
| Update assigned/created case | Yes | Yes | Yes | No | No |
| Assign/reassign cases | Yes | Yes | No | No | No |
| Read/write notes on any readable case | Yes | Yes | No | No | No |
| Read notes on assigned/created cases | Yes | Yes | Yes | Yes | Yes |
| Add notes to assigned/created cases | Yes | Yes | Yes | No | No |
| Read audit events | Yes | Yes | No | No | No |
| Run simulations/comparisons | Yes | Yes | Yes | Yes | No |

Case Manager has directory and role-catalog read access but cannot create accounts or change role membership. Confidential cases are not visible to investigator/analyst/viewer roles. A case's creator also receives the assigned-case access scope, subject to classification.

## Case lifecycle

Statuses:
- open: initial status.
- in_progress: work has started.
- closed: work has been completed.
- archived: retained and removed from routine active work; archived cases cannot be reopened through the API.

Priorities: low, normal, high, critical.

Classifications: internal, restricted, confidential.

The server generates a unique RISE case number. A case records its creator, optional assignee, version, and timestamps. Assignments are permitted only to active Investigator, Analyst, or Viewer accounts. Viewer assignment allows read-only internal-case access.

## Concurrency and notes

Every case update includes expected_version. If another user has changed the record since it was read, the API returns 409. Reload the case and review the latest values before retrying.

Notes are append-only through the application API. Each note records its author and timestamp. No edit/delete API is provided. Case deletion is not exposed; archive a case instead.

## Audit and retention

Account and case changes write audit events in the same transaction. The audit stream records actions and small metadata, not case summaries or note bodies. Audit read access is granted to Administrator and Case manager roles. API routes do not modify or delete audit events, but the underlying PostgreSQL owner can; this is not tamper-proof or WORM storage.

Organisations must define their own retention, backup, access review, evidence handling, and secure temporary-password delivery policies before entering real investigation data.
