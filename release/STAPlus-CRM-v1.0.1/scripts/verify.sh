#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"
[ -f "${ROOT_DIR}/.env" ] && set -a && source "${ROOT_DIR}/.env" && set +a

FRONTEND_PORT="${FRONTEND_PORT:-80}"
BASE_URL="http://localhost:${FRONTEND_PORT}"

echo "[verify] Checking Nginx healthz (${BASE_URL}/healthz)..."
curl -sf "${BASE_URL}/healthz" >/dev/null && echo "[PASS] Frontend Nginx healthy"

echo "[verify] Checking Demo login + Leads + AI Lead Scoring + Chat WS ticket..."
TOK="$(curl -sf -X POST "${BASE_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"sales01@crm.example","password":"Sales@123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')"

curl -sf -H "Authorization: Bearer ${TOK}" "${BASE_URL}/api/v1/leads?page=0&size=5" >/dev/null && echo "[PASS] Leads API"
curl -sf -H "Authorization: Bearer ${TOK}" "${BASE_URL}/api/v1/ai/leads/ranking?page=0&size=5" >/dev/null && echo "[PASS] AI Lead Scoring API"
curl -sf -H "Authorization: Bearer ${TOK}" "${BASE_URL}/deals?pgNum=0&pgSize=5" >/dev/null && echo "[PASS] Deals API"
curl -sf -X POST -H "Authorization: Bearer ${TOK}" "${BASE_URL}/api/v1/chat/ws-ticket" >/dev/null && echo "[PASS] Chat WS Ticket API"
echo "[ALL PASS] Release smoke verification succeeded!"
