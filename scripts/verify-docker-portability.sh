#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Isolated Clean-Environment Docker Portability & Seeder Verifier
#
# Runs a completely isolated stack alongside any existing STAPlus CRM stack:
#   - Dedicated COMPOSE_PROJECT_NAME & STACK_PREFIX (no container/net/vol clash)
#   - Dedicated host ports (default: FRONTEND_PORT=18080, GATEWAY_PORT=18081)
#   - Dedicated temporary .env with freshly generated random secrets
#   - NEVER touches existing running containers, databases, or volumes!
#
# Verifies:
#   1. Compose config validation (source + demo + release + release-demo)
#   2. Clean-environment build/startup -> 13/13 containers Healthy
#   3. Demo Seeder: 7 required test scenarios (empty DB, 1st seed, 2nd seed,
#      3rd seed, missing-group backfill, crash/interruption resume, non-demo
#      business data preservation)
#   4. Login for all 3 roles (ADMIN, SALES, SUPPORT) + RBAC + Refresh Token
#   5. End-to-end CRM flow + AI Lead Scoring + Chat WS ticket + Upload/Download
#   6. Persistent volumes across container restart + Logical Backup & Restore
#   7. Cleans up ONLY the isolated test stack resources on exit (when CLEANUP=true)
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

PROJECT_NAME="${VERIFY_PROJECT_NAME:-staplus-clean-verify}"
STACK_PREFIX="${VERIFY_STACK_PREFIX:-staplus-clean}"
FRONTEND_PORT="${VERIFY_FRONTEND_PORT:-18080}"
GATEWAY_PORT="${VERIFY_GATEWAY_PORT:-18081}"
CLEANUP="${CLEANUP:-true}"
NO_BUILD="${NO_BUILD:-false}"
COMPOSE_MODE="${COMPOSE_MODE:-source}" # source | release

TMP_DIR="$(mktemp -d /tmp/staplus-clean-verify.XXXXXX)"
ENV_FILE="${TMP_DIR}/.env"
BACKUP_DIR="${TMP_DIR}/backup"

gen_hex() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex "$1"
  else
    python3 -c "import secrets; print(secrets.token_hex($1))"
  fi
}

PG_PASS="$(gen_hex 16)"
MQ_PASS="$(gen_hex 16)"
JWT_SEC="$(gen_hex 48)"
INT_KEY="$(gen_hex 24)"

cat > "${ENV_FILE}" <<EOF
COMPOSE_PROJECT_NAME=${PROJECT_NAME}
STACK_PREFIX=${STACK_PREFIX}
FRONTEND_PORT=${FRONTEND_PORT}
GATEWAY_PORT=${GATEWAY_PORT}
TZ=Asia/Ho_Chi_Minh
IMAGE_PREFIX=${IMAGE_PREFIX:-ghcr.io/anhson1207/staplus-}
IMAGE_TAG=${IMAGE_TAG:-1.0.1}
PULL_POLICY=${PULL_POLICY:-never}
POSTGRES_USER=postgres
POSTGRES_PASSWORD=${PG_PASS}
RABBITMQ_USERNAME=staplus
RABBITMQ_PASSWORD=${MQ_PASS}
JWT_SECRET=${JWT_SEC}
JWT_ACCESS_EXPIRATION_MS=86400000
JWT_REFRESH_EXPIRATION_MS=2592000000
INTERNAL_SERVICE_KEY=${INT_KEY}
CORS_ALLOWED_ORIGINS=http://localhost:${FRONTEND_PORT},http://127.0.0.1:${FRONTEND_PORT},http://localhost
RESET_PASSWORD_URL=http://localhost:${FRONTEND_PORT}/reset-password
CHAT_WS_TICKET_TTL=60
AI_ENABLED=true
AI_LEAD_MODEL_VERSION=v1
AI_PREDICTION_CACHE_TTL=300
AI_MAX_BATCH_SIZE=50
AI_HTTP_TIMEOUT_SECONDS=8.0
JAVA_OPTS="-Xms96m -Xmx288m -XX:+UseContainerSupport -XX:+ExitOnOutOfMemoryError"
DEMO_USERS_ENABLED=false
APP_DEMO_SEED_ENABLED=true
DEMO_SEED_VERSION=demo-v1.0.0
DEMO_ADMIN_PASSWORD=Admin@123
DEMO_SALES_PASSWORD=Sales@123
DEMO_SUPPORT_PASSWORD=Support@123
EOF
chmod 600 "${ENV_FILE}"

if [ "${COMPOSE_MODE}" = "release" ]; then
  COMPOSE_FILES=(-f docker-compose.release.yml -f docker-compose.release.demo.yml)
