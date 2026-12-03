# AI Architecture — Kiến trúc Microservice AI theo Nguyên lý SOA

Tài liệu mô tả cách **STAPlus AI Service** (`:8089`) tích hợp vào hệ sinh thái Microservices STAPlus CRM, thể hiện rõ **Loose Coupling**, **Database-per-Service**, **Polyglot Microservices (Java Spring Boot + Python FastAPI)**, **Defense-in-Depth RBAC/IDOR** và **Failure Isolation**.

---

## 1. Sơ đồ Kiến trúc Tổng thể (SOA)

```mermaid
flowchart TB
    Client["React + TypeScript Frontend (:5173)"]
    GW["API Gateway (:8080)<br/>JWT Validation + RBAC Filter + Routing"]

    subgraph CoreServices["Core Java Spring Boot Microservices"]
        Auth["Auth Service (:8081)"]
        Lead["Lead Service (:8082)"]
        Customer["Customer Service (:8083)"]
        Sales["Sales Service (:8084)"]
        Support["Support Service (:8085)"]
        Chat["Chat Service (:8086)"]
        Notif["Notification Service (:8087)"]
        Analytics["Analytics Service (:8088)"]
    end

    subgraph AISubsystem["AI / Machine Learning Subsystem (Python 3.13 + FastAPI)"]
        AI["AI Service (:8089)<br/>Feature Extraction + Inference + SHAP"]
        Registry["Model Registry<br/>models/{lead_scoring,deal_prediction}/v1"]
        Cache["Prediction Cache (SQLite)<br/>TTL 300s + Feature Hash Key"]
        Trainer["Offline Training Pipeline<br/>prepare_data -> train -> evaluate"]
        Datasets["Isolated Datasets<br/>datasets/*.csv"]
    end

    PG[("PostgreSQL (:5432)<br/>crm_db, sales_db, auth_db, ...")]
    MQ[("RabbitMQ (:5672)")]

    Client -->|"HTTPS/HTTP + Bearer JWT"| GW
    GW -->|"/api/v1/auth/**"| Auth
    GW -->|"/api/v1/leads/**"| Lead
    GW -->|"/api/v1/customers/**"| Customer
    GW -->|"/deals/**"| Sales
    GW -->|"/tickets/**"| Support
    GW -->|"/api/v1/chat/**"| Chat
    GW -->|"/api/v1/reminders/**"| Notif
    GW -->|"/api/v1/analytics/**"| Analytics
    GW -->|"/api/v1/ai/**"| AI

    AI -->|"REST HTTP + Forwarded JWT/Headers"| Lead
    AI -->|"REST HTTP + Forwarded JWT/Headers"| Customer
    AI -->|"REST HTTP + Forwarded JWT/Headers"| Sales
    AI -->|"REST HTTP + Forwarded JWT/Headers"| Notif

    AI --> Registry
    AI --> Cache
    Trainer --> Datasets
    Trainer -->|"Export pipeline.joblib + metadata.json"| Registry

    CoreServices --> PG
    CoreServices --> MQ
```

### Nguyên tắc SOA được tuân thủ nghiêm ngặt

1. **Không truy cập trực tiếp database của service khác:** `ai-service` **không có driver PostgreSQL** và không kết nối `crm_db`/`sales_db`. Mọi dữ liệu Lead, Deal, Activity, Reminder đều đi qua REST HTTP API của từng service nguồn kèm JWT & correlation headers.
2. **Database-per-Service:** `ai-service` tự sở hữu SQLite prediction cache (`data/predictions_cache.db`) chỉ lưu kết quả suy luận theo khóa `(entity_type, entity_id, model_version, feature_hash)`.
3. **Polyglot Microservices:** Dùng Python/FastAPI/scikit-learn/XGBoost/SHAP cho bài toán ML thay vì ép Java xử lý ML, giao tiếp chuẩn REST/JSON qua API Gateway.
4. **Defense-in-Depth (Bảo mật 2 lớp):**
   - **Lớp 1 (API Gateway `GatewayIdentityFilter`):** Xác thực JWT, chặn `SUPPORT` trên toàn bộ `/api/v1/ai/**` (`403`) và chặn `SALES` trên `/api/v1/ai/models/**` (`403`).
   - **Lớp 2 (AI Service `app/core/security.py`):** Tự xác thực lại chữ ký JWT (`HS256/HS384/HS512`) và kiểm tra quyền sở hữu đối tượng (`enforce_lead_access`, `enforce_deal_access`) để chống IDOR/BOLA ngay cả khi có truy cập trực tiếp vào port `8089`.
