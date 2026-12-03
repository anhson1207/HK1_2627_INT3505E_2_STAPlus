#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Cloud / Production Logical Backup Script (with Retention)
# Usage:
#   bash scripts/backup-cloud.sh [--env-file .env.prod] [--out-dir ./backups/...] [--keep-days 14]
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env.prod"
OUT_DIR=""
KEEP_DAYS=0

while [ $# -gt 0 ]; do
  case "$1" in
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --out-dir) OUT_DIR="$2"; shift 2 ;;
    --keep-days) KEEP_DAYS="$2"; shift 2 ;;
    *) echo "[ERROR] Unknown argument: $1" >&2; exit 1 ;;
  esac
done

[ ! -f "${ENV_FILE}" ] && { echo "[ERROR] Env file not found: ${ENV_FILE}" >&2; exit 1; }
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

STAMP="$(date +%Y%m%d_%H%M%S)"
[ -z "${OUT_DIR}" ] && OUT_DIR="${ROOT_DIR}/backups/cloud_${COMPOSE_PROJECT_NAME:-staplus}_${STAMP}"

ENV_FILE="${ENV_FILE}" COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-staplus-prod}" \
  COMPOSE_FILE="docker-compose.prod.yml" bash "${ROOT_DIR}/scripts/backup-db.sh" "${OUT_DIR}"

if [ -f "${OUT_DIR}/SHA256SUMS" ]; then
  echo "[backup-cloud] Verifying backup SHA-256 integrity..."
  if command -v sha256sum >/dev/null 2>&1; then
    (cd "${OUT_DIR}" && sha256sum -c SHA256SUMS)
  else
    (cd "${OUT_DIR}" && shasum -a 256 -c SHA256SUMS)
  fi
fi

if [ "${KEEP_DAYS}" -gt 0 ] && [ -d "${ROOT_DIR}/backups" ]; then
  echo "[backup-cloud] Pruning cloud backups older than ${KEEP_DAYS} days..."
  find "${ROOT_DIR}/backups" -maxdepth 1 -type d -name "cloud_*" -mtime "+${KEEP_DAYS}" -exec rm -rf {} +
fi
