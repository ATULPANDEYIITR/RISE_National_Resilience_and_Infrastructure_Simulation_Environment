# RISE PostgreSQL and browser application deployment

The browser application uses PostgreSQL 19 for named-user identity and investigation cases. The CLI simulation engine remains available without a database. The recommended local deployment is the restricted Docker Compose stack.

## 1. Prepare environment secrets

Copy the example file:

~~~powershell
Copy-Item .env.example .env
~~~

Generate two different URL-safe secrets:

~~~powershell
$env:POSTGRES_ADMIN_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_urlsafe(36))"
$env:RISE_JWT_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
Add-Content .env "POSTGRES_ADMIN_PASSWORD=$env:POSTGRES_ADMIN_PASSWORD"
Add-Content .env "POSTGRES_PASSWORD=$env:POSTGRES_PASSWORD"
Add-Content .env "RISE_JWT_SECRET=$env:RISE_JWT_SECRET"
~~~

The JWT secret must contain at least 32 bytes. POSTGRES_ADMIN_PASSWORD, POSTGRES_PASSWORD, and RISE_JWT_SECRET must all be independent. The bootstrap superuser is used only by the PostgreSQL init script to create the restricted rise_app account and rise_cases database; the API connects with rise_app. Keep .env untracked and do not commit it.

## 2. Start PostgreSQL and RISE

From the repository root:

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs -f rise
~~~

Compose starts PostgreSQL 19, waits for its health check, applies the Alembic schema migration, and starts the API. The database is stored in a named Docker volume. Neither PostgreSQL nor the API database network is exposed directly to the host. The API is published on 127.0.0.1 only.

## 3. Bootstrap the first administrator

~~~bash
docker compose exec rise python -m rise_api.cli create-admin \
  --username admin \
  --email admin@example.org \
  --full-name "RISE Administrator"
~~~

Enter the initial password when prompted. Passwords are not accepted as command-line arguments or written to the command history. The bootstrap operation refuses to create another administrator if one already exists.

Open http://127.0.0.1:8000 and sign in. Use User administration to provision subsequent named accounts. A temporary password is displayed once; deliver it using an approved secure channel.

## 4. Database migration operations

Compose applies alembic upgrade head before the application starts. For controlled maintenance:

~~~bash
docker compose exec rise alembic current
docker compose exec rise alembic history
~~~

For a directly hosted API, set DATABASE_URL to a PostgreSQL SQLAlchemy URL using psycopg, set RISE_JWT_SECRET and RISE_ALLOWED_HOSTS, install requirements, then run:

~~~bash
python -m pip install -r requirements.txt
alembic upgrade head
python -m rise_api.cli create-admin --username admin --email admin@example.org --full-name "RISE Administrator"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
~~~

Do not use automatic table creation. Schema changes belong in reviewed Alembic revisions. In multi-replica deployments, run migrations as a controlled single deployment job rather than from every API replica.

## 5. Environment variables

| Variable | Purpose | Default |
|---|---|---|
| POSTGRES_PASSWORD | PostgreSQL application user password | Required |
| DATABASE_URL | Application connection string | Compose-managed |
| RISE_JWT_SECRET | JWT signing secret (minimum 32 bytes) | Required |
| RISE_PORT | Host loopback port | 8000 |
| RISE_ALLOWED_HOSTS | Comma-separated trusted host list | localhost,127.0.0.1 |
| RISE_ACCESS_TOKEN_MINUTES | JWT access-token lifetime | 15 |
| RISE_LOGIN_MAX_FAILURES | Failed sign-ins before lockout | 5 |
| RISE_LOGIN_LOCKOUT_MINUTES | Lockout time | 15 |
| RISE_DISRUPTION_THRESHOLD | Default simulator classification threshold | 0.999999 |
| RISE_DEFAULT_SCENARIO | CLI default scenario path | Not set |
| RISE_OUTPUT_DIR | CLI default report directory | results |

## 6. Health checks

- GET /healthz provides liveness.
- GET /readyz returns 200 only when PostgreSQL responds, JWT configuration is present, and built-in scenarios load.

## 7. Backup and recovery

Back up the PostgreSQL database using an approved PostgreSQL backup strategy. A simple logical backup from a host with PostgreSQL client tools and network access to the database container may use pg_dump via docker compose exec -T database pg_dump -U rise_app rise_cases. Restore tests are required; a backup that has never been restored is not a verified recovery plan.

Preserve the JWT signing secret across restarts. Rotating it invalidates all existing tokens. Keep database backups and secrets in separate protected storage.

## 8. Production boundary

The bundled Compose stack is a single-instance local deployment. Before remote or operational use, add TLS termination, secret-manager integration, edge rate limiting, monitoring, managed PostgreSQL or tested backup/restore, network controls, role/account review, and independent security review. The application does not include MFA, SSO/OIDC, email delivery, or external identity federation. No compliance certification is claimed.
