# Security policy

## Supported version

The latest stable GitHub Release is the supported release. Security fixes are applied to the current default branch and, when appropriate, backported to the latest stable release.

## Reporting a vulnerability

Please do not publish exploit details, credentials, personal data, or sensitive infrastructure scenarios in public issues or discussions.

When private vulnerability reporting is enabled for this repository, use the repository's **Security** tab to submit a report. If private reporting is unavailable, contact the repository owner privately through their GitHub profile and request a secure reporting channel.

Include the affected file or component, the impact, and a minimal reproduction that contains no real infrastructure data or secrets. Do not attempt to access, modify, disrupt, or test third-party systems.

## Browser application security

- All application API routes require a shared bearer token of at least 32 characters. Generate it with a cryptographically secure random generator and keep it in an untracked environment file or deployment secret store.
- The token is compared in constant time and is held in browser memory only. It is not returned by the API or written to browser storage.
- The default Docker Compose deployment publishes the web service only on host loopback and uses an internal container network, non-root identity, read-only root filesystem, dropped capabilities, and no-new-privileges.
- Request bodies are bounded, security response headers are applied, and liveness/readiness endpoints are available.
- The shared token is not user identity, role-based access control, or an audit trail. Do not expose the service publicly or treat it as a multi-user production system without an approved identity provider, per-user authorization, TLS, audit logging, network controls, monitoring, and operational review.

## Safe use of scenario data

Do not commit credentials, access tokens, personal data, facility coordinates, security-sensitive asset inventories, or operationally sensitive infrastructure details. Use synthetic or appropriately de-identified scenarios. The browser API processes scenarios and reports in memory and does not persist them on the server.

RISE is a planning prototype and is not a certified engineering, emergency-response, or life-safety system. Its results must not be treated as operational security or safety assessments.
