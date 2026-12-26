# RISE application deployment

RISE provides a browser-based operations console and JSON API while retaining the original CLI. The recommended default deployment is a single Docker Compose service bound only to loopback.

## 1. Generate an access token

Use a cryptographically secure random token. Do not reuse a GitHub token, password, or other application credential.

PowerShell:

```powershell
$env:RISE_API_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:RISE_PORT = "8000"
```

Bash:

```bash
export RISE_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export RISE_PORT=8000
```

The token must be at least 32 characters. Keep it in your local environment or an untracked `.env` file. Never commit it.

## 2. Run with Docker Compose

From the repository root:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f rise
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), then enter the access token. The default port can be changed through `RISE_PORT`.

The service is bound to the host loopback interface, uses a non-root UID, a read-only container filesystem, dropped Linux capabilities, no-new-privileges, a restricted internal network, a process limit, and a health/readiness check.

Stop the application:

```bash
docker compose down
```

## 3. Run directly with Python

Python 3.11 or later is required.

```bash
python -m venv .venv
# Activate .venv for your shell.
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Set `RISE_API_TOKEN` before starting the server. Do not bind to a public interface without a TLS-terminating reverse proxy, access controls, network restrictions, and an operational security review.

## 4. Health checks

- `GET /healthz`: process liveness.
- `GET /readyz`: readiness; returns 503 when the token, threshold or built-in scenarios are not configured correctly.

## 5. Operational boundaries

The server is stateless. It does not persist submitted scenarios or generated reports. Exported reports are downloaded by the browser; manage their retention and access according to your organisation's data policy.

The web token is a shared operator credential, not per-user identity, role-based access control, or an audit trail. Do not expose this deployment to the public internet or treat it as a multi-user production system without adding an organisation-approved identity provider, per-user authorization, audit logging, TLS, monitoring, backups, and deployment review.

RISE remains a deterministic planning prototype. The interface does not make it a certified engineering or life-safety system.
