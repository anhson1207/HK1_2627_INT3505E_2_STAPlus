# Portability, Demo Seeder & Regression Test Report — STAPlus CRM v1.0.0

**Test Date:** 2026-12-02 / 2026-12-03  
**Test Host:** macOS Apple Silicon (`aarch64` / `linux/arm64`), Docker Desktop `4.101.0` (Engine `29.10.1`, Compose `v5.8.1`, 8 vCPU, 8 GB RAM VM)  
**Active Environment Protection:** All tests ran inside completely isolated Compose projects (`staplus-clean-verify` on ports `18080`/`18081` and `staplus-rel-test` on ports `19080`/`19081`). The running `staplus-crm` stack and its 4 named volumes remained `Up (healthy)` and 100% untouched throughout.

---

## 1. Clean-Environment Verification (`scripts/verify-docker-portability.sh`)

| Check | Result | Evidence |
|---|---|---|
| Isolated project, container names, network, volumes, ports & secrets | **PASS** | `staplus-clean-verify` (`STACK_PREFIX=staplus-clean`, ports `18080`/`18081`) ran cleanly alongside `staplus-crm` (`:80`/`:8080`) |
| 13/13 runtime containers Healthy on optimized v1.0.0 images | **PASS** | `13/13 healthy` (clean cold start + migrations: `103s` running simultaneously with active stack; standalone single-stack cold start: `46s`) |
| Live memory footprint (13 optimized Alpine containers) | **PASS** | **~2.88 GiB** total RAM across all 13 containers (down from 3.32 GiB pre-optimization) |
| Zero host runtime dependency (Java/Maven/Node/Python/PG/RabbitMQ) | **PASS** | All builds, migrations, runtime services, and Maven tests ran inside containers |

---

## 2. Versioned Idempotent Demo Seeder Test Suite (7/7 PASS)

Tested on isolated `staplus-clean-verify` with `seed_version=demo-v1.0.0` tracked in `crm_db.demo_seed_runs` and `crm_db.demo_seed_refs`:

| # | Scenario | Result | Observed Outcome |
|---|---|---|---|
| 1 | Completely empty business DB | **PASS** | `users=21` (from `auth-service` `DemoAccountSeeder`), `leads=0`, `deals=0` |
| 2 | First full seed (exact target counts & relations) | **PASS** | `users=21, leads=200, customers=100, activities=300, deals=80, tickets=100, followUps=60, notifications=100, convs=35 (30 DIRECT + 5 GROUP), messages=500`; `demo_seed_runs.status=COMPLETED` |
| 3 | Second seed run | **PASS** | `created=0`, exact counts preserved, 0 duplicates |
| 4 | Third seed run | **PASS** | `created=0`, exact counts preserved, 0 duplicates |
| 5 | Missing entity groups (`DELETE FROM tickets; DELETE FROM notifications;`) | **PASS** | Seeder pruned 100+100 missing refs, backfilled **only** `tickets=100` & `notifications=100`, skipped all other groups (`created=0`) |
| 6 | Mid-run interruption (`--simulate-interrupt-after deals`, exit `99`) + Resume | **PASS** | Status remained `IN_PROGRESS` (`deals=80, tickets=0`); subsequent run resumed from `tickets` through `messages`, verified counts, and marked `COMPLETED` with 0 duplicates |
| 7 | Pre-existing non-demo business data | **PASS** | Inserted non-demo lead `real.customer@enterprise.vn`; re-seeding kept `leads=201` (200 demo + 1 real untouched) |

---

## 3. Full Regression Test Results (Section 16)

### 3.1 Unit & Integration Tests
| Suite | Result | Details |
|---|---|---|
| Backend Maven Tests — `api-gateway` | **PASS** | `13/13` tests passed (in `eclipse-temurin:21-jdk-jammy` container) |
| Backend Maven Tests — `auth-service` | **PASS** | `10/10` tests passed (`DemoAccountSeederTest`, `InternalUserControllerSecurityTest`, `OrganizationSetupTest`, `OrganizationConstraintTest`) |
| Backend Maven Tests — `lead-service` | **PASS** | `1/1` passed (with ephemeral `postgres:16.6-alpine` sidecar) |
| Backend Maven Tests — `customer-service` | **PASS** | `1/1` passed (with ephemeral `postgres:16.6-alpine` sidecar) |
| Backend Maven Tests — `sales-service` | **PASS** | `3/3` passed |
| Backend Maven Tests — `support-service` | **PASS** | `4/4` passed |
| Backend Maven Tests — `chat-service` | **PASS** | `30/30` passed (`DisabledUserChatSecurityTest` 3/3, `ChatControllerTest` 4/4, `ChatServiceBusinessTest` 7/7, `ChatAttachmentSecurityTest` 7/7, `WsTicketServiceTest` 5/5, `WebSocketIntegrationTest` 4/4) |
| Backend Maven Tests — `notification-service` | **PASS** | `2/2` passed |
| Backend Maven Tests — `analytics-service` | **PASS** | `7/7` passed |
| **Total Backend Java Tests** | **PASS** | **71/71 passed, 0 failures, 0 errors, 0 skipped** |
| AI Service `pytest` | **PASS** | **10/10 passed** (API health/ready, auth/RBAC, IDOR, terminal 409, feature flag 503, leakage-safe pipeline, deterministic SHAP) |
| Frontend `eslint` + `tsc -b` + `vite build` | **PASS** | 0 errors, production bundle built in `549ms` |