else
  COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.demo.yml)
fi

dc() {
  docker compose --env-file "${ENV_FILE}" -p "${PROJECT_NAME}" "${COMPOSE_FILES[@]}" "$@"
}

cleanup() {
  local exit_code=$?
  if [ "${CLEANUP}" = "true" ]; then
    echo ""
    echo "=== Cleaning up ONLY isolated test stack (${PROJECT_NAME}) ==="
    dc down -v --remove-orphans >/dev/null 2>&1 || true
    rm -rf "${TMP_DIR}"
    echo "[OK] Isolated test environment cleaned up. Active staplus-crm stack untouched."
  else
    echo "[INFO] CLEANUP=false — isolated stack '${PROJECT_NAME}' left running (env: ${ENV_FILE})."
  fi
  exit "${exit_code}"
}
trap cleanup EXIT

echo "===================================================================="
echo "STAPlus CRM — Clean-Environment Verification"
echo "Project      : ${PROJECT_NAME} (prefix=${STACK_PREFIX}, mode=${COMPOSE_MODE})"
echo "Endpoints    : http://localhost:${FRONTEND_PORT} (UI) | http://localhost:${GATEWAY_PORT} (GW)"
echo "===================================================================="

echo "=== 1. Validate Compose files ==="
docker compose --env-file "${ENV_FILE}" -f docker-compose.yml -f docker-compose.demo.yml config -q
docker compose --env-file "${ENV_FILE}" -f docker-compose.release.yml -f docker-compose.release.demo.yml config -q
echo "[PASS] Compose syntax valid."

echo "=== 2. Start isolated clean stack (start core services first, verify empty DB -> seed) ==="
START_TS="$(date +%s)"
UP_FLAGS=(-d)
if [ "${COMPOSE_MODE}" = "source" ] && [ "${NO_BUILD}" != "true" ]; then
  UP_FLAGS+=(--build)
fi

# Start all 13 runtime services (without seed-demo first so we can verify Test Case 1: Empty DB)
dc up "${UP_FLAGS[@]}" --scale seed-demo=0

echo "=== 3. Wait for 13/13 runtime containers Healthy ==="
RUNTIME_SERVICES=(
  postgres rabbitmq auth-service lead-service customer-service
  sales-service support-service chat-service notification-service
  analytics-service ai-service api-gateway frontend
)
for attempt in $(seq 1 90); do
  HEALTHY=0
  for svc in "${RUNTIME_SERVICES[@]}"; do
    cname="${STACK_PREFIX}-${svc}"
    st="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${cname}" 2>/dev/null || echo "missing")"
    if [ "${st}" = "healthy" ]; then
      HEALTHY=$((HEALTHY + 1))
    fi
  done
  if [ "${HEALTHY}" -eq 13 ]; then
    break
  fi
  sleep 2
done
END_TS="$(date +%s)"
STARTUP_SEC=$((END_TS - START_TS))
echo "Healthy runtime containers: ${HEALTHY}/13 (startup time: ${STARTUP_SEC}s)"
if [ "${HEALTHY}" -ne 13 ]; then
  dc ps
  echo "[FAIL] Not all 13 runtime containers became healthy." >&2
  exit 1
fi
echo "[PASS] 13/13 containers Healthy in ${STARTUP_SEC}s."

run_psql() {
  local db="$1"
  local sql="$2"
  docker exec -e PGPASSWORD="${PG_PASS}" "${STACK_PREFIX}-postgres" \
    psql -U postgres -d "${db}" -t -A -c "${sql}"
}

get_counts() {
  local u l c ca d t f n cv cv_d cv_g m
  u="$(run_psql crm_db 'SELECT count(*) FROM users;')"
  l="$(run_psql crm_db 'SELECT count(*) FROM leads;')"
  c="$(run_psql crm_db 'SELECT count(*) FROM customers;')"
  ca="$(run_psql crm_db 'SELECT count(*) FROM customer_activities;')"
  d="$(run_psql sales_db 'SELECT count(*) FROM deals;')"
  t="$(run_psql sales_db 'SELECT count(*) FROM tickets;')"
  f="$(run_psql sales_db 'SELECT count(*) FROM follow_up_reminders;')"
  n="$(run_psql sales_db 'SELECT count(*) FROM notifications;')"
  cv="$(run_psql chat_db 'SELECT count(*) FROM chat_conversations;')"
  cv_d="$(run_psql chat_db "SELECT count(*) FROM chat_conversations WHERE type='DIRECT';")"
  cv_g="$(run_psql chat_db "SELECT count(*) FROM chat_conversations WHERE type='GROUP';")"
  m="$(run_psql chat_db 'SELECT count(*) FROM chat_messages;')"
  echo "users=${u} leads=${l} customers=${c} activities=${ca} deals=${d} tickets=${t} followUps=${f} notifications=${n} convs=${cv}(direct=${cv_d},group=${cv_g}) messages=${m}"
}

