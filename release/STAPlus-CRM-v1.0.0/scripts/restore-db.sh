#!/usr/bin/env bash
set -euo pipefail

# Logical PostgreSQL restore (portable across AMD64/ARM64 & OS) + Chat uploads restore.
# Usage:
#   ./scripts/restore-db.sh backups/staplus_YYYYMMDD_HHMMSS
# Optional env overrides:
#   MODE=docker|local
#   COMPOSE_PROJECT_NAME=staplus-crm
#   COMPOSE_FILE=docker-compose.yml (or docker-compose.release.yml)
#   ENV_FILE=/path/to/.env

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup_dir>" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-${ROOT_DIR}/.env}"
if [ -f "${ENV_FILE}" ]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

BACKUP_DIR="$1"
PG_USER="${POSTGRES_USER:-postgres}"
MODE="${MODE:-docker}"
COMPOSE_ARGS=()
[ -n "${COMPOSE_PROJECT_NAME:-}" ] && COMPOSE_ARGS+=(-p "${COMPOSE_PROJECT_NAME}")
[ -n "${COMPOSE_FILE:-}" ] && COMPOSE_ARGS+=(-f "${COMPOSE_FILE}")
[ -f "${ENV_FILE}" ] && COMPOSE_ARGS+=(--env-file "${ENV_FILE}")

if [ ! -d "${BACKUP_DIR}" ]; then
  echo "[ERROR] Backup directory not found: ${BACKUP_DIR}" >&2
  exit 1
fi

echo "[restore] Restoring from ${BACKUP_DIR} (mode=${MODE}, project=${COMPOSE_PROJECT_NAME:-default})..."

for db in crm_db sales_db chat_db; do
  DUMP_FILE="${BACKUP_DIR}/${db}.dump"
  if [ ! -f "${DUMP_FILE}" ]; then
    echo "[restore] Warning: ${DUMP_FILE} not found, skipping ${db}."
    continue
  fi
  echo "[restore] Restoring database '${db}'..."
  if [ "${MODE}" = "local" ]; then
    PGPASSWORD="${POSTGRES_PASSWORD:-}" pg_restore -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "${PG_USER}" -d "${db}" --clean --if-exists --no-owner --no-privileges < "${DUMP_FILE}" || true
  else
    docker compose "${COMPOSE_ARGS[@]}" exec -T postgres pg_restore -U "${PG_USER}" -d "${db}" --clean --if-exists --no-owner --no-privileges < "${DUMP_FILE}" || true
  fi
done

if [ -f "${BACKUP_DIR}/chat_uploads.tar.gz" ]; then
  echo "[restore] Restoring chat_uploads..."
  if [ "${MODE}" = "docker" ]; then
    docker compose "${COMPOSE_ARGS[@]}" exec -T chat-service tar -xzf - -C /app/uploads/chat < "${BACKUP_DIR}/chat_uploads.tar.gz"
  else
    mkdir -p "${ROOT_DIR}/uploads/chat"
    tar -xzf "${BACKUP_DIR}/chat_uploads.tar.gz" -C "${ROOT_DIR}/uploads/chat"
  fi
fi

echo "[restore] Restore completed! Restart backend services if needed."
