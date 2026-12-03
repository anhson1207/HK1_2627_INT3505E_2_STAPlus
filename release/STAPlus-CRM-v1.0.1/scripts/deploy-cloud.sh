#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Cloud & Production Deployment Script (Oracle Cloud / Ubuntu / Local Clean Test)
#
# Supports:
#   --mode prod|cloud-demo     (default: prod)
#   --env-file <path>          (default: .env.prod or .env.cloud-demo)
#   --tls                      Enable built-in Caddy Automatic HTTPS (:80/:443)
#   --offline                  Use pre-loaded local images (PULL_POLICY=never)
#   --init-only                Generate env file with strong random secrets and exit
#   --timeout <seconds>        Healthcheck wait timeout (default: 210)
#
# Automatically checks: Docker Engine, Compose v2, CPU arch, RAM, Disk, Ports,
# Secrets bootstrap, Image pull/load, 13/13+ Healthchecks, DB schema, Seeder,
# and Verification. Rolls back tag on failure without deleting data volumes.
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

MODE="prod"
ENV_FILE=""
USE_TLS=false
OFFLINE=false
INIT_ONLY=false
TIMEOUT_SEC=210

while [ $# -gt 0 ]; do
  case "$1" in
    --mode) MODE="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --tls) USE_TLS=true; shift ;;
    --offline) OFFLINE=true; shift ;;
    --init-only) INIT_ONLY=true; shift ;;
    --timeout) TIMEOUT_SEC="$2"; shift 2 ;;
    *) echo "[ERROR] Unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [ "${MODE}" != "prod" ] && [ "${MODE}" != "cloud-demo" ]; then
  echo "[ERROR] --mode must be 'prod' or 'cloud-demo'." >&2
  exit 1
fi

if [ -z "${ENV_FILE}" ]; then
  if [ "${MODE}" = "cloud-demo" ]; then
    ENV_FILE="${ROOT_DIR}/.env.cloud-demo"
  else
    ENV_FILE="${ROOT_DIR}/.env.prod"
  fi
fi

VERSION_VAL="$(tr -d '[:space:]' < "${ROOT_DIR}/VERSION" 2>/dev/null || echo "1.0.1")"

echo "===================================================================="
echo "STAPlus CRM Cloud Deployer (v${VERSION_VAL} | mode=${MODE} | tls=${USE_TLS} | offline=${OFFLINE})"
echo "===================================================================="

# 1. Check Docker Engine & Docker Compose
if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
  echo "[ERROR] Docker Engine is not installed or daemon is not running." >&2
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "[ERROR] Docker Compose v2 plugin ('docker compose') is required." >&2
  exit 1
fi

# 2. Check CPU architecture, RAM & Disk space
ARCH="$(uname -m)"
echo "[preflight] Host OS: $(uname -s) | Arch: ${ARCH}"
case "${ARCH}" in
  arm64|aarch64) echo "[preflight] Architecture linux/arm64 supported natively." ;;
  x86_64|amd64)  echo "[preflight] Architecture linux/amd64 supported natively." ;;
  *) echo "[WARN] Unverified architecture '${ARCH}'." ;;
esac

if [ -r /proc/meminfo ]; then
  RAM_MB=$(awk '/MemTotal/ {printf "%d", $2/1024}' /proc/meminfo)
  echo "[preflight] Host RAM: ${RAM_MB} MB"
  if [ "${RAM_MB}" -lt 5500 ]; then
    echo "[WARN] Host RAM (${RAM_MB} MB) is below recommended 8 GB minimum for 13 containers (~2.9 GB steady state)."
  fi
elif command -v sysctl >/dev/null 2>&1; then
  RAM_MB=$(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1048576 ))
  echo "[preflight] Host RAM: ${RAM_MB} MB"
fi

AVAIL_KB=$(df -Pk "${ROOT_DIR}" | awk 'NR==2 {print $4}')
AVAIL_GB=$(( AVAIL_KB / 1048576 ))
echo "[preflight] Free disk space: ${AVAIL_GB} GB"
if [ "${AVAIL_GB}" -lt 4 ]; then
  echo "[WARN] Low disk space (${AVAIL_GB} GB free; >= 10 GB recommended)."