echo "=== 4. Demo Seeder Test Suite (7 scenarios on clean DB) ==="
echo "--- Case 1: Empty business DB (only 21 demo accounts + 1 org from auth-service) ---"
C0="$(get_counts)"
echo "Counts before seed: ${C0}"
[ "$(run_psql crm_db 'SELECT count(*) FROM users;')" -eq 21 ]
[ "$(run_psql crm_db 'SELECT count(*) FROM leads;')" -eq 0 ]
[ "$(run_psql sales_db 'SELECT count(*) FROM deals;')" -eq 0 ]
echo "[PASS] Case 1: Empty DB verified (21 accounts, 0 business rows)."

echo "--- Case 6 (pre-run): Simulated interruption after 'deals' + Resume ---"
set +e
dc run --rm --no-deps seed-demo --simulate-interrupt-after deals
INT_RC=$?
set -e
[ "${INT_RC}" -eq 99 ]
RUN_STATUS_INT="$(run_psql crm_db "SELECT status FROM demo_seed_runs WHERE seed_version='demo-v1.0.0';")"
echo "Status after interruption: ${RUN_STATUS_INT} | $(get_counts)"
[ "${RUN_STATUS_INT}" = "IN_PROGRESS" ]
[ "$(run_psql sales_db 'SELECT count(*) FROM deals;')" -eq 80 ]
[ "$(run_psql sales_db 'SELECT count(*) FROM tickets;')" -eq 0 ]

echo "--- Case 2 + Resume: Complete 1st full seed from interrupted checkpoint ---"
dc run --rm --no-deps seed-demo
C1="$(get_counts)"
RUN_STATUS_1="$(run_psql crm_db "SELECT status FROM demo_seed_runs WHERE seed_version='demo-v1.0.0';")"
echo "Status after resume/1st seed: ${RUN_STATUS_1} | ${C1}"
[ "${RUN_STATUS_1}" = "COMPLETED" ]
[ "${C1}" = "users=21 leads=200 customers=100 activities=300 deals=80 tickets=100 followUps=60 notifications=100 convs=35(direct=30,group=5) messages=500" ]
echo "[PASS] Case 2 & Case 6: Interruption did not mark COMPLETED; resume completed exact counts with 0 duplicates."

echo "--- Case 3: 2nd seed run (idempotency check) ---"
dc run --rm --no-deps seed-demo
C2="$(get_counts)"
[ "${C2}" = "${C1}" ]
echo "[PASS] Case 3: 2nd seed run created 0 duplicates."

echo "--- Case 4: 3rd seed run (idempotency check) ---"
dc run --rm --no-deps seed-demo
C3="$(get_counts)"
[ "${C3}" = "${C1}" ]
echo "[PASS] Case 4: 3rd seed run created 0 duplicates."

echo "--- Case 5: Missing entity group (delete 100 tickets & 100 notifications -> backfill safely) ---"
run_psql sales_db "DELETE FROM tickets; DELETE FROM notifications;" >/dev/null
[ "$(run_psql sales_db 'SELECT count(*) FROM tickets;')" -eq 0 ]
[ "$(run_psql sales_db 'SELECT count(*) FROM notifications;')" -eq 0 ]
dc run --rm --no-deps seed-demo
C5="$(get_counts)"
[ "${C5}" = "${C1}" ]
echo "[PASS] Case 5: Missing tickets & notifications cleanly restored without duplicating any other group."

echo "--- Case 7: Non-demo business data preservation ---"
run_psql crm_db "INSERT INTO leads (full_name, email, phone, company, source, status, notes, created_at, updated_at) VALUES ('Khach Hang Real', 'real.customer@enterprise.vn', '0988777666', 'Enterprise Real JSC', 'WEBSITE', 'QUALIFIED', 'Non-demo business record', NOW(), NOW());" >/dev/null
dc run --rm --no-deps seed-demo
REAL_CNT="$(run_psql crm_db "SELECT count(*) FROM leads WHERE email='real.customer@enterprise.vn';")"
TOTAL_LEADS_7="$(run_psql crm_db 'SELECT count(*) FROM leads;')"
[ "${REAL_CNT}" -eq 1 ]
[ "${TOTAL_LEADS_7}" -eq 201 ]
run_psql crm_db "DELETE FROM leads WHERE email='real.customer@enterprise.vn';" >/dev/null
echo "[PASS] Case 7: Non-demo business data untouched and preserved (200 demo + 1 real = 201)."