5. **Failure Isolation & Feature Flag:** Khi `ai-service` dừng hoạt động hoặc `AI_ENABLED=false`, toàn bộ 9 service lõi và giao diện CRM vẫn hoạt động bình thường; các card AI trên Frontend tự ẩn hoặc hiển thị trạng thái fallback nhẹ nhàng, không crash trang.

---

## 2. Năm Biểu đồ Tuần tự (Sequence Diagrams)

### 2.1. Luồng AI Lead Scoring (Single Prediction + SHAP)

```mermaid
sequenceDiagram
    actor Sales as SALES User (React UI)
    participant GW as API Gateway (:8080)
    participant AI as AI Service (:8089)
    participant Cache as SQLite Cache
    participant LeadSvc as Lead Service (:8082)
    participant NotifSvc as Notification Service (:8087)

    Sales->>GW: POST /api/v1/ai/leads/{id}/predict (Bearer JWT)
    GW->>GW: Verify JWT & Check Role (ADMIN/SALES)
    GW->>AI: Forward + X-User-Id, X-User-Role, X-Correlation-Id
    AI->>AI: Verify JWT & Check AI_ENABLED
    par Fetch CRM Data via REST (No Direct DB)
        AI->>LeadSvc: GET /api/v1/leads/{id}
        AI->>NotifSvc: GET /api/v1/reminders?entityType=LEAD&entityId={id}
    end
    LeadSvc-->>AI: Lead JSON
    NotifSvc-->>AI: Reminders JSON
    AI->>AI: IDOR Check (lead.assignedUserId == user.id for SALES)
    AI->>AI: Guard Terminal Status (CONVERTED/LOST -> 409)
    AI->>AI: Extract 18 Features & Compute feature_hash
    AI->>Cache: Lookup (LEAD, id, v1, feature_hash)
    alt Cache Hit & !forceRefresh
        Cache-->>AI: Cached Prediction (cached=true)
    else Cache Miss or forceRefresh
        AI->>AI: pipeline.predict_proba() + SHAP LinearExplainer + Business Rules
        AI->>Cache: Store Result (TTL=300s)
    end
    AI-->>GW: 200 OK (score, priority, explanations, recommendedActions)
    GW-->>Sales: Render LeadAiInsightsCard
```

### 2.2. Luồng AI Deal Win Prediction & Revenue Forecast

```mermaid
sequenceDiagram
    actor Admin as ADMIN / SALES (Analytics UI)
    participant GW as API Gateway (:8080)
    participant AI as AI Service (:8089)
    participant SalesSvc as Sales Service (:8084)
    participant CustSvc as Customer Service (:8083)
    participant NotifSvc as Notification Service (:8087)

    Admin->>GW: GET /api/v1/ai/deals/forecast (Bearer JWT)
    GW->>AI: Forward Request
    AI->>SalesSvc: GET /deals?pgNum=0&pgSize=100 (paginated, deduped)
    SalesSvc-->>AI: All Accessible Deals (scoped by salesId for SALES)
    AI->>AI: Split Active Deals vs Won Deals & Build Customer History Map
    par Parallel Batch Context Fetch (Semaphore=12)
        AI->>CustSvc: GET /api/v1/customers/{cid}/activities
        AI->>NotifSvc: GET /api/v1/reminders?entityType=DEAL&entityId={did}
    end
    CustSvc-->>AI: Customer Activities
    NotifSvc-->>AI: Deal Reminders
    AI->>AI: Extract 23 Features per Active Deal (no future leakage)
    AI->>AI: Vectorized Batch predict_proba()
    AI->>AI: Compute Expected Revenue = sum(amount * winProbability)
    AI->>AI: Compare vs Weighted Forecast + Rank Top Potential & At-Risk Deals
    AI-->>GW: 200 OK DealForecastResponse
    GW-->>Admin: Render AiForecastSection + Recharts Charts
```

