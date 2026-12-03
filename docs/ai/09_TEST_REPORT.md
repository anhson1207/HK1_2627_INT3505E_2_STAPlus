# Test Report — Báo cáo Kiểm thử Tổng thể STAPlus AI

Tất cả các bài kiểm thử dưới đây đều được thực thi trực tiếp trên hệ thống thật tại ngày **02/12/2026**. Không có số liệu ước đoán hoặc đánh dấu PASS giả.

---

## 1. Tổng hợp kết quả kiểm thử

| Hạng mục kiểm thử | Công cụ / Bộ test | Kết quả | Ghi chú |
|---|---|---:|---|
| **ML Unit & Anti-Leakage Tests** | `pytest` (`tests/test_ml_pipeline.py`) | **6 / 6 PASS** | Kiểm tra forbidden columns, zero entity overlap, missing/unseen values, future activity blocking, deterministic joblib reload, metadata DEMO status |
| **FastAPI API, RBAC, IDOR & Flag Tests** | `pytest` (`tests/test_api.py`) | **5 / 5 PASS** | Health/ready, JWT/RBAC, IDOR Lead/Deal, 409 terminal status, `AI_ENABLED=false` → 503 |
| **API Gateway RBAC Unit Tests** | `./mvnw test` (`GatewayIdentityFilterTest`) | **13 / 13 PASS** | Bao gồm 2 test mới chặn `SUPPORT` trên `/api/v1/ai/**` và `SALES` trên `/api/v1/ai/models/**` |
| **Frontend Static Analysis & Build** | `npm run lint && npm run build` | **0 errors, 0 warnings** | ESLint + TypeScript `tsc` + Vite production bundle |
| **Live Postman Collection (Full 8 Folders)** | `STAPlus_AI_Postman_Collection.json` | **39 / 39 PASS** | Bao gồm Auth, Ranking, Lead Scoring, Forecast, Deal Prediction, Model Metadata, 8 Negative Cases, 11-step E2E + Cleanup |
| **Live Failure Isolation Test** | Stop `:8089` → Call CRM & AI endpoints | **PASS** | Khi `ai-service` dừng: Login `200`, Leads `200`, Customers `200`, Deals `200`, Chat `200`; AI trả `500/503` không ảnh hưởng CRM lõi |
| **Live Chrome E2E & Visual Verification** | Playwright (system Chrome) | **PASS (0 pageerror)** | Kiểm tra SALES (Lead Detail, Deal Detail, Deal Kanban), ADMIN (Analytics Light Mode + Dark Mode), SUPPORT (không hiện AI Forecast) |

---

## 2. Kết quả Benchmark Hiệu năng thực tế (qua API Gateway `:8080`)

| Tác vụ đo | Chế độ | Độ trễ thực đo |
|---|---|---:|
| `POST /api/v1/ai/leads/{id}/predict?forceRefresh=true` | Cold Inference (HTTP fetch + ML + SHAP) | **131.0 ms** |
| `GET /api/v1/ai/leads/{id}/score` (10 lần liên tiếp) | Warm Cache Hit | **P50 = 99.4 ms \| P95 = 130.8 ms** |
| `POST /api/v1/ai/leads/predict-batch` (5 Leads, forceRefresh) | Parallel Batch | **348.9 ms** |
| `GET /api/v1/ai/leads/ranking?page=0&size=20` (13 Leads SALES01) | Batch Ranking | **482.1 ms** |
| `POST /api/v1/ai/deals/{id}/predict?forceRefresh=true` | Cold Inference (HTTP fetch + ML + SHAP) | **180.6 ms** |
| `GET /api/v1/ai/deals/{id}/score` (10 lần liên tiếp) | Warm Cache Hit | **P50 = 124.1 ms \| P95 = 181.4 ms** |
| `POST /api/v1/ai/deals/predict-batch` (5 Deals, forceRefresh) | Parallel Batch | **642.9 ms** |
| `GET /api/v1/ai/deals/forecast` (ADMIN — 39 Active Deals toàn công ty) | Full Pipeline Forecast | **2,142.4 ms** |

*(Ghi chú: Độ trễ bao gồm toàn bộ chi phí mạng loopback qua API Gateway → AI Service → gọi đồng thời Lead/Sales/Customer/Notification Services; riêng bước suy luận ML trên CPU chỉ mất < 5 ms).*

---

## 3. Các lỗi thực tế đã phát hiện và khắc phục trong quá trình kiểm thử

1. **Chữ ký JWT `HS384` từ Java `auth-service`:** `auth-service` dùng `Keys.hmacShaKeyFor` với secret 63 byte nên tự chọn thuật toán `HS384`. Đã cập nhật `app/core/security.py` hỗ trợ `["HS256", "HS384", "HS512"]`.
2. **Sai lệch làm tròn `expectedRevenue`:** Đã chuẩn hóa làm tròn `winProbability` 4 chữ số thập phân trước khi tính `round(amount * winProbability, 2)` để công thức khớp tuyệt đối.
3. **Phân trang đặc thù `pgNum`/`pgSize` tại `sales-service`:** Kiểm thử live phát hiện `GET /deals?page=0&size=100` bị `DealFilterRequest` bỏ qua và lặp lại trang 0. Đã sửa `CrmServiceClient.list_all_accessible_deals()` dùng `pgNum`/`pgSize` + khử trùng lặp `deal.id`, thu đủ toàn bộ **39 Deal mở** không trùng lặp.
4. **Query kế thừa `findByCustomerIdOrLegacySalesId` tại `sales-service`:** Đã lọc chặt `d.get("customerId") == customer_id` trong `get_customer_deals()` giúp xác suất dự đoán đơn lẻ khớp 100% với trang Forecast (`Deal #3: winScore=23` ở cả hai endpoint).

---

## 4. Ảnh chụp kiểm thử giao diện E2E (Chrome)

- [01_sales_dashboard_ai_priority.png](./screenshots/01_sales_dashboard_ai_priority.png)
- [02_lead_list_ai_score.png](./screenshots/02_lead_list_ai_score.png)
- [03_lead_detail_ai_insights.png](./screenshots/03_lead_detail_ai_insights.png)
- [04_deal_kanban_ai_badges.png](./screenshots/04_deal_kanban_ai_badges.png)
- [05_analytics_ai_forecast.png](./screenshots/05_analytics_ai_forecast.png)
- [06_deal_detail_ai_prediction.png](./screenshots/06_deal_detail_ai_prediction.png)
- [07_analytics_ai_forecast_dark.png](./screenshots/07_analytics_ai_forecast_dark.png)
