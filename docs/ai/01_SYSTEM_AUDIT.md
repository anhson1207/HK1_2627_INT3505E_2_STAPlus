# Phase 0 — System Audit & AI Integration Design (`STAPlus CRM`)

- **Ngày audit:** 2026-12-02
- **Repository:** `CRM-SOA` (STAPlus CRM — SOA INT3505E)
- **Mục tiêu:** Đánh giá toàn diện kiến trúc, mã nguồn, dữ liệu thực tế và thiết kế tích hợp Machine Learning (`backend/ai-service`, port `8089`) không phá vỡ hệ thống hiện có.

---

## 1. Kiến trúc hệ thống hiện tại

### 1.1. Backend Microservices (Java 21 / Spring Boot 4.0)

| Service | Port | Database | Vai trò hiện tại |
|---|---:|---|---|
| `api-gateway` | 8080 | — | Entry point, JWT validation (`GatewayIdentityFilter`), inject `X-User-Id/Role/Email`, strip spoofed headers, CORS dedup |
| `auth-service` | 8081 | `crm_db` | Login/Register/Refresh JWT (Access 24h, Refresh 30d), RBAC, Organization, Invitations, Users, Audit Logs, `/api/v1/internal/users/**` |
| `lead-service` | 8082 | `crm_db` | CRUD Lead, Search/Filter, Auto-assignment, Webhook public (`POST /api/v1/leads/webhook/**`), Convert Lead → Customer + Deal |
| `customer-service` | 8083 | `crm_db` | CRUD Customer, Customer Activities (`CALL`, `EMAIL`, `MEETING`, `NOTE`) |
| `sales-service` | 8084 | `sales_db` | CRUD Deal, Kanban stage transitions (`NEW`, `QUALIFIED`, `PROPOSAL`, `NEGOTIATION`, `WON`, `LOST`), Discount Approval, Weighted Forecast, RabbitMQ event publisher |
| `support-service` | 8085 | `sales_db` | CRUD Ticket, SLA deadline, Auto/Manual assignment, RabbitMQ `ticket.assigned` publisher |
| `chat-service` | 8086 | `chat_db` | Direct/Group chat, WebSocket/STOMP, File upload, Colleague search via `X-Internal-Key` |
| `notification-service` | 8087 | `sales_db` | Notifications, RabbitMQ consumers, Follow-up Reminders (`/api/v1/reminders`) |
| `analytics-service` | 8088 | `sales_db` | Dashboard stats, Revenue, Funnel, Lead Sources, Deal Stages, Sales Performance |

- **Hạ tầng:** PostgreSQL 16 (`:5432` — `crm_db`, `sales_db`, `chat_db`), RabbitMQ 4.4.1 (`:5672` / `:15672` — exchange `crm.events`).
- **Frontend:** React 19 + TypeScript + Vite (`:5173`), Tailwind CSS + MUI v7 + Recharts + Zustand (`authStore`). Hỗ trợ Light Mode & Dark Mode (biến CSS `--crm-*`).
- **Deployment hiện tại:** Chưa có `docker-compose.yml` ở thư mục gốc; vận hành local bằng `start-backend.sh`, `status.sh`, `stop-backend.sh` và `.env`. Cần bổ sung `backend/ai-service/Dockerfile`, `docker-compose.yml` và tích hợp vào bộ script local.

---

## 2. Thành phần có thể tái sử dụng

1. **API Gateway (`GatewayConfig.java`, `GatewayIdentityFilter.java`):**
   - Đã chuẩn hóa JWT verification (`HS256` với `JWT_SECRET`), chặn tài khoản `PENDING/DISABLED/UNASSIGNED`, chặn `SALES`/`SUPPORT` truy cập `/api/v1/analytics` & `/api/v1/admin`, và tự động strip header giả mạo `X-User-*`.
   - Có thể thêm route `/api/v1/ai/**` → `http://localhost:8089` (hoặc `AI_SERVICE_URL`) và chặn `SUPPORT` tại cả Gateway lẫn `ai-service`.
