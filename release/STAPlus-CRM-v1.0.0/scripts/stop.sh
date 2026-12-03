#!/usr/bin/env bash
set -euo pipefail

# Safely stops STAPlus CRM containers WITHOUT removing persistent data volumes.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

COMPOSE_ARGS=(-f docker-compose.yml)
[ -f docker-compose.demo.yml ] && COMPOSE_ARGS+=(-f docker-compose.demo.yml)

echo "[stop] Stopping STAPlus CRM containers (persistent volumes are preserved)..."
docker compose "${COMPOSE_ARGS[@]}" down
echo "[stop] Stopped cleanly. Data volumes remain intact."
