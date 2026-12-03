#!/usr/bin/env bash
set -euo pipefail

# Logical PostgreSQL backup (portable across AMD64/ARM64 & OS) + Chat uploads archive.
# Usage:
#   ./scripts/backup-db.sh [backup_dir]
# Optional env overrides:
#   MODE=docker|local
#   COMPOSE_PROJECT_NAME=staplus-crm
#   COMPOSE_FILE=docker-compose.yml (or docker-compose.release.yml)
#   ENV_FILE=/path/to/.env

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ENV_FILE:-${ROOT_DIR}/.env}"
if [ -f "${ENV_FILE}" ]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT_DIR="${1:-${ROOT_DIR}/backups/staplus_${STAMP}}"
mkdir -p "${OUT_DIR}"

PG_USER="${POSTGRES_USER:-postgres}"
MODE="${MODE:-docker}"
COMPOSE_ARGS=()
[ -n "${COMPOSE_PROJECT_NAME:-}" ] && COMPOSE_ARGS+=(-p "${COMPOSE_PROJECT_NAME}")
[ -n "${COMPOSE_FILE:-}" ] && COMPOSE_ARGS+=(-f "${COMPOSE_FILE}")
[ -f "${ENV_FILE}" ] && COMPOSE_ARGS+=(--env-file "${ENV_FILE}")

echo "[backup] Target directory: ${OUT_DIR} (mode=${MODE}, project=${COMPOSE_PROJECT_NAME:-default})"

for db in crm_db sales_db chat_db; do
  echo "[backup] Dumping PostgreSQL database '${db}' (custom format)..."
  if [ "${MODE}" = "local" ]; then
    PGPASSWORD="${POSTGRES_PASSWORD:-}" pg_dump -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "${PG_USER}" -Fc "${db}" > "${OUT_DIR}/${db}.dump"
  else
    docker compose "${COMPOSE_ARGS[@]}" exec -T postgres pg_dump -U "${PG_USER}" -Fc "${db}" > "${OUT_DIR}/${db}.dump"
  fi
done

if [ "${MODE}" = "docker" ]; then
  echo "[backup] Archiving chat_uploads persistent volume..."
  docker compose "${COMPOSE_ARGS[@]}" exec -T chat-service tar -czf - -C /app/uploads/chat . > "${OUT_DIR}/chat_uploads.tar.gz" 2>/dev/null || \
    echo "[backup] Skipped chat_uploads (chat-service not running or directory empty)."
elif [ -d "${ROOT_DIR}/uploads/chat" ]; then
  tar -czf "${OUT_DIR}/chat_uploads.tar.gz" -C "${ROOT_DIR}/uploads/chat" .
fi

# Generate SHA-256 checksums for backup integrity verification
if command -v sha256sum >/dev/null 2>&1; then
  (cd "${OUT_DIR}" && sha256sum *.dump *.tar.gz 2>/dev/null > SHA256SUMS || true)
elif command -v shasum >/dev/null 2>&1; then
  (cd "${OUT_DIR}" && shasum -a 256 *.dump *.tar.gz 2>/dev/null > SHA256SUMS || true)
fi

ls -lh "${OUT_DIR}"
echo "[backup] Completed successfully!"
