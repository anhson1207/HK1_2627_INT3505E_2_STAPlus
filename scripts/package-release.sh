#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# STAPlus CRM — Standalone Release Package Builder (Zero Source Code)
# Produces:
#   release/STAPlus-CRM-v<VERSION>/
#   release/STAPlus-CRM-v<VERSION>.zip
# =============================================================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION_VAL="$(tr -d '[:space:]' < "${ROOT_DIR}/VERSION" 2>/dev/null || echo "1.0.0")"

while [ $# -gt 0 ]; do
  case "$1" in
    --version) VERSION_VAL="$2"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

PKG_NAME="STAPlus-CRM-v${VERSION_VAL}"
OUT_DIR="${ROOT_DIR}/release/${PKG_NAME}"
ZIP_PATH="${ROOT_DIR}/release/${PKG_NAME}.zip"

rm -rf "${OUT_DIR}" "${ZIP_PATH}"
mkdir -p "${OUT_DIR}/scripts" "${OUT_DIR}/docker/postgres" "${OUT_DIR}/docker/tls" "${OUT_DIR}/checksums"

# 1. Core runtime compose & init assets (zero backend/ or frontend/ source code)
cp "${ROOT_DIR}/docker-compose.release.yml" "${OUT_DIR}/docker-compose.yml"
cp "${ROOT_DIR}/docker-compose.release.demo.yml" "${OUT_DIR}/docker-compose.demo.yml"
cp "${ROOT_DIR}/docker-compose.prod.yml" "${OUT_DIR}/docker-compose.prod.yml"
cp "${ROOT_DIR}/docker-compose.cloud-demo.yml" "${OUT_DIR}/docker-compose.cloud-demo.yml"
cp "${ROOT_DIR}/.env.example" "${OUT_DIR}/.env.example"
cp "${ROOT_DIR}/.env.cloud-demo.example" "${OUT_DIR}/.env.cloud-demo.example"
cp "${ROOT_DIR}/VERSION" "${OUT_DIR}/VERSION"
cp "${ROOT_DIR}/docker/postgres/init-databases.sh" "${OUT_DIR}/docker/postgres/init-databases.sh"
cp "${ROOT_DIR}/docker/tls/Caddyfile" "${OUT_DIR}/docker/tls/Caddyfile"
cp "${ROOT_DIR}/scripts/bootstrap.sh" "${OUT_DIR}/scripts/bootstrap.sh"
cp "${ROOT_DIR}/scripts/bootstrap.ps1" "${OUT_DIR}/scripts/bootstrap.ps1"
cp "${ROOT_DIR}/scripts/backup-db.sh" "${OUT_DIR}/scripts/backup-db.sh"
cp "${ROOT_DIR}/scripts/restore-db.sh" "${OUT_DIR}/scripts/restore-db.sh"
cp "${ROOT_DIR}/scripts/deploy-cloud.sh" "${OUT_DIR}/scripts/deploy-cloud.sh"
cp "${ROOT_DIR}/scripts/update-cloud.sh" "${OUT_DIR}/scripts/update-cloud.sh"
cp "${ROOT_DIR}/scripts/rollback-cloud.sh" "${OUT_DIR}/scripts/rollback-cloud.sh"
cp "${ROOT_DIR}/scripts/verify-cloud.sh" "${OUT_DIR}/scripts/verify-cloud.sh"
cp "${ROOT_DIR}/scripts/backup-cloud.sh" "${OUT_DIR}/scripts/backup-cloud.sh"

# 2. Release start.sh (macOS / Linux)
cat > "${OUT_DIR}/scripts/start.sh" <<'EOF'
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
EOF

# 3. Release stop.sh (macOS / Linux)
cat > "${OUT_DIR}/scripts/stop.sh" <<'EOF'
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
EOF

# 4. Release start.ps1 (Windows PowerShell)
cat > "${OUT_DIR}/scripts/start.ps1" <<'EOF'
<#
.SYNOPSIS
    STAPlus CRM — Windows PowerShell Release Launcher
.EXAMPLE
    .\scripts\start.ps1
    .\scripts\start.ps1 -Demo
    .\scripts\start.ps1 -Demo -Offline
#>
param(
    [switch]$Demo,
    [switch]$Offline,
    [switch]$NoPull,
    [int]$TimeoutSec = 180
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

Write-Host "===================================================================="
Write-Host "STAPlus CRM Release Launcher (Windows PowerShell)"
Write-Host "===================================================================="

# 1. Check Docker & Docker Compose
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker CLI not found. Install Docker Desktop for Windows (WSL2 backend) first."
    exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker daemon is not running. Start Docker Desktop and retry."
    exit 1
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Compose v2+ plugin not available."
    exit 1
}

