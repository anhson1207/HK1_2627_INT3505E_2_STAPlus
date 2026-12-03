#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Safe Cloud Rollback Script
# Reverts IMAGE_TAG to previous immutable version (e.g. 1.0.0) without touching
# data volumes, and optionally restores a pre-upgrade logical backup.
#
# Usage:
#   bash scripts/rollback-cloud.sh --to-tag 1.0.0 --mode prod --env-file .env.prod [--restore-backup <dir>]
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

TARGET_TAG=""
MODE="prod"
ENV_FILE=""
RESTORE_BACKUP=""
EXTRA_FLAGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --to-tag) TARGET_TAG="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --restore-backup) RESTORE_BACKUP="$2"; shift 2 ;;
    --tls) EXTRA_FLAGS+=(--tls); shift ;;
    --offline) EXTRA_FLAGS+=(--offline); shift ;;
    *) echo "[ERROR] Unknown argument: $1" >&2; exit 1 ;;
  esac
done

[ -z "${ENV_FILE}" ] && ENV_FILE="${ROOT_DIR}/.env.${MODE}"
[ ! -f "${ENV_FILE}" ] && { echo "[ERROR] Env file not found: ${ENV_FILE}" >&2; exit 1; }

if [ -z "${TARGET_TAG}" ] && [ -f "${ROOT_DIR}/.previous_tag_${MODE}" ]; then
  TARGET_TAG="$(tr -d '[:space:]' < "${ROOT_DIR}/.previous_tag_${MODE}")"
fi
if [ -z "${TARGET_TAG}" ]; then
  echo "[ERROR] Specify --to-tag <version> (e.g. --to-tag 1.0.0)." >&2
  exit 1
fi

echo "[rollback] Reverting IMAGE_TAG -> ${TARGET_TAG} in ${ENV_FILE}..."
sed -i.bak "s/^IMAGE_TAG=.*/IMAGE_TAG=${TARGET_TAG}/" "${ENV_FILE}" && rm -f "${ENV_FILE}.bak"

bash "${ROOT_DIR}/scripts/deploy-cloud.sh" --mode "${MODE}" --env-file "${ENV_FILE}" ${EXTRA_FLAGS[@]+"${EXTRA_FLAGS[@]}"}

if [ -n "${RESTORE_BACKUP}" ]; then
  echo "[rollback] Restoring logical database backup from ${RESTORE_BACKUP}..."
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
  ENV_FILE="${ENV_FILE}" COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-staplus-prod}" \
    COMPOSE_FILE="docker-compose.prod.yml" bash "${ROOT_DIR}/scripts/restore-db.sh" "${RESTORE_BACKUP}"
fi

echo "[OK] Rollback to STAPlus CRM v${TARGET_TAG} completed cleanly!"
