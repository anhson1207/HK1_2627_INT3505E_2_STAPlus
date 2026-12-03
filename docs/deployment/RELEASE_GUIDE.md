# Release & Distribution Guide — STAPlus CRM v1.0.1

## 1. Versioning Standard & Rollback Retention

STAPlus CRM follows **Semantic Versioning 2.0.0** (`MAJOR.MINOR.PATCH`). Current release: **`1.0.1`** ([`VERSION`](../../VERSION) & [`CHANGELOG.md`](../../CHANGELOG.md)).  
Previous release **`1.0.0`** (`release/STAPlus-CRM-v1.0.0.zip`, `offline-bundle/STAPlus-CRM-v1.0.0-offline-*.tar.gz`, and local `:1.0.0` images) is preserved intact for instant rollback.

Independent component lifecycles:
- **Application & Docker Image Tag:** `1.0.1` (plus immutable commit tag `sha-<short>`)
- **AI Lead Scoring Model:** `lead-scoring-v1` (dataset `lead-dataset-v1`)
- **Demo Seeder Version:** `demo-v1.0.0` (PostgreSQL-tracked in `crm_db.demo_seed_runs` & `demo_seed_refs`)
- **Chat DB Flyway Migrations:** `V1`–`V2` (untouched)

All 12 custom Dockerfiles embed standard OCI metadata labels (`org.opencontainers.image.title`, `version`, `source`, `revision`, `created`).

## 2. Hardened `v1.0.1` Docker Images Inventory (12 Custom + 3 Official)

| Image | Tag | Architecture Support | Runtime Base |
|---|---|---|---|
| `ghcr.io/anhson1207/staplus-frontend` | `1.0.1` | `linux/amd64`, `linux/arm64` | `nginx:1.30.8-alpine` |
| `ghcr.io/anhson1207/staplus-api-gateway` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.0.10`) |
| `ghcr.io/anhson1207/staplus-auth-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-lead-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-customer-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-sales-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-support-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-chat-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-notification-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-analytics-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `eclipse-temurin:21-jre-alpine` (`Boot 4.1.3`) |
| `ghcr.io/anhson1207/staplus-ai-service` | `1.0.1` | `linux/amd64`, `linux/arm64` | `python:3.13.18-slim-trixie` |
| `ghcr.io/anhson1207/staplus-demo-seeder` | `1.0.1` | `linux/amd64`, `linux/arm64` | `python:3.13.18-alpine` |
| `postgres` | `16.16-alpine` | Multi-arch official | Alpine |
| `rabbitmq` | `4.2.9-management-alpine` (`4.2.9-alpine` in prod) | Multi-arch official | Alpine |
| `caddy` | `2.11.9-alpine` (optional `--profile tls`) | Multi-arch official | Alpine |

## 3. Distribution Methods

### Method A — Source Build
```bash
./scripts/bootstrap.sh --demo
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

### Method B — Standalone Release Package (`STAPlus-CRM-v1.0.1.zip`, Zero Source Code)
Includes `docker-compose.yml`, `docker-compose.demo.yml`, `docker-compose.prod.yml`, `docker-compose.cloud-demo.yml`, `.env*.example`, Caddy TLS config, Bash/PowerShell launchers, and all 5 cloud deployment scripts (`deploy/update/rollback/verify/backup-cloud.sh`).

```bash
unzip STAPlus-CRM-v1.0.1.zip && cd STAPlus-CRM-v1.0.1
bash scripts/start.sh --demo           # Local macOS/Linux Demo
# .\scripts\start.ps1 -Demo            # Local Windows PowerShell Demo
# bash scripts/deploy-cloud.sh --mode cloud-demo --tls   # Cloud VM (HTTPS)
```

### Method C — Air-Gapped Offline Distribution (`arm64` & `amd64`)
```bash
# Export:
./scripts/export-offline-bundle.sh --arch arm64 --tag 1.0.1
./scripts/export-offline-bundle.sh --arch amd64 --tag 1.0.1

# Import & start completely offline:
tar -xzf STAPlus-CRM-v1.0.1-offline-<arch>.tar.gz
cd STAPlus-CRM-v1.0.1-offline-<arch>
shasum -a 256 -c checksums/SHA256SUMS
bash scripts/import-offline-bundle.sh
bash scripts/start.sh --demo --offline
```

## 4. Safe Cloud Upgrade & Rollback
```bash
# Zero-data-loss upgrade with automatic pre-backup & auto-rollback on failure:
bash scripts/update-cloud.sh --to-tag 1.0.1 --mode prod --env-file .env.prod --tls

# Roll back cleanly to v1.0.0:
bash scripts/rollback-cloud.sh --to-tag 1.0.0 --mode prod --env-file .env.prod --tls
```
