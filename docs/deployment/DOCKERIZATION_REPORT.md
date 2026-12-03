# Báo cáo Docker hóa Toàn bộ Hệ thống STAPlus CRM (SOA – INT3505E)

Báo cáo tổng hợp đầy đủ kiến trúc Docker hóa, các lỗi thực tế đã phát hiện & khắc phục trong quá trình build/chạy thật trên **Docker Desktop 4.101.0 (Docker Engine 29.10.1, Compose v5.8.1, `linux/arm64`)**, cùng toàn bộ số liệu kiểm thử, dung lượng image và tài nguyên đo được trực tiếp.

---

## 1. Kiến trúc Triển khai Docker (13 Containers · 1 Internal Network · 4 Named Volumes)

```mermaid
flowchart TB
    Browser["Người dùng (Trình duyệt / Postman)"]

    subgraph DockerHost["Docker Compose Stack (Network: staplus-crm-net)"]
        FE["frontend (nginx:1.27-alpine)<br/>Port 80 -> SPA + /api + /deals + /tickets + /ws/chat"]
        GW["api-gateway (Temurin 21 JRE)<br/>Port 8080 (JWT + RBAC + Routing)"]

        subgraph BackendServices["Core Spring Boot Services (Internal Only)"]
            AUTH["auth-service :8081"]
            LEAD["lead-service :8082"]
            CUST["customer-service :8083"]
            SALES["sales-service :8084"]
            SUPP["support-service :8085"]
            CHAT["chat-service :8086<br/>(Flyway + WebSocket)"]
            NOTIF["notification-service :8087"]
            ANLY["analytics-service :8088"]
        end

        AI["ai-service :8089<br/>(Python 3.13 Slim · CPU ML Lead Scoring)"]
        PG[("postgres:16.6-alpine :5432<br/>crm_db · sales_db · chat_db")]
        MQ[("rabbitmq:3.13.7-management-alpine :5672")]

        VOL_PG[("Volume: staplus_postgres_data")]
        VOL_MQ[("Volume: staplus_rabbitmq_data")]
        VOL_CHAT[("Volume: staplus_chat_uploads")]
        VOL_AI[("Volume: staplus_ai_cache_data")]
    end

    Browser -->|"HTTP :80 (Same-Origin)"| FE
    Browser -.->|"REST :8080 (Postman)"| GW
    FE -->|"/api, /deals, /tickets"| GW
    FE -->|"/ws/chat (Upgrade)"| CHAT
    GW --> AUTH & LEAD & CUST & SALES & SUPP & CHAT & NOTIF & ANLY & AI
    AI -->|"REST HTTP Only (No PG)"| LEAD & NOTIF
    AUTH & LEAD & CUST --> PG
    SALES & SUPP & NOTIF & ANLY --> PG
    CHAT --> PG
    SALES & SUPP & NOTIF & ANLY --> MQ
    PG --- VOL_PG
    MQ --- VOL_MQ
    CHAT --- VOL_CHAT
    AI --- VOL_AI
```

---

## 2. Danh sách 14 Docker Images, Dung lượng Thực đo & Mức dùng CPU / RAM Thực tế

Đo trực tiếp trên **macOS Apple Silicon (`linux/arm64`, 8 CPU, 8 GB RAM Docker VM)** bằng `docker images` và `docker stats --no-stream`:

