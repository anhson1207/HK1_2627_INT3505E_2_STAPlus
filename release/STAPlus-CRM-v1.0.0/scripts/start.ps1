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