# 2. Bootstrap .env if missing (never overwrites existing .env)
$EnvFile = Join-Path $RootDir ".env"
if (-not (Test-Path $EnvFile)) {
    if ($Demo) {
        & (Join-Path $PSScriptRoot "bootstrap.ps1") -Demo
    } else {
        & (Join-Path $PSScriptRoot "bootstrap.ps1")
    }
} else {
    Write-Host "[start] Using existing .env (secrets preserved)."
}

# Load .env variables into process scope
$EnvVars = @{}
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
        $EnvVars[$matches[1].Trim()] = $matches[2].Trim()
    }
}
$FrontendPort = if ($EnvVars["FRONTEND_PORT"]) { [int]$EnvVars["FRONTEND_PORT"] } else { 80 }
$GatewayPort  = if ($EnvVars["GATEWAY_PORT"])  { [int]$EnvVars["GATEWAY_PORT"] }  else { 8080 }
$StackPrefix  = if ($EnvVars["STACK_PREFIX"])  { $EnvVars["STACK_PREFIX"] }       else { "staplus" }

# 3. Check host port conflicts
foreach ($pair in @(@($FrontendPort, "$StackPrefix-frontend"), @($GatewayPort, "$StackPrefix-api-gateway"))) {
    $port = $pair[0]; $cname = $pair[1]
    $running = docker ps --format "{{.Names}}" | Where-Object { $_ -eq $cname }
    if (-not $running) {
        $inUse = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if ($inUse) {
            Write-Error "Host port $port is already in use. Update .env to use a free port and retry."
            exit 1
        }
    }
}

$ComposeArgs = @("-f", "docker-compose.yml")
if ($Demo) { $ComposeArgs += @("-f", "docker-compose.demo.yml") }
if ($Offline) { $env:PULL_POLICY = "never"; $NoPull = $true }

if (-not $NoPull) {
    Write-Host "[start] Pulling missing images (for private GHCR packages, run 'docker login ghcr.io' first)..."
    docker compose @ComposeArgs pull --policy missing
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Image pull failed. Authenticate with 'docker login ghcr.io' or run with -Offline for pre-loaded images."
        exit 1
    }
}

Write-Host "[start] Starting STAPlus CRM containers..."
docker compose @ComposeArgs up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$RuntimeServices = @(
    "postgres","rabbitmq","auth-service","lead-service","customer-service",
    "sales-service","support-service","chat-service","notification-service",
    "analytics-service","ai-service","api-gateway","frontend"
)

$StartTime = Get-Date
while ($true) {
    $healthy = 0
    foreach ($svc in $RuntimeServices) {
        $st = docker inspect --format "{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}" "$StackPrefix-$svc" 2>$null
        if ($st -eq "healthy") { $healthy++ }
    }
    $elapsed = [int]((Get-Date) - $StartTime).TotalSeconds
    Write-Host -NoNewline "`r[start] Healthy: $healthy/13 (${elapsed}s elapsed)   "
    if ($healthy -eq 13) { Write-Host ""; break }
    if ($elapsed -ge $TimeoutSec) {
        Write-Host ""
        docker compose @ComposeArgs ps
        Write-Error "Timed out waiting for 13/13 healthy containers ($healthy/13)."
        exit 1
    }
    Start-Sleep -Seconds 2
}

Write-Host ""
Write-Host "===================================================================="
Write-Host "[OK] STAPlus CRM is UP and HEALTHY (13/13 services)!"
Write-Host "  Web UI      : http://localhost:$FrontendPort"
Write-Host "  API Gateway : http://localhost:$GatewayPort"
if ($Demo) {
    Write-Host ""
    Write-Host "  Demo Accounts (Cong ty Thuong mai CRM):"
    Write-Host "    ADMIN   : admin@crm.example     / Admin@123"
    Write-Host "    SALES   : sales01@crm.example   / Sales@123  (sales01..sales10)"
    Write-Host "    SUPPORT : support01@crm.example / Support@123 (support01..support10)"
}
Write-Host "===================================================================="
EOF

# 5. Release stop.ps1 (Windows PowerShell)
cat > "${OUT_DIR}/scripts/stop.ps1" <<'EOF'
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$ComposeArgs = @("-f", "docker-compose.yml")
if (Test-Path "docker-compose.demo.yml") { $ComposeArgs += @("-f", "docker-compose.demo.yml") }

Write-Host "[stop] Stopping STAPlus CRM containers (persistent volumes are preserved)..."
docker compose @ComposeArgs down
Write-Host "[stop] Stopped cleanly. Data volumes remain intact."
EOF

