#!/usr/bin/env bash
set -euo pipefail

# Idempotently initialize the 3 PostgreSQL databases used by STAPlus CRM:
#   - crm_db   (auth-service, lead-service, customer-service)
#   - sales_db (sales-service, support-service, notification-service, analytics-service)
#   - chat_db  (chat-service with Flyway)

for db in crm_db sales_db chat_db; do
  echo "[init-databases] Ensuring database '${db}' exists..."
  psql -v ON_ERROR_STOP=1 --username "${POSTGRES_USER}" --dbname "${POSTGRES_DB:-postgres}" <<-EOSQL
    SELECT 'CREATE DATABASE ${db}'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${db}')\gexec
EOSQL
done

echo "[init-databases] All STAPlus CRM databases are ready."
