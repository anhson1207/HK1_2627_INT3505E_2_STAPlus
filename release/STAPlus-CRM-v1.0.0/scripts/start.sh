#!/usr/bin/env bash
set -euo pipefail

# STAPlus CRM — Release Launcher (macOS / Linux)
# Usage:
#   bash scripts/start.sh            # Normal mode (no demo data)
#   bash scripts/start.sh --demo     # Demo mode (21 accounts + full demo business data)
#   bash scripts/start.sh --offline  # Use pre-loaded local images (PULL_POLICY=never)

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

DEMO=false
OFFLINE=false
SKIP_PULL=false
TIMEOUT_SEC=180

for arg in "$@"; do
  case "$arg" in
    --demo) DEMO=true ;;
    --offline) OFFLINE=true; SKIP_PULL=true ;;
    --no-pull) SKIP_PULL=true ;;
    *) echo "Unknown option: $arg (supported: --demo, --offline, --no-pull)" >&2; exit 1 ;;
  esac
done

echo "===================================================================="
echo "STAPlus CRM Release Launcher (v$(cat VERSION 2>/dev/null || echo 1.0.0))"
echo "===================================================================="

# 1. Check Docker Engine
if ! command -v docker >/dev/null 2>&1; then
  echo "[ERROR] Docker CLI not found. Install Docker Desktop / Docker Engine first." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "[ERROR] Docker daemon is not running. Start Docker Desktop / Docker service and retry." >&2
  exit 1
fi

# 2. Check Docker Compose v2+
if ! docker compose version >/dev/null 2>&1; then
  echo "[ERROR] Docker Compose plugin ('docker compose') not available." >&2
  exit 1
fi

# 3. Bootstrap .env if missing (NEVER overwrites an existing .env)
if [ ! -f "${ROOT_DIR}/.env" ]; then
  if [ "${DEMO}" = true ]; then
    bash "${ROOT_DIR}/scripts/bootstrap.sh" --demo
  else
    bash "${ROOT_DIR}/scripts/bootstrap.sh"
  fi
else
  echo "[start] Using existing .env (secrets preserved)."
fi

set -a
# shellcheck disable=SC1091
source "${ROOT_DIR}/.env"
set +a

FRONTEND_PORT="${FRONTEND_PORT:-80}"
GATEWAY_PORT="${GATEWAY_PORT:-8080}"
STACK_PREFIX="${STACK_PREFIX:-staplus}"

# 4. Check host port conflicts (ignore if already bound by this stack's own containers)
check_port() {
  local port="$1"
  local cname="$2"
  if docker ps --format '{{.Names}}' | grep -qx "${cname}"; then
    return 0
  fi
  if command -v lsof >/dev/null 2>&1 && lsof -iTCP:"${port}" -sTCP:LISTEN -Pn >/dev/null 2>&1; then
    echo "[ERROR] Host port ${port} is already in use by another process. Set a different port in .env and retry." >&2
    exit 1
  elif command -v ss >/dev/null 2>&1 && ss -tln | grep -qE ":${port}\b"; then
    echo "[ERROR] Host port ${port} is already in use by another process. Set a different port in .env and retry." >&2
    exit 1
  fi
}
check_port "${FRONTEND_PORT}" "${STACK_PREFIX}-frontend"
check_port "${GATEWAY_PORT}" "${STACK_PREFIX}-api-gateway"

COMPOSE_ARGS=(-f docker-compose.yml)
if [ "${DEMO}" = true ]; then
  COMPOSE_ARGS+=(-f docker-compose.demo.yml)
fi

if [ "${OFFLINE}" = true ]; then
  export PULL_POLICY=never
fi

# 5. Pull images if not offline and not already present locally
if [ "${SKIP_PULL}" = false ]; then
  echo "[start] Checking/pulling Docker images (if GHCR package is private, run: docker login ghcr.io)..."
  if ! docker compose "${COMPOSE_ARGS[@]}" pull --policy missing; then
    echo "[ERROR] Failed to pull images from registry." >&2
    echo "        If using private GHCR packages, authenticate first:" >&2
    echo "          echo <GHCR_TOKEN> | docker login ghcr.io -u <GITHUB_USERNAME> --password-stdin" >&2
    echo "        Or for pre-loaded local / offline images, re-run with: bash scripts/start.sh --offline" >&2
    exit 1
  fi
fi

# 6. Start services
echo "[start] Starting STAPlus CRM containers..."
docker compose "${COMPOSE_ARGS[@]}" up -d

# 7. Monitor healthcheck with timeout
RUNTIME_SERVICES=(
  postgres rabbitmq auth-service lead-service customer-service
  sales-service support-service chat-service notification-service
  analytics-service ai-service api-gateway frontend
)
echo "[start] Waiting for 13 runtime services to become healthy (timeout=${TIMEOUT_SEC}s)..."
START_TS="$(date +%s)"
while true; do
  HEALTHY=0
  for svc in "${RUNTIME_SERVICES[@]}"; do
    st="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${STACK_PREFIX}-${svc}" 2>/dev/null || echo "starting")"
    [ "${st}" = "healthy" ] && HEALTHY=$((HEALTHY + 1))
  done
  ELAPSED=$(( $(date +%s) - START_TS ))
  printf "\r[start] Healthy: %d/13 (%ds elapsed)   " "${HEALTHY}" "${ELAPSED}"
  if [ "${HEALTHY}" -eq 13 ]; then
    echo ""
    break
  fi
  if [ "${ELAPSED}" -ge "${TIMEOUT_SEC}" ]; then
    echo ""
    echo "[ERROR] Timed out waiting for services to become healthy (${HEALTHY}/13)." >&2
    docker compose "${COMPOSE_ARGS[@]}" ps
    exit 1
  fi
  sleep 2
done

if [ "${DEMO}" = true ]; then
  echo "[start] Waiting for Demo Seeder to finish..."
  for _ in $(seq 1 45); do
    st="$(docker inspect --format '{{.State.Status}}' "${STACK_PREFIX}-seed-demo" 2>/dev/null || echo "exited")"
    if [ "${st}" = "exited" ]; then
      rc="$(docker inspect --format '{{.State.ExitCode}}' "${STACK_PREFIX}-seed-demo" 2>/dev/null || echo "0")"
      if [ "${rc}" != "0" ]; then
        echo "[ERROR] Demo Seeder exited with code ${rc}. Logs:" >&2
        docker logs "${STACK_PREFIX}-seed-demo" | tail -n 30 >&2
        exit 1
      fi
      break
    fi
    sleep 2
  done
fi

echo ""
echo "===================================================================="
echo "[OK] STAPlus CRM is UP and HEALTHY (13/13 services)!"
echo "  Web UI      : http://localhost:${FRONTEND_PORT}"
echo "  API Gateway : http://localhost:${GATEWAY_PORT}"
if [ "${DEMO}" = true ]; then
  echo ""
  echo "  Demo Accounts (Công ty Thương mại CRM):"
  echo "    ADMIN   : admin@crm.example     / ${DEMO_ADMIN_PASSWORD:-Admin@123}"
  echo "    SALES   : sales01@crm.example   / ${DEMO_SALES_PASSWORD:-Sales@123}  (sales01..sales10)"
  echo "    SUPPORT : support01@crm.example / ${DEMO_SUPPORT_PASSWORD:-Support@123} (support01..support10)"
fi
echo "===================================================================="