2. **Inter-service Security Convention:**
   - `INTERNAL_SERVICE_KEY` (header `X-Internal-Key`) đã được dùng giữa `chat-service` và `auth-service`.
   - `ai-service` vừa xác thực lại JWT từ `Authorization: Bearer ...` (defense-in-depth, không tin header client tự gửi) vừa chuyển tiếp JWT + `X-Internal-Key` khi gọi API của `lead-service`, `customer-service`, `sales-service`, `notification-service`.
3. **Frontend Design System & Charts:**
   - Hệ thống class `.crm-card`, `.crm-kpi`, `.crm-status`, `.crm-board`, `.crm-table`, Recharts đã có sẵn và hỗ trợ Light/Dark mode.
   - `RoleGuard` và `rolePermissions.ts` đã kiểm soát truy cập theo role (`ADMIN`, `MANAGER`, `SALES`, `SUPPORT`).
   - `DealListPage` / `DealKanbanPage` / `AnalyticsPage` đã có sẵn Weighted Forecast (`dealService.getForecast()`), có thể bổ sung AI Forecast song song để so sánh.

---

## 3. Thực trạng dữ liệu & Feature khả dụng

### 3.1. Thống kê dữ liệu thực tế trong PostgreSQL (tại 2026-12-02)

- **`crm_db.leads`:** `222` bản ghi (`CONVERTED: 108`, `NEW: 34`, `CONTACTED: 34`, `QUALIFIED: 30`, `LOST: 16`). Không có missing email/phone/company/notes, không trùng email. Phạm vi thời gian: `2026-06-04` → `2026-12-02`.
- **`crm_db.customers`:** `116` bản ghi.
- **`crm_db.customer_activities`:** `312` bản ghi (`CALL: 103`, `EMAIL: 103`, `NOTE: 101`, `MEETING: 5`).
- **`sales_db.deals`:** `98` bản ghi (`WON: 48`, `NEW: 13`, `PROPOSAL: 12`, `NEGOTIATION: 12`, `LOST: 11`, `QUALIFIED: 2`). `13` deal có chiết khấu (`APPROVED: 5`, `PENDING: 2`, `REJECTED: 1`). Giá trị từ `6.510.000` đến `1.150.000.000` VNĐ (trung bình `~172,9 triệu`). Phạm vi thời gian: `2026-06-07` → `2026-12-02`.
- **`sales_db.follow_up_reminders`:** `72` bản ghi (`LEAD: 23`, `CUSTOMER: 23`, `DEAL: 26`; `COMPLETED: 22`, `PENDING: 50`).

### 3.2. Feature có sẵn để tính toán thực tế (không leakage)

- **Lead Scoring (30-day conversion horizon):**
  - Từ `lead-service`: `source`, `status` (chỉ nhận các trạng thái đang hoạt động `NEW`, `CONTACTED`, `QUALIFIED`), `has_valid_email`, `has_valid_phone`, `is_corporate_email`, `has_company`, `has_notes`, `notes_length`, `contact_completeness`, `has_budget_signal` & `has_quantity_signal` (trích xuất từ `notes` bằng regex chuẩn hóa, không dùng cột giả), `lead_age_days`, `days_since_last_update`, `is_assigned`.
  - Từ `notification-service` (`/api/v1/reminders?entityType=LEAD&entityId={id}`): `follow_up_count`, `completed_follow_up_count`, `overdue_follow_up_count`, `follow_up_completion_rate`.
- **Deal Win Prediction (60-day win horizon):**
  - Từ `sales-service`: `amount`, `log_amount`, `stage` (chỉ trạng thái mở `NEW`, `QUALIFIED`, `PROPOSAL`, `NEGOTIATION`), `deal_age_days`, `days_since_last_update`, `has_expected_close_date`, `days_to_expected_close`, `discount_requested`, `discount_percentage`, `discount_approval_status`, `has_description`.
  - Từ `customer-service` (`/api/v1/customers/{customerId}/activities`): `customer_interaction_count`, `customer_call_count`, `customer_email_count`, `customer_meeting_count`, `days_since_last_activity`.
  - Từ `sales-service` (`/deals/customer/{customerId}` — chỉ tính các Deal đã đóng *trước* thời điểm quan sát, loại trừ Deal hiện tại): `customer_hist_deal_count`, `customer_hist_won_count`, `customer_hist_won_value`, `customer_hist_win_rate`.
  - Từ `notification-service` (`/api/v1/reminders?entityType=DEAL&entityId={id}`): `follow_up_count`, `completed_follow_up_count`, `overdue_follow_up_count`.

