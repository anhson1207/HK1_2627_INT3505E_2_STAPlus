#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Zero-Data-Loss Cloud Upgrade Script (with Auto-Rollback)
# Usage:
#   bash scripts/update-cloud.sh --to-tag 1.0.1 --mode prod --env-file .env.prod [--tls] [--offline]
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

NEW_TAG=""
MODE="prod"
ENV_FILE=""
EXTRA_FLAGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --to-tag) NEW_TAG="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --tls) EXTRA_FLAGS+=(--tls); shift ;;
    --offline) EXTRA_FLAGS+=(--offline); shift ;;
    *) echo "[ERROR] Unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [ -z "${NEW_TAG}" ]; then
  echo "Usage: $0 --to-tag <semver> [--mode prod|cloud-demo] [--env-file .env.prod] [--tls] [--offline]" >&2
  exit 1
fi

if [ -z "${ENV_FILE}" ]; then
  ENV_FILE="${ROOT_DIR}/.env.${MODE}"
fi
[ ! -f "${ENV_FILE}" ] && { echo "[ERROR] Env file not found: ${ENV_FILE}" >&2; exit 1; }

OLD_TAG="$(grep '^IMAGE_TAG=' "${ENV_FILE}" | head -n1 | cut -d= -f2 | tr -d '[:space:]')"
STAMP="$(date +%Y%m%d_%H%M%S)"
PRE_BACKUP="${ROOT_DIR}/backups/pre_upgrade_${OLD_TAG}_to_${NEW_TAG}_${STAMP}"

echo "[update] Step 1/4: Taking pre-upgrade logical backup -> ${PRE_BACKUP}..."
bash "${ROOT_DIR}/scripts/backup-cloud.sh" --env-file "${ENV_FILE}" --out-dir "${PRE_BACKUP}"

echo "[update] Step 2/4: Recording previous tag (${OLD_TAG}) for automatic rollback..."
echo "${OLD_TAG}" > "${ROOT_DIR}/.previous_tag_${MODE}"

echo "[update] Step 3/4: Updating IMAGE_TAG=${OLD_TAG} -> ${NEW_TAG} in ${ENV_FILE}..."
sed -i.bak "s/^IMAGE_TAG=.*/IMAGE_TAG=${NEW_TAG}/" "${ENV_FILE}" && rm -f "${ENV_FILE}.bak"

echo "[update] Step 4/4: Deploying ${NEW_TAG} (persistent volumes untouched)..."
if ! bash "${ROOT_DIR}/scripts/deploy-cloud.sh" --mode "${MODE}" --env-file "${ENV_FILE}" ${EXTRA_FLAGS[@]+"${EXTRA_FLAGS[@]}"}; then
  echo "[ERROR] Upgrade to ${NEW_TAG} failed! Triggering automatic rollback to ${OLD_TAG}..." >&2
  bash "${ROOT_DIR}/scripts/rollback-cloud.sh" --to-tag "${OLD_TAG}" --mode "${MODE}" --env-file "${ENV_FILE}" ${EXTRA_FLAGS[@]+"${EXTRA_FLAGS[@]}"}
  exit 1
fi

echo "[OK] Upgrade to STAPlus CRM v${NEW_TAG} completed cleanly (backup preserved at ${PRE_BACKUP})."
