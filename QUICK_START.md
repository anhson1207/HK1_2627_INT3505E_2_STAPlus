# STAPlus CRM v1.0.1 — Quick Start

Run the entire **STAPlus CRM** stack (13 containers: Frontend + API Gateway + 8 Spring Boot microservices + AI Lead Scoring + PostgreSQL 16.16 + RabbitMQ 4.2.9) with **only Docker & Docker Compose v2+** — zero host Java, Maven, Node.js, Python, PostgreSQL, or RabbitMQ needed.

## Option 1 — Run from Source (Local Developers)

```bash
# 1. Generate .env with strong random secrets (never overwrites existing .env)
./scripts/bootstrap.sh --demo          # macOS / Linux
# .\scripts\bootstrap.ps1 -Demo        # Windows PowerShell

# 2. Build & start Demo environment (21 demo accounts + full demo business dataset)
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build

# Or Normal clean environment (no demo data):
docker compose up -d --build
```

## Option 2 — Run from Standalone Release Package (`STAPlus-CRM-v1.0.1.zip`, Zero Source Code)

```bash
unzip release/STAPlus-CRM-v1.0.1.zip && cd STAPlus-CRM-v1.0.1

# Authenticate to private GHCR (skip if using --offline pre-loaded images):
echo "<GHCR_READ_TOKEN>" | docker login ghcr.io -u <GITHUB_USER> --password-stdin

# Launch locally (macOS / Linux):
bash scripts/start.sh --demo

# Launch locally (Windows PowerShell):
.\scripts\start.ps1 -Demo
```

## Option 3 — Air-Gapped / Offline Host

```bash
tar -xzf STAPlus-CRM-v1.0.1-offline-<arch>.tar.gz && cd STAPlus-CRM-v1.0.1-offline-<arch>
shasum -a 256 -c checksums/SHA256SUMS
bash scripts/import-offline-bundle.sh
bash scripts/start.sh --demo --offline
```

## Option 4 — Free Cloud Deployment (Oracle Cloud Always Free ARM64 / Cloudflare Tunnel)

See the complete 11-step guide in [`docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md`](docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md):

```bash
# Initialize dedicated Cloud Demo secrets (unique credentials stored only in .env.cloud-demo, mode 600)
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --init-only
# Configure CRM_DOMAIN & CORS_ALLOWED_ORIGINS in .env.cloud-demo, then launch with automatic HTTPS:
bash scripts/deploy-cloud.sh --mode cloud-demo --env-file .env.cloud-demo --tls
```

## Access & Local Operations

- **Local Web UI:** http://localhost (`FRONTEND_PORT`, default `80`)
- **Local API Gateway:** http://localhost:8080 (`GATEWAY_PORT`, default `8080`)
- **Cloud / Production:** HTTPS (`:443`) via Caddy TLS only — PostgreSQL, RabbitMQ, API Gateway, AI Service & microservices remain strictly internal.
- **Demo Credentials:** Local demo defaults are configured in your local `.env`; Cloud Demo generates unique strong passwords in `.env.cloud-demo` (delivered out-of-band, never published in Git or README).

```bash
docker compose ps                                       # Container health
./scripts/backup-db.sh                                  # Logical backup + SHA256SUMS
./scripts/restore-db.sh backups/staplus_YYYYMMDD_HHMMSS # Restore
docker compose -f docker-compose.yml -f docker-compose.demo.yml down  # Safe stop (keeps volumes)
```
