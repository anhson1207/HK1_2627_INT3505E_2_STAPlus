<#
.SYNOPSIS
    STAPlus CRM — Windows PowerShell Environment Bootstrap
.DESCRIPTION
    Creates .env from .env.example with cryptographically strong random secrets
    using .NET RandomNumberGenerator. Does not overwrite an existing .env unless -Force is set.
.EXAMPLE
    .\scripts\bootstrap.ps1
    .\scripts\bootstrap.ps1 -Demo
#>
param(
    [switch]$Force,
    [switch]$Demo
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $RootDir ".env"
$ExampleFile = Join-Path $RootDir ".env.example"

if (-not (Test-Path $ExampleFile)) {
    Write-Error "Missing $ExampleFile"
    exit 1
}

if ((Test-Path $EnvFile) -and (-not $Force)) {
    Write-Host "[bootstrap] .env already exists. Keeping existing secrets (use -Force to regenerate)."
    exit 0
}

function New-RandomHex([int]$ByteCount) {
    $bytes = New-Object byte[] $ByteCount
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
}

$pgPass = New-RandomHex 16
$mqPass = New-RandomHex 16
$jwtSec = New-RandomHex 48
$intKey = New-RandomHex 24

$content = Get-Content -Raw -Encoding UTF8 $ExampleFile
$content = $content.Replace("POSTGRES_PASSWORD=CHANGE_ME_STRONG_POSTGRES_PASSWORD", "POSTGRES_PASSWORD=$pgPass")
$content = $content.Replace("RABBITMQ_PASSWORD=CHANGE_ME_STRONG_RABBITMQ_PASSWORD", "RABBITMQ_PASSWORD=$mqPass")
$content = $content.Replace("JWT_SECRET=CHANGE_ME_AT_LEAST_64_CHARACTER_RANDOM_HEX_SECRET_FOR_HS384_SIGNING", "JWT_SECRET=$jwtSec")
$content = $content.Replace("INTERNAL_SERVICE_KEY=CHANGE_ME_STRONG_INTERNAL_SERVICE_KEY", "INTERNAL_SERVICE_KEY=$intKey")

if ($Demo) {
    $content = $content.Replace("DEMO_ADMIN_PASSWORD=", "DEMO_ADMIN_PASSWORD=Admin@123")
    $content = $content.Replace("DEMO_SALES_PASSWORD=", "DEMO_SALES_PASSWORD=Sales@123")
    $content = $content.Replace("DEMO_SUPPORT_PASSWORD=", "DEMO_SUPPORT_PASSWORD=Support@123")
}

[System.IO.File]::WriteAllText($EnvFile, $content, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "[bootstrap] Generated secure .env successfully."

if ($Demo) {
    Write-Host "[bootstrap] Demo mode ready. Start with:"
    Write-Host "  docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build"
} else {
    Write-Host "[bootstrap] Normal mode ready. Start with:"
    Write-Host "  docker compose up -d --build"
}
