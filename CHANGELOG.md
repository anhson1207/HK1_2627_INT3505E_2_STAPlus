# Changelog — STAPlus CRM

All notable changes to this project are documented in this file.
Versioning follows [Semantic Versioning 2.0.0](https://semver.org/).

## [1.0.1] — 2026-12-03 (Security Hardening & Free Cloud Deployment)

### Security Hardening Summary
- **All 12 custom application Docker images reduced to `0 CRITICAL` CVEs** (verified via live Trivy `0.58.2` scan).
- **10 of 12 custom images (Frontend + API Gateway + all 8 Java microservices) reduced to `0 CRITICAL` and `0 HIGH` CVEs.**
- **Java Backend Patch Upgrades (strictly compatible patch versions, 71/71 Maven tests PASS):**
  - `api-gateway`: `spring-boot-starter-parent` `4.0.0 -> 4.0.10`, `spring-cloud-dependencies` `2025.1.1 -> 2025.1.5`, `jjwt` `0.12.6 -> 0.12.7`, `bcprov-jdk18on` `1.81 -> 1.87` (resolves Tomcat `11.0.14 -> 11.0.27`, Spring WebMVC `7.0.1 -> 7.0.11`, Spring Security `7.0.0 -> 7.0.9`, Jackson `2.20.1/3.0.2 -> 2.21.8/3.1.8`).
  - 8 core microservices (`auth`, `lead`, `customer`, `sales`, `support`, `chat`, `notification`, `analytics`): `spring-boot-starter-parent` `4.1.1 -> 4.1.3` (resolves Tomcat `11.0.24 -> 11.0.27`, Jackson `2.21.5/3.1.5 -> 2.21.8/3.1.8`).
  - All 9 Java runtime images: added `apk upgrade --no-cache` on `eclipse-temurin:21-jre-alpine`.
- **AI Lead Scoring Service (`ai-service`, 10/10 `pytest` PASS):**
  - Base image upgraded `python:3.13.7-slim-bookworm -> python:3.13.18-slim-trixie` + `apt-get upgrade -y`.
  - Upgraded `PyJWT` `2.10.1 -> 2.15.1` (`CVE-2026-102268`), `fastapi` `0.115.12 -> 0.165.0` (Starlette `>=1.6.0`), `uvicorn` `0.34.0 -> 0.55.0`.
  - ML stack (`scikit-learn==1.6.1`, `numpy==2.2.4`, `pandas==2.2.3`, `shap==0.47.2`, `joblib==1.4.2`) kept strictly locked for deterministic `lead-scoring-v1` parity.
- **Frontend & Demo Seeder:**
  - `frontend`: upgraded `nginx:1.27-alpine -> nginx:1.30.8-alpine` + `apk upgrade --no-cache`; hardened `frontend/nginx.conf` with `server_tokens off`, security headers (`X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`), auth/API rate limiting, and `$proxy_x_forwarded_proto` preservation for HTTPS/WSS.
  - `demo-seeder`: upgraded `python:3.13.7-alpine -> python:3.13.18-alpine` + `apk upgrade --no-cache`.
- **Infrastructure Base Images:**
  - `postgres:16.6-alpine -> postgres:16.16-alpine` (same PG 16 major version, volume-compatible).
  - `rabbitmq:3.13.7-{management-,}alpine -> rabbitmq:4.2.9-{management-,}alpine` (`0 CRITICAL`).
  - `caddy:2.9.1-alpine -> caddy:2.11.9-alpine` (`0 CRITICAL`).

### Added (Cloud Deployment & Operations)
- Dedicated Cloud Demo overlay [`docker-compose.cloud-demo.yml`](docker-compose.cloud-demo.yml) & [`.env.cloud-demo.example`](.env.cloud-demo.example) isolating public lecturer demo credentials from local defaults and production.
- Cloud lifecycle scripts: `scripts/deploy-cloud.sh`, `scripts/update-cloud.sh` (auto-backup & auto-rollback), `scripts/rollback-cloud.sh`, `scripts/verify-cloud.sh`, `scripts/backup-cloud.sh`.
- Free Cloud Deployment Guide [`docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md`](docs/deployment/FREE_CLOUD_DEPLOYMENT_GUIDE.md) covering Oracle Cloud Always Free ARM64 (`2 OCPU / 12 GB RAM`) and Cloudflare Tunnel fallback.
- CycloneDX SBOMs generated for all 12 `v1.0.1` application images (`docs/deployment/sbom-v1.0.1/`).
- Stricter CI Trivy gate in `.github/workflows/docker-build.yml` failing builds on fixable `CRITICAL` CVEs.

---

## [1.0.0] — 2026-12-02 (Initial Containerized Release — Preserved for Rollback)

### Component Version Matrix
| Component | Version | Notes |
|---|---|---|
| STAPlus CRM Release | `1.0.0` | Initial full-stack containerized release |
| Docker Images (12 custom images) | `1.0.0` | GHCR namespace `ghcr.io/anhson1207/staplus-<service>:1.0.0` |
| AI Lead Scoring Model | `lead-scoring-v1` | LogisticRegression (`C=0.2`) + Sigmoid Calibration + SHAP (`DEMO`) |
| AI Training Dataset | `lead-dataset-v1` | 15,000 samples (`train=11,034 / val=1,949 / test=2,017`) |
| Demo Seed Dataset | `demo-v1.0.0` | 21 accounts, 200 Leads, 100 Customers, 300 Activities, 80 Deals, 100 Tickets, 60 Reminders, 100 Notifications, 35 Chats, 500 Messages |
| Chat DB Flyway Migrations | `V1`–`V2` | Independent migration lifecycle in `chat_db` |