| # | Container / Service | Image & Tag | Dung lượng Image | Health Status | CPU % (Idle) | RAM thực dùng / Limit |
|---:|---|---|---:|---|---:|---:|
| 1 | `staplus-frontend` | `staplus/frontend:1.0.0` | **79.2 MB** | `Up (healthy)` | 0.00% | **7.9 MiB** / 128 MiB |
| 2 | `staplus-api-gateway` | `staplus/api-gateway:1.0.0` | **536 MB** | `Up (healthy)` | 0.56% | **217.1 MiB** / 512 MiB |
| 3 | `staplus-auth-service` | `staplus/auth-service:1.0.0` | **625 MB** | `Up (healthy)` | 0.20% | **346.1 MiB** / 512 MiB |
| 4 | `staplus-lead-service` | `staplus/lead-service:1.0.0` | **620 MB** | `Up (healthy)` | 0.23% | **379.5 MiB** / 512 MiB |
| 5 | `staplus-customer-service` | `staplus/customer-service:1.0.0` | **620 MB** | `Up (healthy)` | 0.27% | **334.6 MiB** / 512 MiB |
| 6 | `staplus-sales-service` | `staplus/sales-service:1.0.0` | **613 MB** | `Up (healthy)` | 0.38% | **301.5 MiB** / 512 MiB |
| 7 | `staplus-support-service` | `staplus/support-service:1.0.0` | **613 MB** | `Up (healthy)` | 0.19% | **278.1 MiB** / 512 MiB |
| 8 | `staplus-chat-service` | `staplus/chat-service:1.0.0` | **628 MB** | `Up (healthy)` | 2.73% | **339.4 MiB** / 512 MiB |
| 9 | `staplus-notification-service` | `staplus/notification-service:1.0.0` | **613 MB** | `Up (healthy)` | 0.25% | **307.5 MiB** / 512 MiB |
| 10 | `staplus-analytics-service` | `staplus/analytics-service:1.0.0` | **613 MB** | `Up (healthy)` | 0.29% | **291.2 MiB** / 512 MiB |
| 11 | `staplus-ai-service` | `staplus/ai-service:1.0.0` | **1.19 GB** | `Up (healthy)` | 0.32% | **202.1 MiB** / 512 MiB |
| 12 | `staplus-postgres` | `postgres:16.6-alpine` | **381 MB** | `Up (healthy)` | 0.15% | **171.1 MiB** / 768 MiB |
| 13 | `staplus-rabbitmq` | `rabbitmq:3.13.7-management-alpine` | **277 MB** | `Up (healthy)` | 0.26% | **147.0 MiB** / 512 MiB |
| 14 | `staplus-seed-demo` *(one-shot)* | `staplus/demo-seeder:1.0.0` | **298 MB** | Exited (0) idempotent | — | — |

- **Tổng RAM toàn hệ thống (13 containers chạy đồng thời):** **~3.32 GiB / 8 GiB** (~41% RAM máy ảo Docker — chạy rất mượt trên máy cá nhân 8–16 GB RAM).
- **Thời gian khởi động toàn bộ 13 container từ trạng thái tắt đến `healthy`:** **46 giây** (`TOTAL_UP_SECONDS=46`).

---

## 3. Các lỗi thực tế phát hiện & đã khắc phục trong quá trình kiểm thử Docker

1. **Nghẽn mạng Maven Central khi build song song 9 dịch vụ Java:** Đã nâng cấp cả 9 Dockerfile Spring Boot dùng chung BuildKit cache mount `--mount=type=cache,id=staplus-m2,target=/root/.m2` + `-Dmaven.wagon.http.retryHandler.count=3` để chỉ tải thư viện Spring Boot 1 lần duy nhất.
2. **Lỗi biên dịch `shap==0.47.2` trên `linux/arm64` (Python 3.13):** Chuyển `backend/ai-service/Dockerfile` sang **Multi-stage Build** (cài `build-essential` ở stage `builder`, chỉ copy `/opt/venv` sạch sang stage `runtime` có `libgomp1`, không mang trình biên dịch vào runtime image).
3. **Thứ tự phụ thuộc & tính idempotent của `seed-demo`:** Bổ sung `analytics-service: service_healthy` vào `depends_on` của `seed-demo`, tích hợp `import_demo_data.py` (đủ bộ 200 Lead, 100 Customer, 80 Deal, 100 Ticket, 60 Follow-up, 100 Notification, 35 hội thoại & 500 tin nhắn) và kiểm tra `leads >= 200` trước khi nhập để chạy lại nhiều lần không sinh bản ghi trùng.
4. **Xung đột định tuyến SPA vs REST API trên Nginx cho `/deals` và `/tickets`:** Khi trình duyệt F5/tải lại trực tiếp URL `/deals` hoặc `/tickets` (`Accept: text/html`), Nginx trước đó đẩy nhầm sang API Gateway gây `401`. Đã bổ sung kiểm tra `if ($http_accept ~* "text/html") { rewrite ^ /index.html last; }` trong `frontend/nginx.conf`, giúp cả hard-refresh SPA lẫn gọi JSON API đều hoạt động `200 OK` (0 lỗi HTTP).