# 6. Release verify.sh
cat > "${OUT_DIR}/scripts/verify.sh" <<'EOF'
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
EOF

# 7. Package README, QUICK_START, RELEASE_NOTES
cat > "${OUT_DIR}/README.md" <<EOF
# STAPlus CRM — Release Package v${VERSION_VAL}

Standalone deployment package for **STAPlus CRM v${VERSION_VAL}** (zero source code or build tools required).
Only **Docker** and **Docker Compose v2+** are needed on macOS, Linux, or Windows (WSL2).

## Quick Start

### macOS / Linux
\`\`\`bash
# Demo environment (21 accounts + full demo dataset)
bash scripts/start.sh --demo

# Normal clean environment (no demo data)
bash scripts/start.sh

# Stop (preserves all database & upload volumes)
bash scripts/stop.sh
\`\`\`

### Windows PowerShell
\`\`\`powershell
# Demo environment
.\scripts\start.ps1 -Demo

# Normal clean environment
.\scripts\start.ps1

# Stop (preserves data volumes)
.\scripts\stop.ps1
\`\`\`

## Private GHCR Authentication (when pulling from private registry)
\`\`\`bash
echo "<YOUR_GHCR_READ_PACKAGES_TOKEN>" | docker login ghcr.io -u <GITHUB_USERNAME> --password-stdin
\`\`\`

For pre-loaded local or offline images, pass \`--offline\` (Bash) or \`-Offline\` (PowerShell).

## Backup & Restore
\`\`\`bash
bash scripts/backup-db.sh ./backups/my-backup
bash scripts/restore-db.sh ./backups/my-backup
\`\`\`
EOF

cat > "${OUT_DIR}/QUICK_START.md" <<EOF
# STAPlus CRM v${VERSION_VAL} — 3-Step Quick Start

1. **Install Docker** (Docker Desktop on macOS/Windows or Docker Engine + Compose plugin on Linux).
2. **If pulling from private GHCR:** \`docker login ghcr.io\`. *(Skip if using pre-loaded/offline images with \`--offline\`.)*
3. **Launch:**
   - macOS/Linux (Demo): \`bash scripts/start.sh --demo\`
   - Windows PowerShell (Demo): \`.\scripts\start.ps1 -Demo\`
4. **Open:** http://localhost (default port 80; customizable via \`FRONTEND_PORT\` in \`.env\`).

## Demo Accounts (Công ty Thương mại CRM)
- **ADMIN:** \`admin@crm.example\` / \`Admin@123\`
- **SALES:** \`sales01@crm.example\` .. \`sales10@crm.example\` / \`Sales@123\`
- **SUPPORT:** \`support01@crm.example\` .. \`support10@crm.example\` / \`Support@123\`
EOF

cat > "${OUT_DIR}/RELEASE_NOTES.md" <<EOF
# STAPlus CRM Release Notes — v${VERSION_VAL}

- **Application Version:** \`${VERSION_VAL}\`
- **AI Model Version:** \`lead-scoring-v1\` (LogisticRegression + Sigmoid Calibration + SHAP, CPU-only)
- **Demo Dataset Version:** \`demo-v1.0.0\` (versioned, PostgreSQL-tracked, idempotent & resumable)
- **Container Images (12 custom + 2 official):**
  - \`ghcr.io/anhson1207/staplus-frontend:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-api-gateway:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-auth-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-lead-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-customer-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-sales-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-support-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-chat-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-notification-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-analytics-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-ai-service:${VERSION_VAL}\`
  - \`ghcr.io/anhson1207/staplus-demo-seeder:${VERSION_VAL}\`
  - \`postgres:16.16-alpine\`
  - \`rabbitmq:4.2.9-management-alpine\`
EOF

chmod +x "${OUT_DIR}"/scripts/*.sh "${OUT_DIR}"/docker/postgres/init-databases.sh

# 8. Generate SHA-256 checksums for all release files
(
  cd "${OUT_DIR}"
  if command -v sha256sum >/dev/null 2>&1; then
    find . -type f ! -path "./checksums/*" | sort | xargs sha256sum > checksums/SHA256SUMS
  else
    find . -type f ! -path "./checksums/*" | sort | xargs shasum -a 256 > checksums/SHA256SUMS
  fi
)

# 9. Create portable ZIP archive
(
  cd "${ROOT_DIR}/release"
  zip -qr "${PKG_NAME}.zip" "${PKG_NAME}"
)

echo "[release] Created release directory: ${OUT_DIR}"
echo "[release] Created release archive  : ${ZIP_PATH}"
ls -lh "${ZIP_PATH}"
