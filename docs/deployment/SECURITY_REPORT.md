# Container Security Hardening & Vulnerability Report — STAPlus CRM v1.0.1

**Scan Date:** 2026-12-03  
**Scanner:** Aqua Trivy `0.58.2` (`aquasec/trivy:0.58.2`, live vulnerability database; zero suppressions, zero skipped checks)  
**SBOM Artifacts:** CycloneDX JSON for all 12 `v1.0.1` images in [`docs/deployment/sbom-v1.0.1/`](./sbom-v1.0.1/) (with `v1.0.0` archive retained in [`docs/deployment/sbom/`](./sbom/))

---

## 1. Executive Summary — Before (`v1.0.0`) vs After (`v1.0.1`)

| Runtime Image | `v1.0.0` (Before) CRITICAL / HIGH | `v1.0.1` (After) CRITICAL / HIGH | Fixable CRITICAL Left | Reduction / Status |
|---|---:|---:|---:|---|
| `staplus-frontend` | `3` / `77` | **`0` / `0`** | `0` | **-100% C, -100% H** (`nginx:1.30.8-alpine` + `apk upgrade`) |
| `staplus-api-gateway` | `13` / `43` | **`0` / `0`** | `0` | **-100% C, -100% H** (`Boot 4.0.10`, `Cloud 2025.1.5`, `Tomcat 11.0.27`, `BC 1.87`) |
| `staplus-auth-service` | `4` / `19` | **`0` / `0`** | `0` | **-100% C, -100% H** (`Boot 4.1.3`, `Tomcat 11.0.27`, `Jackson 2.21.8/3.1.8`) |
| `staplus-lead-service` | `4` / `19` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-customer-service` | `4` / `19` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-sales-service` | `4` / `18` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-support-service` | `4` / `18` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-chat-service` | `4` / `19` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-notification-service` | `4` / `18` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-analytics-service` | `4` / `18` | **`0` / `0`** | `0` | **-100% C, -100% H** |
| `staplus-ai-service` | `10` / `143` | **`0` / `62`** | `0` | **-100% C, -56.6% H** (`python:3.13.18-slim-trixie`, `PyJWT 2.15.1`, `FastAPI 0.165.0`) |
| `staplus-demo-seeder` | `2` / `35` | **`0` / `5`** | `0` | **-100% C, -85.7% H** (`python:3.13.18-alpine` + `apk upgrade`) |
| **Subtotal — 12 Custom App Images** | **`60` / `446`** | **`0` / `67`** | **`0`** | **100% of CRITICAL & 85% of HIGH eliminated** |
| `caddy` (`2.9.1` -> `2.11.9-alpine`) | `6` / `82` | **`0` / `9`** | `0` | **-100% C, -89.0% H** |
| `rabbitmq` (`3.13.7` -> `4.2.9-alpine`) | `2` / `29` | **`0` / `7`** | `0` | **-100% C, -75.9% H** (Prod image) |
| `rabbitmq` (`3.13.7` -> `4.2.9-mgmt-alpine`) | `2` / `81` | **`0` / `7`** | `0` | **-100% C, -91.4% H** (Dev/Local image) |
| `postgres` (`16.6` -> `16.16-alpine`) | `7` / `105` | **`1` / `38`** | `1` *(upstream `gosu`)* | **-85.7% C, -63.8% H** (Alpine OS itself = `0 CRITICAL`) |

---

## 2. Detailed CVE Remediation Breakdown (Resolved in `v1.0.1`)

| Component | Before -> After | Direct / Transitive | Resolved CVEs (Examples) |
|---|---|---|---|
| **Apache Tomcat Embedded** | `11.0.14` / `11.0.24` -> `11.0.27` | Transitive (via Spring Boot BOM `4.0.10` / `4.1.3`) | `CVE-2026-41293`, `CVE-2026-43512`, `CVE-2026-43515`, `CVE-2026-55276`, `CVE-2026-65182`, `CVE-2026-65637`, `CVE-2026-65905`, `CVE-2026-68525` |
| **Spring Boot / WebMVC / Security** (`api-gateway`) | `Boot 4.0.0` (`WebMVC 7.0.1`, `Sec 7.0.0`) -> `Boot 4.0.10` (`WebMVC 7.0.11`, `Sec 7.0.9`) | Direct parent POM | `CVE-2026-40976`, `CVE-2026-47884`, `CVE-2026-47890`, `CVE-2026-22732` |
| **BouncyCastle** (`api-gateway`) | `bcprov-jdk18on 1.81` -> `1.87` | Transitive (managed in `dependencyManagement`) | `CVE-2025-14813`, `CVE-2026-8763` |
| **Jackson 2 & Jackson 3** (all 9 Java services) | `2.20.1`/`2.21.5` & `3.0.2`/`3.1.5` -> `2.21.8` & `3.1.8` | Transitive (via Spring Boot BOM) | All Jackson 2/3 HIGH DoS/deserialization CVEs |
| **PyJWT & FastAPI/Starlette** (`ai-service`) | `PyJWT 2.10.1 -> 2.15.1`, `FastAPI 0.115.12 -> 0.165.0` (`Starlette >=1.6.0`), `Uvicorn 0.34.0 -> 0.55.0` | Direct (`requirements-runtime.txt`) | `CVE-2026-102268` (CRITICAL PyJWT) + 8 HIGHs |
| **Debian OS Base** (`ai-service`) | `python:3.13.7-slim-bookworm` -> `python:3.13.18-slim-trixie` + `apt-get upgrade -y` | Base OS | `CVE-2026-13221`, `CVE-2026-42496`, `CVE-2026-8376` (`perl-base`), `CVE-2026-33845`, `CVE-2026-42010` (`libgnutls30`), `CVE-2026-31789` (`openssl`), `CVE-2023-45853` (`zlib1g`), `CVE-2025-7458` (`libsqlite3-0`) |
| **Alpine OS & Nginx** (`frontend`, 9 Java, `demo-seeder`) | `nginx:1.27 -> 1.30.8-alpine`, `python:3.13.7 -> 3.13.18-alpine`, `apk upgrade --no-cache` | Base OS | `CVE-2026-31789` (`libcrypto3`/`libssl3`), `CVE-2026-111497` (`brotli-libs`), `libexpat`, `libxml2`, `curl`, `musl`, `busybox` |
| **Caddy, RabbitMQ, PostgreSQL** | `caddy:2.11.9-alpine`, `rabbitmq:4.2.9-*`, `postgres:16.16-alpine` | Official infra images | `CVE-2025-44005`, `CVE-2026-30836`, `CVE-2026-33186`, `CVE-2024-56171`, `CVE-2026-31789` |