### 3.3. Feature còn thiếu trong schema hiện tại & quyết định kỹ thuật

| Feature trong đặc tả | Thực tế DB hiện tại | Quyết định kỹ thuật |
|---|---|---|
| `industry`, `companySize`, `estimatedBudget` | Không có cột riêng trong bảng `leads` | Không tạo cột giả. Trích xuất tín hiệu ngữ cảnh từ `notes` (`has_budget_signal`, `has_quantity_signal`, `notes_length`) và `is_corporate_email`. |
| `lead_status_history` / `stageTransitionCount` / `daysInCurrentStage` / `convertedAt` | Chưa có bảng lịch sử chuyển trạng thái riêng | Không giả lập từ snapshot cuối (tránh data leakage). Dùng `lead_age_days` và `days_since_last_update` thực tế từ `created_at` / `updated_at`. |
| `interactionCount` cấp Lead | Bảng `customer_activities` gắn với `customer_id`, chưa gắn `lead_id` | Dùng `follow_up_count`, `completed_follow_up_count`, `overdue_follow_up_count` cấp Lead từ `follow_up_reminders`. |
| Số lượng mẫu lịch sử để train ML | `222` Lead và `98` Deal (không có snapshot lịch sử thời điểm quá khứ) | **Không đủ mẫu lịch sử có snapshot không leakage.** Sinh bộ dữ liệu **synthetic thời gian** độc lập lưu riêng trong `backend/ai-service/datasets/` (`15.000` Lead snapshots, `8.000` Deal snapshots) có nhiễu thực tế, đánh dấu rõ `modelStatus: "DEMO"`. Không chèn dữ liệu train vào DB CRM. |

---

## 4. Vấn đề tích hợp & biện pháp xử lý

1. **Ownership & IDOR (`SALES` chỉ được dự đoán Lead/Deal thuộc quyền truy cập):**
   - `ai-service` xác thực JWT độc lập (`PyJWT` + `JWT_SECRET`), kiểm tra `role` (`SUPPORT` và `UNASSIGNED` bị từ chối `403`), sau đó gọi API downstream bằng chính JWT của người dùng và kiểm tra thêm `assignedUserId == userId` (Lead) hoặc `salesId == userId` / owner match (Deal) đối với `SALES`.
2. **Định dạng route không đồng nhất giữa các service:**
   - `lead-service` dùng `/api/v1/leads`, `customer-service` dùng `/api/v1/customers`, `notification-service` dùng `/api/v1/reminders`, còn `sales-service` dùng `/deals` (không có prefix `/api/v1`). `ai-service` HTTP client sẽ cấu hình chuẩn từng base path.
3. **Failure Isolation (Resilience):**
   - Mọi cuộc gọi downstream từ `ai-service` đều có timeout (`3.5s`), retry giới hạn cho GET an toàn.
   - Trên Frontend, mọi khối AI đều được bọc độc lập với loading/error/unavailable state riêng: khi tắt `ai-service` (`:8089`), toàn bộ CRM vẫn hoạt động 100% bình thường, không crash và không hiện điểm giả.
4. **Hiệu năng bảng danh sách & Ranking:**
   - Sử dụng prediction cache riêng của `ai-service` (SQLite + in-memory TTL, khóa theo `(entityType, entityId, modelVersion, featureHash)`) + batch inference (`POST /api/v1/ai/leads/predict-batch`, `POST /api/v1/ai/deals/predict-batch`) để tránh gọi N+1.

---

## 5. Thiết kế triển khai đề xuất

