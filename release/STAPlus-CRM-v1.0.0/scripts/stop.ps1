$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$ComposeArgs = @("-f", "docker-compose.yml")
if (Test-Path "docker-compose.demo.yml") { $ComposeArgs += @("-f", "docker-compose.demo.yml") }

Write-Host "[stop] Stopping STAPlus CRM containers (persistent volumes are preserved)..."
docker compose @ComposeArgs down
Write-Host "[stop] Stopped cleanly. Data volumes remain intact."
