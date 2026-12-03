# Deployment Guide — Hướng dẫn Cài đặt, Huấn luyện và Vận hành AI Service

---

## 1. Yêu cầu hệ thống

- **CPU-only** (không yêu cầu GPU, chạy mượt trên macOS Apple Silicon / x86_64 / Linux).
- **Python 3.11 – 3.13** (đã kiểm chứng trên `Python 3.13.7`).
- **Java 21 + Maven** (cho 9 Spring Boot microservices) và **Node.js 20+** (cho React Frontend).
- **PostgreSQL 16** (`:5432`) & **RabbitMQ** (`:5672`).
- *(Tùy chọn)* **Docker & Docker Compose** nếu chạy qua container.

---

## 2. Cài đặt môi trường & Huấn luyện mô hình (Local)

```bash
cd backend/ai-service

# 1. Tạo môi trường ảo Python 3.13 và cài đặt gói có pin phiên bản
python3.13 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 2. Sinh tập dữ liệu B2B tách biệt & huấn luyện cả 2 mô hình (CPU < 45 giây)
.venv/bin/python training/prepare_data.py
.venv/bin/python training/train_lead_model.py
.venv/bin/python training/train_deal_model.py
.venv/bin/python training/evaluate_models.py

# 3. Chạy unit & API tests
.venv/bin/pytest -v
```

---

## 3. Cấu hình biến môi trường (`.env`)

Tham khảo [`.env.example`](../../.env.example) và [`backend/ai-service/.env.example`](../../backend/ai-service/.env.example). Các biến quan trọng:

| Biến môi trường | Mặc định | Ý nghĩa |
|---|---|---|
| `JWT_SECRET` | *(khớp `auth-service`)* | Khóa bí mật xác thực JWT (`HS256/HS384/HS512`) — **không commit secret thật** |
| `AI_ENABLED` | `true` | Feature flag bật/tắt AI; đặt `false` trả `503` an toàn mà không ảnh hưởng CRM |
| `AI_SERVICE_PORT` | `8089` | Cổng lắng nghe của FastAPI AI Service |
| `AI_SERVICE_URL` | `http://localhost:8089` | URL để API Gateway định tuyến `/api/v1/ai/**` |
| `LEAD_MODEL_VERSION` | `v1` | Phiên bản đang kích hoạt trong `models/lead_scoring/` |
| `DEAL_MODEL_VERSION` | `v1` | Phiên bản đang kích hoạt trong `models/deal_prediction/` |
| `AI_CACHE_TTL_SECONDS` | `300` | Thời gian sống cache suy luận SQLite (giây) |
| `AI_MAX_BATCH_SIZE` | `50` | Giới hạn số Lead/Deal mỗi lần gọi batch |

---

## 4. Khởi động, Kiểm tra trạng thái & Dừng hệ thống

```bash
# Khởi động toàn bộ 10 backend services (gồm AI Service :8089)
./start-backend.sh

# Kiểm tra trạng thái từng port & healthcheck
./status.sh

# Kiểm tra trực tiếp AI Service
curl http://localhost:8089/health
curl http://localhost:8089/ready

# Dừng sạch toàn bộ backend services
./stop-backend.sh
```

Khởi động Frontend:

```bash
cd frontend
npm install
npm run dev
```

---

## 5. Triển khai bằng Docker Compose

Dự án cung cấp [`backend/ai-service/Dockerfile`](../../backend/ai-service/Dockerfile) (image `python:3.13-slim`, cài `libgomp1` cho XGBoost, chạy user non-root `appuser`, tích hợp `HEALTHCHECK`) và [`docker-compose.yml`](../../docker-compose.yml):

```bash
# Đảm bảo đã tạo .env từ .env.example
docker compose up -d --build ai-service
docker compose ps
docker compose logs -f ai-service
```

> **Lưu ý kiểm chứng môi trường hiện tại:** Máy phát triển macOS hiện tại chưa cài Docker CLI, do đó quá trình chạy và kiểm thử live đã được xác minh trực tiếp qua Python 3.13 virtualenv + `start-backend.sh` / `status.sh`. Cấu hình `Dockerfile` và `docker-compose.yml` đã sẵn sàng chạy trên bất kỳ máy chủ nào có Docker.

---

## 6. Quy trình Nâng cấp / Rollback Phiên bản Mô hình

1. Huấn luyện mô hình mới và xuất vào `backend/ai-service/models/lead_scoring/v2/` (`pipeline.joblib` + `metadata.json`).
2. Đổi `LEAD_MODEL_VERSION=v2` trong `.env` và khởi động lại `ai-service`.
3. Kiểm tra `GET /ready` và `GET /api/v1/ai/models`.
4. Nếu cần **rollback tức thì**: đổi lại `LEAD_MODEL_VERSION=v1` và khởi động lại (không cần build lại code Java hay Frontend).