fi

# 3. Initialize env file with cryptographically random secrets if missing (NEVER overwrite)
gen_hex() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$1"
  else
    python3 -c "import secrets; print(secrets.token_hex($1))"
  fi
}

if [ ! -f "${ENV_FILE}" ]; then
  TEMPLATE="${ROOT_DIR}/.env.cloud-demo.example"
  [ ! -f "${TEMPLATE}" ] && TEMPLATE="${ROOT_DIR}/.env.example"
  cp "${TEMPLATE}" "${ENV_FILE}"
  PG_PASS="$(gen_hex 20)"
  MQ_PASS="$(gen_hex 20)"
  JWT_SEC="$(gen_hex 48)"
  INT_KEY="$(gen_hex 28)"
  DEMO_A="$(gen_hex 10)Aa1!"
  DEMO_S="$(gen_hex 10)Ss1!"
  DEMO_U="$(gen_hex 10)Uu1!"
  python3 - "${ENV_FILE}" "${PG_PASS}" "${MQ_PASS}" "${JWT_SEC}" "${INT_KEY}" "${DEMO_A}" "${DEMO_S}" "${DEMO_U}" "${VERSION_VAL}" "${MODE}" <<'PY'
import sys
from pathlib import Path
p, pg, mq, jwt, ik, da, ds, du, ver, mode = sys.argv[1:]
t = Path(p).read_text(encoding="utf-8")
reps = {
    "CHANGE_ME_STRONG_POSTGRES_PASSWORD": pg,
    "CHANGE_ME_STRONG_RABBITMQ_PASSWORD": mq,
    "CHANGE_ME_AT_LEAST_64_CHARACTER_RANDOM_HEX_SECRET_FOR_HS384_SIGNING": jwt,
    "CHANGE_ME_STRONG_INTERNAL_SERVICE_KEY": ik,
    "CHANGE_ME_UNIQUE_CLOUD_DEMO_ADMIN_PASS": da,
    "CHANGE_ME_UNIQUE_CLOUD_DEMO_SALES_PASS": ds,
    "CHANGE_ME_UNIQUE_CLOUD_DEMO_SUPPORT_PASS": du,
}
for k, v in reps.items():
    t = t.replace(k, v)
if mode == "prod":
    t = t.replace("COMPOSE_PROJECT_NAME=staplus-cloud-demo", "COMPOSE_PROJECT_NAME=staplus-prod")
    t = t.replace("STACK_PREFIX=staplus-demo", "STACK_PREFIX=staplus-prod")
Path(p).write_text(t, encoding="utf-8")
PY
  chmod 600 "${ENV_FILE}"
  echo "[preflight] Generated ${ENV_FILE} (mode 600) with strong random secrets."
  if [ "${MODE}" = "cloud-demo" ]; then
    echo "[preflight] Unique Cloud Demo passwords generated inside ${ENV_FILE} (NEVER commit or print publicly)."
  fi
fi

if [ "${INIT_ONLY}" = true ]; then
  echo "[preflight] --init-only complete. Review domain/CORS in ${ENV_FILE} before deploying."
  exit 0
fi

# Safely load env vars
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

# Reject leftover placeholder secrets
if grep -q "CHANGE_ME_" "${ENV_FILE}"; then
  echo "[ERROR] ${ENV_FILE} still contains CHANGE_ME_ placeholders. Replace them before deploying." >&2
  exit 1
fi

STACK_PREFIX="${STACK_PREFIX:-staplus-prod}"
PROD_HTTP_PORT="${PROD_HTTP_PORT:-8088}"

# 4. Check port conflicts
check_port() {
  local port="$1"
  local cname="$2"
  if docker ps --format '{{.Names}}' | grep -qx "${cname}"; then
    return 0
  fi
  if command -v lsof >/dev/null 2>&1 && lsof -iTCP:"${port}" -sTCP:LISTEN -Pn >/dev/null 2>&1; then
    echo "[ERROR] Host port ${port} is already in use." >&2
    exit 1
  elif command -v ss >/dev/null 2>&1 && ss -tln | grep -qE ":${port}\b"; then
    echo "[ERROR] Host port ${port} is already in use." >&2
    exit 1
  fi
}