---

## 4. Kết quả Kiểm thử Thực tế trong Docker

| Hạng mục kiểm thử trong Docker | Kết quả | Chi tiết xác minh |
|---|---|---|
| **Docker Compose Config Validation (3 files)** | **PASS** | `docker-compose.yml`, `docker-compose.demo.yml`, `docker-compose.release.yml` hợp lệ trên Compose v5.8.1 |
| **Container Healthchecks (13/13)** | **13 / 13 HEALTHY** | Toàn bộ 13 container `Up (healthy)` trong 46 giây |
| **Demo Seeding & Idempotency** | **PASS** | `DemoAccountSeeder` tạo Công ty Thương mại CRM + 21 tài khoản; `seed-demo` nhập đầy đủ dữ liệu nghiệp vụ và bỏ qua sạch khi chạy lại lần 2 |
| **Postman Collection qua Nginx (`http://localhost`)** | **27 / 27 PASS** | Auth, Lead Ranking, Lead Scoring + SHAP, Model Metadata, RBAC/IDOR Negative (`401/403/404/422`), E2E + Cleanup |
| **Luồng nghiệp vụ chính E2E qua Nginx** | **PASS** | `SALES` tạo Lead → AI Lead Scoring (`50/100`) → Convert Customer → Tạo Deal → Chốt `WON` → Tạo Ticket → `SUPPORT` xem Ticket → Dọn dẹp |
| **Chat WebSocket/STOMP & Presence qua Nginx** | **PASS** | `ws://localhost/ws/chat?ticket=...` kết nối STOMP `ONLINE`/`OFFLINE` thành công cho cả 3 vai trò (`User 2`, `User 1`, `User 12`) |
| **Chat Attachment Upload/Download & Restart Persistence** | **PASS** | Upload `/api/v1/chat/files/1` → `docker compose restart postgres chat-service` → tải lại file & truy vấn DB vẫn `200 OK` nguyên vẹn |
| **Chrome Headless E2E (SALES, ADMIN, SUPPORT)** | **PASS (0 pageerror, 0 HTTP 4xx/5xx)** | Đã kiểm chứng Dashboard, SPA hard-refresh `/leads/1` (AI SHAP), `/deals`, `/tickets`, `/chat`, `/analytics` qua `http://localhost` |
| **Logical Backup & Restore trong Docker** | **PASS** | `./scripts/backup-db.sh` (`crm_db 75K`, `sales_db 39K`, `chat_db 28K`, `chat_uploads.tar.gz`) + `./scripts/restore-db.sh` chạy sạch exit code `0` |

---

## 5. Khả năng hỗ trợ Đa nền tảng & Hạn chế còn lại

- **Đã kiểm chứng chạy thực tế:** `macOS Apple Silicon (linux/arm64)` trên Docker Desktop 4.101.0 (Engine 29.10.1).
- **Chưa kiểm thử thực tế trên máy riêng:** `Windows (WSL2 Linux containers)`, `macOS Intel (amd64)`, `Linux AMD64` và `Linux ARM64` — tuy nhiên toàn bộ base image đều là official multi-arch (`amd64` + `arm64`) và đã chuẩn bị sẵn [`scripts/build-release-images.sh`](../../scripts/build-release-images.sh) dùng `docker buildx --platform linux/amd64,linux/arm64` cùng [`scripts/bootstrap.ps1`](../../scripts/bootstrap.ps1) cho Windows PowerShell.
- **Phát hành Registry / Git:** Chưa tự push image lên GHCR/Docker Hub và chưa tự commit/merge lên `main` theo đúng nguyên tắc.

---