- **Microservice mới:** `backend/ai-service` (Python 3.13 + FastAPI + Uvicorn + Scikit-learn + XGBoost + SHAP + Joblib, port `8089`).
- **Model Registry:** `backend/ai-service/models/lead_scoring/v1/` và `backend/ai-service/models/deal_prediction/v1/` (`pipeline.joblib`, `metadata.json`).
- **Explainable AI:** `SHAP TreeExplainer` (cho mô hình cây) hoặc `LinearExplainer` / linear contribution (cho Logistic Regression) + Permutation Importance toàn cục, ánh xạ tên feature kỹ thuật sang tiếng Việt tự nhiên, phân tách rõ **ML prediction** và **Business Rules recommendation**.
- **Gateway Routing:** `/api/v1/ai/**` → `AI_SERVICE_URL` (`http://localhost:8089`), chặn `SUPPORT` với `403`.
- **Frontend UI (áp dụng nguyên tắc Impeccable Operate mode — tiết chế, đồng nhất design system):**
  - `LeadListPage` / `LeadTable`: cột AI Score + badge mức độ ưu tiên + lọc ưu tiên + sắp xếp theo điểm.
  - `LeadDetailPage`: thẻ *Phân tích tiềm năng khách hàng* (score, xác suất 30 ngày, yếu tố tích cực/tiêu cực, gợi ý hành động có nút thực hiện nhanh, nút cập nhật phân tích, badge trạng thái mô hình `DEMO`).
  - `SalesDashboard`: khu vực *Khách hàng cần ưu tiên* (Top Lead điểm cao nhất).
  - `DealKanbanPage`: hiển thị xác suất WON & doanh thu kỳ vọng gọn gàng trên thẻ Deal đang mở (ẩn với `WON`/`LOST`).
  - `DealDetailPage`: thẻ *Phân tích khả năng chốt hợp đồng* (xác suất 60 ngày, Expected Revenue, Risk Level, giải thích & gợi ý).
  - `AnalyticsPage`: so sánh *Tổng Pipeline*, *Weighted Forecast truyền thống* và *AI Revenue Forecast*, Top Deal tiềm năng, Deal có rủi ro, phân bố ưu tiên Lead & xác suất WON bằng Recharts.

---

## 6. Danh sách file dự kiến tạo & chỉnh sửa

### Tạo mới
- `backend/ai-service/` (toàn bộ FastAPI app, ML feature engineering, training/evaluation scripts, model artifacts v1, reports & charts, pytest suite, `Dockerfile`, `requirements.txt`, `.env.example`, `README.md`)
- `docker-compose.yml` (cấu hình đầy đủ tích hợp `ai-service` + hạ tầng)
- `frontend/src/types/ai.ts`, `frontend/src/services/aiService.ts`
- `frontend/src/components/ai/LeadAiInsightsCard.tsx`, `frontend/src/components/ai/DealAiPredictionCard.tsx`, `frontend/src/components/ai/AiForecastSection.tsx`, `frontend/src/components/ai/PriorityBadge.tsx`
- `STAPlus_AI_Postman_Collection.json`
- `docs/ai/01_SYSTEM_AUDIT.md` → `docs/ai/12_IMPLEMENTATION_SUMMARY.md`

### Chỉnh sửa
- `backend/api-gateway/src/main/java/api_gateway/config/GatewayConfig.java`
- `backend/api-gateway/src/main/java/api_gateway/jwt/GatewayIdentityFilter.java`
- `backend/api-gateway/src/main/resources/application.properties`
- `backend/api-gateway/src/test/java/api_gateway/jwt/GatewayIdentityFilterTest.java`
- `.env.example`, `.env`, `start-backend.sh`, `status.sh`, `stop-backend.sh`
- `frontend/src/pages/leads/LeadListPage.tsx`, `frontend/src/components/leads/LeadTable.tsx`, `frontend/src/pages/leads/LeadDetailPage.tsx`
- `frontend/src/components/dashboard/SalesDashboard.tsx`
- `frontend/src/pages/deals/DealKanbanPage.tsx`, `frontend/src/components/deals/DealKanbanColumn.tsx`, `frontend/src/pages/deals/DealDetailPage.tsx`
- `frontend/src/pages/analytics/AnalyticsPage.tsx`
