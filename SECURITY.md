# Security policy

## Supported version

The latest stable GitHub Release is the supported release. Security fixes are applied to the current default branch and, when appropriate, backported to the latest stable release.

## Reporting a vulnerability

Please do not publish exploit details, credentials, personal data, or sensitive infrastructure scenarios in public issues or discussions.

When private vulnerability reporting is enabled for this repository, use the repository's **Security** tab to submit a report. If private reporting is unavailable, contact the repository owner privately through their GitHub profile and request a secure reporting channel.

Include the affected file or component, the impact, and a minimal reproduction that contains no real infrastructure data or secrets. Do not attempt to access, modify, disrupt, or test third-party systems.

## Named-user application security

- The browser API requires a named account for operational endpoints. Public self-registration is disabled.
- Passwords are hashed with Argon2id (19 MiB memory, 2 iterations, 1 lane); plaintext passwords and password hashes are never returned by API responses.
- JWT access tokens are short-lived and validated for signature, issuer, audience, expiry, and current account auth version.
- Password changes, logout, deactivation, and role changes revoke existing account tokens through an auth-version increment.
- Failed login attempts are counted in PostgreSQL and trigger temporary account lockout.
- New and reset accounts must change their temporary password before accessing operational API routes.
- API endpoints enforce permission checks server-side. Case access additionally considers assignment, creator, and classification.
- Audit events record account/case actions in the same transaction. Note text and case summaries are not copied into audit details. There are no application API routes to edit/delete notes or audit events.
- The default Compose service publishes to 127.0.0.1, the database is not host-published, and the services use an internal container network. The API container runs non-root with a read-only root filesystem, dropped capabilities, and no-new-privileges.
- Request bodies are bounded and trusted-host checks and security response headers are enabled.

## Secrets and deployment

Generate independent random POSTGRES_PASSWORD and RISE_JWT_SECRET values. The JWT secret must be at least 32 bytes. Keep both in an untracked environment file or secret manager. Do not commit credentials or use production secrets in CI.

The bundled deployment is a single-instance local setup, not a hardened public service. It does not include MFA, SSO/OIDC, external identity federation, email delivery, or a dedicated IP-based rate limiter. Account lockout is a backstop, not a replacement for edge rate limiting. Public deployment requires TLS, an approved identity provider policy, secret management, network restrictions, monitoring, tested PostgreSQL backup/restore, and independent security review.

Audit events are application-level append-only. They are not cryptographically chained or protected against a PostgreSQL owner. Stronger evidentiary retention requires separate database privileges, off-host log shipping, immutable retention storage, monitoring, and periodic review.

## Safe use of scenario and case data

Do not commit credentials, access tokens, personal data, facility coordinates, security-sensitive asset inventories, or operationally sensitive infrastructure details. Use synthetic or appropriately de-identified scenarios. Define organisational classification, retention, evidence handling, and access-review policies before entering real investigation data.

RISE remains a deterministic planning prototype. It is not a certified engineering, emergency-response, or life-safety system, and no regulatory compliance certification is claimed.