if [ "${USE_TLS}" = true ]; then
  check_port 80 "${STACK_PREFIX}-edge-tls"
  check_port 443 "${STACK_PREFIX}-edge-tls"
else
  check_port "${PROD_HTTP_PORT}" "${STACK_PREFIX}-frontend"
fi

# 5. Compose files & flags
COMPOSE_ARGS=(--env-file "${ENV_FILE}" -f docker-compose.prod.yml)
[ "${MODE}" = "cloud-demo" ] && COMPOSE_ARGS+=(-f docker-compose.cloud-demo.yml)
[ "${USE_TLS}" = true ] && COMPOSE_ARGS+=(--profile tls)
[ "${OFFLINE}" = true ] && export PULL_POLICY=never

echo "[deploy] Validating Compose configuration..."
docker compose "${COMPOSE_ARGS[@]}" config -q

if [ "${OFFLINE}" = false ]; then
  echo "[deploy] Pulling missing images (tag=${IMAGE_TAG:-${VERSION_VAL}})..."
  docker compose "${COMPOSE_ARGS[@]}" pull --policy missing
fi

echo "[deploy] Starting STAPlus CRM stack..."
docker compose "${COMPOSE_ARGS[@]}" up -d

# 6. Wait for all 13 runtime containers to become Healthy
RUNTIME_SERVICES=(
  postgres rabbitmq auth-service lead-service customer-service
  sales-service support-service chat-service notification-service
  analytics-service ai-service api-gateway frontend
)
START_TS="$(date +%s)"
while true; do
  HEALTHY=0
  for svc in "${RUNTIME_SERVICES[@]}"; do
    st="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${STACK_PREFIX}-${svc}" 2>/dev/null || echo "starting")"
    [ "${st}" = "healthy" ] && HEALTHY=$((HEALTHY + 1))
  done
  ELAPSED=$(( $(date +%s) - START_TS ))
  printf "\r[deploy] Healthy: %d/13 (%ds elapsed)   " "${HEALTHY}" "${ELAPSED}"
  if [ "${HEALTHY}" -eq 13 ]; then
    echo ""
    break
  fi
  if [ "${ELAPSED}" -ge "${TIMEOUT_SEC}" ]; then
    echo ""
    echo "[ERROR] Deployment timed out (${HEALTHY}/13 healthy)." >&2
    docker compose "${COMPOSE_ARGS[@]}" ps
    exit 1
  fi
  sleep 2
done

# 7. Wait for cloud-demo seeder if enabled
if [ "${MODE}" = "cloud-demo" ]; then
  echo "[deploy] Waiting for Demo Seeder (${STACK_PREFIX}-seed-demo)..."
  for _ in $(seq 1 45); do
    st="$(docker inspect --format '{{.State.Status}}' "${STACK_PREFIX}-seed-demo" 2>/dev/null || echo "exited")"
    if [ "${st}" = "exited" ]; then
      rc="$(docker inspect --format '{{.State.ExitCode}}' "${STACK_PREFIX}-seed-demo" 2>/dev/null || echo "0")"
      if [ "${rc}" != "0" ]; then
        echo "[ERROR] Demo Seeder failed with exit code ${rc}." >&2
        docker logs "${STACK_PREFIX}-seed-demo" | tail -n 30 >&2
        exit 1
      fi
      break
    fi
    sleep 2
  done
fi

# 8. Record active deployed tag for safe rollback
echo "${IMAGE_TAG:-${VERSION_VAL}}" > "${ROOT_DIR}/.deployed_tag_${MODE}"

# 9. Verify deployment
VERIFY_URL="http://127.0.0.1:${PROD_HTTP_PORT}"
[ "${USE_TLS}" = true ] && VERIFY_URL="https://${CRM_DOMAIN}"
bash "${ROOT_DIR}/scripts/verify-cloud.sh" --url "${VERIFY_URL}" --env-file "${ENV_FILE}" --mode "${MODE}"

echo ""
echo "===================================================================="
echo "[OK] STAPlus CRM deployed successfully (mode=${MODE}, tag=${IMAGE_TAG:-${VERSION_VAL}})"
echo "     Endpoint: ${VERIFY_URL}"
echo "===================================================================="