## 6. Nâng cấp Giai đoạn 2 — Tối ưu Image, Multi-Arch, Release v1.0.0 & Distribution

### 6.1 So sánh Kích thước Image Trước và Sau Tối ưu (`v1.0.0`)

| Image (`ghcr.io/anhson1207/staplus-*:1.0.0`) | Trước tối ưu (Giai đoạn 1) | Sau tối ưu (Giai đoạn 2) | Thay đổi | Kỹ thuật tối ưu |
|---|---:|---:|---:|---|
| `frontend` | `79.2 MB` | `79.2 MB` | `0%` | Giữ `nginx:1.27-alpine` + `--platform=$BUILDPLATFORM` cho stage build |
| `api-gateway` | `536 MB` | `439 MB` | **-97 MB (-18.1%)** | `eclipse-temurin:21-jre-alpine` + `--platform=$BUILDPLATFORM` |
| `auth-service` | `625 MB` | `527 MB` | **-98 MB (-15.7%)** | `eclipse-temurin:21-jre-alpine` + non-root `appuser` |
| `lead-service` | `620 MB` | `522 MB` | **-98 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `customer-service` | `620 MB` | `522 MB` | **-98 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `sales-service` | `613 MB` | `516 MB` | **-97 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `support-service` | `613 MB` | `516 MB` | **-97 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `chat-service` | `628 MB` | `530 MB` | **-98 MB (-15.6%)** | `eclipse-temurin:21-jre-alpine` |
| `notification-service` | `613 MB` | `516 MB` | **-97 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `analytics-service` | `613 MB` | `516 MB` | **-97 MB (-15.8%)** | `eclipse-temurin:21-jre-alpine` |
| `ai-service` | `1.19 GB` (`1,219 MB`) | `874 MB` | **-345 MB (-28.3%)** | Tách `requirements-runtime.txt` (bỏ `xgboost`, `matplotlib`, `pytest`), bỏ `training/` khỏi runtime; giữ nguyên `scikit-learn`, `shap`, `models/` |
| `demo-seeder` | `298 MB` | `80.2 MB` | **-217.8 MB (-73.1%)** | Chuyển sang `python:3.13.7-alpine` + `postgresql16-client` + non-root `appuser` + root `.dockerignore` |
| **Tổng cộng hiển thị (12 app images)** | **~7,066 MB** | **~5,637 MB** | **-1,429 MB (-20.2%)** | *(Chưa tính chia sẻ layer)* |
| **Dung lượng nén Offline thực tế (14 images kèm Postgres + RabbitMQ)** | — | **~1.3 GB** | **~80% nhờ chia sẻ layer + gzip** | 9 service Java dùng chung 1 base layer `21-jre-alpine` duy nhất |

- **RAM thực đo trên 13 container sau tối ưu (môi trường sạch `staplus-clean-verify`):** **~2.88 GiB** (giảm từ `3.32 GiB`).

### 6.2 Tài liệu Bàn giao Liên quan
- Hướng dẫn khởi chạy nhanh: [`QUICK_START.md`](../../QUICK_START.md)
- Lịch sử phiên bản: [`VERSION`](../../VERSION) & [`CHANGELOG.md`](../../CHANGELOG.md)
- Hướng dẫn phát hành & phân phối (Source / GHCR / Offline): [`RELEASE_GUIDE.md`](./RELEASE_GUIDE.md)
- Báo cáo kiểm thử môi trường sạch, Demo Seeder 7 kịch bản & Regression: [`PORTABILITY_TEST_REPORT.md`](./PORTABILITY_TEST_REPORT.md)
- Báo cáo quét bảo mật Trivy & CycloneDX SBOM: [`SECURITY_REPORT.md`](./SECURITY_REPORT.md)
- Hướng dẫn CI/CD & GHCR: [`CI_CD_GUIDE.md`](./CI_CD_GUIDE.md)
- Hướng dẫn triển khai VPS Production (HTTPS): [`VPS_DEPLOYMENT_GUIDE.md`](./VPS_DEPLOYMENT_GUIDE.md)