---

## 3. Residual Vulnerabilities Analysis (Transparent Risk Assessment)

| Image | Remaining CVEs | Root Cause | Exploitability from Internet | Mitigation & Follow-up Plan |
|---|---|---|---|---|
| `postgres:16.16-alpine` | `1 CRITICAL` (`CVE-2025-68121`), `38 HIGH` | Upstream `/usr/local/bin/gosu` compiled with Go `1.24.6` (`crypto/tls`) + official image Alpine patch lag (`busybox`, `libcrypto3`) | **Not Exploitable from Internet:** `gosu` is a local UID-drop entrypoint tool that never opens TLS sockets, and PostgreSQL is strictly internal (0 published host ports) | Monitor official `postgres:16.x-alpine` image rebuilds on Docker Hub; update minor tag when Docker Library rebuilds `gosu` with Go `>=1.24.13` |
| `staplus-ai-service:1.0.1` | `0 CRITICAL`, `62 HIGH` (`57 unfixed` Debian 13 OS utils e.g. `bsdutils`, `5 fixable` inside base pip vendored packages) | Base Debian 13 Trixie CLI utilities + vendored pip wheel | **Very Low:** `ai-service` is strictly internal (zero public exposure, zero shell execution from user input, runs as non-root `appuser`) | Refresh `python:3.13.x-slim-trixie` tag on routine monthly rebuilds; remove `pip` from runtime `/opt/venv` in `v1.0.2` if desired |
| `staplus-demo-seeder:1.0.1` | `0 CRITICAL`, `5 HIGH` (`msgpack`, `setuptools`, `urllib3` inside base `pip`) | Bundled `pip` in official `python:3.13.18-alpine` | **None in Runtime:** `demo-seeder` is a one-shot offline/demo container (never runs in production, never exposes a port, runs as non-root `appuser`) | Not deployed in production; safe as-is |
| `caddy:2.11.9-alpine` & `rabbitmq:4.2.9-*` | `0 CRITICAL`, `7–9 HIGH` (`busybox 1.37.0-r31`, `libcrypto3 3.5.9-r0`) | Official upstream image built days before latest Alpine `3.5.10-r0` patch | **Low:** RabbitMQ is strictly internal (0 exposed ports); Caddy TLS runs in Go stdlib (`crypto/tls` patched in `2.11.9`), not OpenSSL `libcrypto3` | Update pinned patch tag when official `caddy:2.11.x-alpine` / `rabbitmq:4.2.x-alpine` rebuilds publish |

---

## 4. Secret Scanning, Runtime Hardening & Defense-in-Depth Verification

| Security Control | Status | Verification Evidence |
|---|---|---|
| Repository Secret Scan (`trivy fs --scanners secret`) | **PASS (0 leaks)** | Zero secrets, tokens, or `.env` files in repo |
| Image Env & Layer History Secret Check (12/12 `v1.0.1` images) | **PASS (0 leaks)** | Verified via `docker inspect` & `docker history --no-trunc` |
| Non-root Container Execution | **PASS** | 11/12 custom images run strictly as `appuser` (UID `1001`); `frontend` Nginx drops workers to `nginx` |
| Nginx Hardening (`frontend/nginx.conf`) | **PASS** | `server_tokens off`, `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, auth (`10r/s`) & API (`60r/s`) rate limiting verified live |
| Production / Cloud-Demo Port Isolation | **PASS** | Verified via `scripts/verify-cloud.sh`: **0 published host ports** on `postgres`, `rabbitmq`, `api-gateway`, `ai-service`, and all 8 microservices |
| CycloneDX SBOM Coverage | **PASS (12/12)** | Complete SBOM generated for all 12 `v1.0.1` images in `docs/deployment/sbom-v1.0.1/` |