### 3.2 End-to-End Functional, Chat, AI Degradation & Browser Tests (on Clean Stack `:18080`)
| Area | Result | Evidence |
|---|---|---|
| Auth & RBAC (ADMIN, SALES, SUPPORT, Refresh Token, 401, 403) | **PASS** | All 3 roles logged in, refresh token issued new access token, invalid/missing JWT returned `401`, SALES/SUPPORT blocked `403` on `/api/v1/admin/invitations` and cross-owner AI lead score |
| CRM Business Flow (`Lead -> AI Score -> Convert Customer -> Deal WON -> Ticket -> SUPPORT Resolve -> Analytics`) | **PASS** | Verified end-to-end via Nginx same-origin proxy |
| Chat (Direct & Group, Single-use WS Ticket, Presence, Attachment Upload/Download + Non-participant 403) | **PASS** | 1st WS handshake `HTTP/1.1 101`, replay of same ticket rejected `HTTP/1.1 401`; non-participant denied on `/api/v1/chat/files/1` |
| AI Graceful Degradation (`docker stop ai-service` -> CRM works -> `docker start` -> recovers) | **PASS** | Leads, Deals, Tickets remained `200 OK` while AI stopped; AI recovered to `healthy` and resumed scoring (`57/100`, `lead-scoring-v1`) |
| Persistence (Container Restart + Logical Backup & Restore) | **PASS** | Uploaded chat attachment & DB rows survived `docker restart postgres chat-service`; `backup-db.sh` (with `SHA256SUMS`) & `restore-db.sh` succeeded |
| Playwright Chrome Headless E2E (ADMIN, SALES, SUPPORT + hard-refresh `/leads`, `/deals`, `/tickets`, `/chat`, `/analytics`) | **PASS** | **0 `pageErrors`**, **0 `httpErrors`** across all 3 roles and all routes |

---

## 4. Multi-Architecture, Release Package & Offline Distribution Matrix

| Verification Target | Status | Scope & Honest Limitations |
|---|---|---|
| Multi-arch Buildx (`linux/amd64,linux/arm64`) for all 12 images | **PASS** | All 12 OCI manifest lists built cleanly (`1.0.0` + `sha-d3da40c`) |
| Native `linux/arm64` full-stack runtime (macOS Apple Silicon) | **PASS** | Full 13-container E2E, Playwright, Backup/Restore, Seeder verified |
| Emulated `linux/amd64` runtime (**QEMU on Apple Silicon**) | **PASS (Emulation)** | Verified `x86_64` AI inference bit-for-bit parity (`0.833700` == `0.833700` on `arm64`), Java 21 Alpine JRE (`auth-service`), Nginx `nginx -t` (`frontend`), Python 3.13 + `psql 16.16` (`demo-seeder`) |
| Physical `linux/amd64` hardware (Windows WSL2 / Linux x86_64 / Intel Mac) | **NOT VERIFIED** | Not executed on separate physical AMD64 machines |
| Standalone Release Package (`STAPlus-CRM-v1.0.0.zip`, zero source code) | **PASS (Local Images)** | Unzipped in `/tmp/staplus-nosrc-release-test` with zero `backend/`/`frontend/`, ran `bootstrap.sh --demo`, `start.sh --demo --offline`, `verify.sh`, backup, restart, restore |
| Live GHCR Pull Distribution (`docker pull ghcr.io/anhson1207/staplus-*:1.0.0`) | **BLOCKED** | Images not pushed to GHCR yet (awaiting maintainer authorization) |
| Offline Distribution (`STAPlus-CRM-v1.0.0-offline-arm64.tar.gz`) | **PASS (Pull Blocked)** | 14 images saved (`1.3 GB`), `22/22 SHA256SUMS OK`, `import-offline-bundle.sh` loaded all 14 images, started with `PULL_POLICY=never` (network not physically disconnected on host; pull prevented via `PULL_POLICY=never`) |
| Offline Distribution (`STAPlus-CRM-v1.0.0-offline-amd64.tar.gz`) | **PASS (Build & Checksum)** | All 14 `linux/amd64` images verified & packaged with `SHA256SUMS`; air-gapped AMD64 host runtime test is **NOT VERIFIED** |