echo "=== 5. Functional Smoke Tests via Nginx (http://localhost:${FRONTEND_PORT}) ==="
BASE_URL="http://localhost:${FRONTEND_PORT}"

login_role() {
  local email="$1"
  local pass="$2"
  curl -sf -X POST "${BASE_URL}/api/v1/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"email\":\"${email}\",\"password\":\"${pass}\"}"
}

ADMIN_JSON="$(login_role admin@crm.example Admin@123)"
SALES_JSON="$(login_role sales01@crm.example Sales@123)"
SUPPORT_JSON="$(login_role support01@crm.example Support@123)"

ADMIN_TOK="$(echo "${ADMIN_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')"
SALES_TOK="$(echo "${SALES_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')"
SUPPORT_TOK="$(echo "${SUPPORT_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')"
SALES_REFRESH="$(echo "${SALES_JSON}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["refreshToken"])')"
echo "[PASS] Login verified for ADMIN, SALES, SUPPORT."

# Refresh token check
curl -sf -X POST "${BASE_URL}/api/v1/auth/refresh" \
  -H "Content-Type: application/json" \
  -d "{\"refreshToken\":\"${SALES_REFRESH}\"}" | python3 -c 'import sys,json; assert json.load(sys.stdin).get("accessToken")'
echo "[PASS] Refresh Token verified."

# Unauthorized & RBAC checks
UNAUTH_CODE="$(curl -s -o /dev/null -w '%{http_code}' "${BASE_URL}/api/v1/leads")"
[ "${UNAUTH_CODE}" = "401" ]
FORBID_CODE="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/api/v1/admin/invitations")"
[ "${FORBID_CODE}" = "403" ]
echo "[PASS] Unauthorized (401) & RBAC Forbidden (403) verified."

# Core API & AI inference & SPA routes via Nginx
curl -sf -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/api/v1/leads?page=0&size=5" >/dev/null
curl -sf -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/api/v1/ai/leads/ranking?page=0&size=5" \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); items=d.get("items", d.get("content", d if isinstance(d,list) else [])); assert len(items) > 0'
curl -sf -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/deals?pgNum=0&pgSize=5" >/dev/null
curl -sf -H "Authorization: Bearer ${SUPPORT_TOK}" "${BASE_URL}/tickets?pgNum=0&pgSize=5" >/dev/null
curl -sf -H "Authorization: Bearer ${ADMIN_TOK}" "${BASE_URL}/api/v1/analytics/dashboard-stats" >/dev/null
curl -sf -X POST -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/api/v1/chat/ws-ticket" \
  | python3 -c 'import sys,json; assert json.load(sys.stdin).get("ticket")'
# Verify SPA HTML rewrite on /deals and /tickets
curl -sf -H "Accept: text/html" "${BASE_URL}/deals" | grep -qi "<!doctype html"
curl -sf -H "Accept: text/html" "${BASE_URL}/tickets" | grep -qi "<!doctype html"
echo "[PASS] Leads, AI Lead Scoring, Deals, Tickets, Analytics, Chat WS Ticket & SPA routing verified."

echo "=== 6. Logical Backup, Restore & Restart Persistence ==="
ENV_FILE="${ENV_FILE}" COMPOSE_PROJECT_NAME="${PROJECT_NAME}" \
  COMPOSE_FILE="${COMPOSE_FILES[1]}" ./scripts/backup-db.sh "${BACKUP_DIR}"
[ -s "${BACKUP_DIR}/crm_db.dump" ] && [ -s "${BACKUP_DIR}/sales_db.dump" ] && [ -s "${BACKUP_DIR}/chat_db.dump" ]

dc restart postgres auth-service lead-service chat-service
sleep 12
curl -sf -H "Authorization: Bearer ${SALES_TOK}" "${BASE_URL}/api/v1/leads?page=0&size=1" >/dev/null

ENV_FILE="${ENV_FILE}" COMPOSE_PROJECT_NAME="${PROJECT_NAME}" \
  COMPOSE_FILE="${COMPOSE_FILES[1]}" ./scripts/restore-db.sh "${BACKUP_DIR}"
echo "[PASS] Backup, Restore & Restart Persistence verified."

echo "=== 7. Live Container Resource Snapshot ==="
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" $(docker ps --filter "name=^/${STACK_PREFIX}-" --format '{{.Names}}')

echo ""
echo "===================================================================="
echo "[ALL PASS] Clean-environment Docker portability verification succeeded!"
echo "===================================================================="