### 2.3. Kiến trúc Làm mới Điểm theo Sự kiện & Feature-Hash Invalidation

```mermaid
sequenceDiagram
    actor Sales as SALES User
    participant LeadSvc as Lead/Sales Service
    participant MQ as RabbitMQ Exchange
    participant AI as AI Service (:8089)
    participant Cache as SQLite Cache

    Sales->>LeadSvc: Cập nhật trạng thái Lead / Tạo lịch nhắc mới
    LeadSvc->>MQ: Publish LeadUpdated / DealStageChanged Event
    Note over AI,Cache: Cơ chế hiện tại (Zero-Stale Feature Hash):
    Sales->>AI: GET /api/v1/ai/leads/{id}/score
    AI->>LeadSvc: Fetch latest Lead & Reminders
    AI->>AI: Recompute SHA-256 feature_hash
    AI->>Cache: Lookup (LEAD, id, v1, new_feature_hash)
    Cache-->>AI: Miss (feature_hash changed -> auto invalidated!)
    AI->>AI: Re-run ML Inference & SHAP
    AI->>Cache: Cache New Prediction
    AI-->>Sales: Fresh Score & Updated Explanations
```

### 2.4. Luồng Huấn luyện, Kiểm định và Triển khai Phiên bản Mô hình

```mermaid
sequenceDiagram
    actor MLE as ML Engineer
    participant Prep as prepare_data.py
    participant Train as train_lead/deal_model.py
    participant Eval as evaluate_models.py
    participant Reg as Model Registry (models/*/v1)
    participant AI as AI Service (:8089)

    MLE->>Prep: Run deterministic dataset generator (seed=20261202)
    Prep-->>MLE: datasets/*.csv + dataset_manifest.json (SHA-256)
    MLE->>Train: Temporal Grouped Split + Tune 5 Models + Validate Calibration
    Train-->>Reg: Save pipeline.joblib + metadata.json
    Train-->>MLE: CSV Comparison + 10 PNG Charts
    MLE->>Eval: Reload joblib from disk & verify ROC-AUC drift < 1e-4
    Eval-->>MLE: artifact_verification.json (PASS)
    MLE->>AI: Restart / Reload with LEAD_MODEL_VERSION=v1, DEAL_MODEL_VERSION=v1
    AI->>Reg: Load Active Versions at Startup
    AI-->>MLE: GET /ready -> 200 OK (ready: true)
```

### 2.5. Luồng Xử lý Lỗi & Cô lập Sự cố (AI Service Failure Handling)

```mermaid
sequenceDiagram
    actor User as SALES / ADMIN User
    participant UI as React Frontend (:5173)
    participant GW as API Gateway (:8080)
    participant Core as Lead / Sales / Customer Services
    participant AI as AI Service (:8089 — DOWN or AI_ENABLED=false)

    User->>UI: Mở trang Danh sách Lead / Chi tiết Deal / Analytics
    par Core CRM Request
        UI->>GW: GET /api/v1/leads
        GW->>Core: Forward
        Core-->>UI: 200 OK (Dữ liệu CRM hiển thị đầy đủ 100%)
    and AI Request (Independent & Non-blocking)
        UI->>GW: GET /api/v1/ai/leads/ranking
        GW->>AI: Forward
        AI--xGW: Connection Refused / 503 Service Unavailable
        GW-->>UI: 500 / 503 Error
        UI->>UI: Graceful Degradation (ẩn badge / hiển thị thông báo tạm gián đoạn, không crash, không hiện điểm giả)
    end
```
