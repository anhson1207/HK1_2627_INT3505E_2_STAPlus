#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Cloud & Production Verification Script
# Verifies health endpoint, HTTP security headers, DB migrations/tables,
# non-exposure of internal services, and (in cloud-demo mode) full login + AI + WS.
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
URL="http://127.0.0.1:8088"
ENV_FILE=""
MODE="prod"

while [ $# -gt 0 ]; do
  case "$1" in
    --url) URL="$2"; shift 2 ;;
    --env-file) ENV_FILE="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    *) echo "[ERROR] Unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [ -n "${ENV_FILE}" ] && [ -f "${ENV_FILE}" ]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

STACK_PREFIX="${STACK_PREFIX:-staplus-prod}"

echo "[verify-cloud] Probing ${URL}/healthz..."
curl -fsS "${URL}/healthz" | grep -q "ok"
echo "[PASS] Healthz endpoint OK"

echo "[verify-cloud] Checking security headers & Server header hiding..."
HDRS="$(curl -fsSI "${URL}/")"
echo "${HDRS}" | grep -qi "x-content-type-options: nosniff"
echo "${HDRS}" | grep -qi "x-frame-options: SAMEORIGIN"
if echo "${HDRS}" | grep -qiE "^server:.*nginx/[0-9]"; then
  echo "[FAIL] Nginx version leaked in Server header!" >&2
  exit 1
fi
echo "[PASS] Security headers present & Server version hidden"

echo "[verify-cloud] Checking PostgreSQL schemas (crm_db, sales_db, chat_db)..."
for db_tbl in "crm_db:users" "crm_db:leads" "sales_db:deals" "sales_db:tickets" "chat_db:chat_conversations"; do
  db="${db_tbl%%:*}"
  tbl="${db_tbl##*:}"
  docker exec "${STACK_PREFIX}-postgres" psql -U "${POSTGRES_USER:-postgres}" -d "${db}" -t -A -c "SELECT to_regclass('public.${tbl}');" | grep -q "${tbl}"
done
echo "[PASS] All 3 PostgreSQL databases & core tables verified"

echo "[verify-cloud] Checking internal services are NOT published to host..."
for internal_svc in postgres rabbitmq api-gateway auth-service lead-service customer-service sales-service support-service chat-service notification-service analytics-service ai-service; do
  ports="$(docker port "${STACK_PREFIX}-${internal_svc}" 2>/dev/null || true)"
  if [ -n "${ports}" ]; then
    echo "[FAIL] Internal service ${STACK_PREFIX}-${internal_svc} exposes host ports: ${ports}" >&2
    exit 1
  fi
done
echo "[PASS] Zero internal services expose host ports (only frontend/edge-tls exposed)"

if [ "${MODE}" = "cloud-demo" ] && [ -n "${DEMO_SALES_PASSWORD:-}" ]; then
  echo "[verify-cloud] Running Cloud Demo login + Leads + AI + Chat WS ticket smoke check..."
  TOK="$(curl -fsS -X POST "${URL}/api/v1/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"sales01@crm.example\",\"password\":\"${DEMO_SALES_PASSWORD}\"}" \
    | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')"
  curl -fsS -H "Authorization: Bearer ${TOK}" "${URL}/api/v1/leads?page=0&size=3" >/dev/null
  curl -fsS -H "Authorization: Bearer ${TOK}" "${URL}/api/v1/ai/leads/ranking?page=0&size=3" >/dev/null
  curl -fsS -H "Authorization: Bearer ${TOK}" "${URL}/deals?pgNum=0&pgSize=3" >/dev/null
  curl -fsS -X POST -H "Authorization: Bearer ${TOK}" "${URL}/api/v1/chat/ws-ticket" | grep -q '"ticket"'
  echo "[PASS] Cloud Demo Auth, Leads, AI Lead Scoring, Deals & Chat WS Ticket verified!"
fi

echo "[ALL PASS] Cloud deployment verification succeeded!"
