#!/bin/sh
set -eu

: "${POSTGRES_APP_PASSWORD:?POSTGRES_APP_PASSWORD must be set for the application database role}"

psql \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=app_password="$POSTGRES_APP_PASSWORD" \
  --set=ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE rise_app
  LOGIN
  NOSUPERUSER
  NOCREATEDB
  NOCREATEROLE
  NOINHERIT
  CONNECTION LIMIT 40
  PASSWORD :'app_password';

CREATE DATABASE rise_cases OWNER rise_app;
REVOKE ALL ON DATABASE rise_cases FROM PUBLIC;
GRANT CONNECT ON DATABASE rise_cases TO rise_app;
SQL
