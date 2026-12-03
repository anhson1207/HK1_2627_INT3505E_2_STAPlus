#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Cross-platform Environment Bootstrap (macOS / Linux)
# Generates a secure .env file from .env.example with cryptographically strong
# random secrets. Safe by default: will NOT overwrite an existing .env unless
# --force is passed.
#
# Usage:
#   ./scripts/bootstrap.sh          # Normal environment
#   ./scripts/bootstrap.sh --demo   # Pre-fill demo account passwords for demo overlay
#   ./scripts/bootstrap.sh --force  # Regenerate .env
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${ROOT_DIR}/.env"
EXAMPLE_FILE="${ROOT_DIR}/.env.example"

FORCE=false
DEMO=false
for arg in "$@"; do
  case "$arg" in
    --force) FORCE=true ;;
    --demo) DEMO=true ;;
  esac
done

if [ ! -f "${EXAMPLE_FILE}" ]; then
  echo "[ERROR] Missing ${EXAMPLE_FILE}" >&2
  exit 1
fi

if [ -f "${ENV_FILE}" ] && [ "${FORCE}" = false ]; then
  echo "[bootstrap] ${ENV_FILE} already exists. Keeping existing secrets (use --force to regenerate)."
  exit 0
fi

gen_hex() {
  local bytes="${1:-32}"
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "${bytes}"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c "import secrets; print(secrets.token_hex(${bytes}))"
  else
    head -c "${bytes}" /dev/urandom | od -An -tx1 | tr -d ' \n'
  fi
}

PG_PASS="$(gen_hex 16)"
MQ_PASS="$(gen_hex 16)"
JWT_SEC="$(gen_hex 48)"
INT_KEY="$(gen_hex 24)"

cp "${EXAMPLE_FILE}" "${ENV_FILE}"

python3 - "${ENV_FILE}" "${PG_PASS}" "${MQ_PASS}" "${JWT_SEC}" "${INT_KEY}" "${DEMO}" <<'PY'
import sys
from pathlib import Path

env_path, pg_pass, mq_pass, jwt_sec, int_key, demo_flag = sys.argv[1:]
text = Path(env_path).read_text(encoding="utf-8")
replacements = {
    "POSTGRES_PASSWORD=CHANGE_ME_STRONG_POSTGRES_PASSWORD": f"POSTGRES_PASSWORD={pg_pass}",
    "RABBITMQ_PASSWORD=CHANGE_ME_STRONG_RABBITMQ_PASSWORD": f"RABBITMQ_PASSWORD={mq_pass}",
    "JWT_SECRET=CHANGE_ME_AT_LEAST_64_CHARACTER_RANDOM_HEX_SECRET_FOR_HS384_SIGNING": f"JWT_SECRET={jwt_sec}",
    "INTERNAL_SERVICE_KEY=CHANGE_ME_STRONG_INTERNAL_SERVICE_KEY": f"INTERNAL_SERVICE_KEY={int_key}",
}
if demo_flag == "true":
    replacements.update({
        "DEMO_ADMIN_PASSWORD=": "DEMO_ADMIN_PASSWORD=Admin@123",
        "DEMO_SALES_PASSWORD=": "DEMO_SALES_PASSWORD=Sales@123",
        "DEMO_SUPPORT_PASSWORD=": "DEMO_SUPPORT_PASSWORD=Support@123",
    })
for k, v in replacements.items():
    text = text.replace(k, v)
Path(env_path).write_text(text, encoding="utf-8")
PY

chmod 600 "${ENV_FILE}"
echo "[bootstrap] Generated secure ${ENV_FILE} (mode 600)."
if [ "${DEMO}" = true ]; then
  echo "[bootstrap] Demo mode ready. Start with:"
  echo "  docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build"
else
  echo "[bootstrap] Normal mode ready. Start with:"
  echo "  docker compose up -d --build"
fi
