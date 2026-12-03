# API Contract — Đặc tả Giao tiếp STAPlus AI Service

Tài liệu tóm tắt hợp đồng API của phân hệ AI (đặc tả OpenAPI 3.0 đầy đủ xem tại [openapi-ai.yaml](./openapi-ai.yaml) và bộ kiểm thử Postman tại [STAPlus_AI_Postman_Collection.json](../../STAPlus_AI_Postman_Collection.json)).

---

## 1. Base URL & Authentication

- **Qua API Gateway (khuyến nghị):** `http://localhost:8080`
- **Direct Health Check:** `http://localhost:8089`
- **Header bắt buộc:** `Authorization: Bearer <JWT_ACCESS_TOKEN>` (hỗ trợ `HS256`/`HS384`/`HS512`).
- **Swagger UI trực tiếp từ FastAPI:** `http://localhost:8089/docs` và `http://localhost:8089/openapi.json`.

---

## 2. Ma trận Phân quyền (RBAC & IDOR)

| Endpoint | ADMIN / MANAGER | SALES | SUPPORT | Chưa đăng nhập |
|---|---|---|---|---|
| `POST /api/v1/ai/leads/{id}/predict` | 200 (mọi Lead mở) | 200 (chỉ Lead của mình) / 403 (Lead người khác) | 403 | 401 |
| `GET /api/v1/ai/leads/{id}/score` | 200 (mọi Lead mở) | 200 (chỉ Lead của mình) / 403 (Lead người khác) | 403 | 401 |
| `POST /api/v1/ai/leads/predict-batch` | 200 (tối đa 50) | 200 (chỉ Lead của mình) | 403 | 401 |
| `GET /api/v1/ai/leads/ranking` | 200 (toàn công ty) | 200 (tự lọc theo `assignedUserId`) | 403 | 401 |
| `POST /api/v1/ai/deals/{id}/predict` | 200 (mọi Deal mở) | 200 (chỉ Deal của mình) / 403 (Deal người khác) | 403 | 401 |
| `GET /api/v1/ai/deals/{id}/score` | 200 (mọi Deal mở) | 200 (chỉ Deal của mình) / 403 (Deal người khác) | 403 | 401 |
| `POST /api/v1/ai/deals/predict-batch` | 200 (tối đa 50) | 200 (chỉ Deal của mình) | 403 | 401 |
| `GET /api/v1/ai/deals/forecast` | 200 (toàn công ty) | 200 (pipeline của mình) | 403 | 401 |
| `GET /api/v1/ai/models` | 200 | **403** | **403** | 401 |
| `GET /api/v1/ai/models/{type}/metrics` | 200 | **403** | **403** | 401 |
| `GET /health`, `GET /ready` (`:8089`) | 200 | 200 | 200 | 200 |

---

## 3. Quy ước Mã lỗi & Giới hạn

- `401 Unauthorized`: Thiếu token, token sai chữ ký hoặc hết hạn.
- `403 Forbidden`: Sai vai trò RBAC (`SUPPORT`, `SALES` gọi `/models`) hoặc vi phạm IDOR (`SALES` truy cập Lead/Deal của nhân viên khác).
- `404 Not Found`: `leadId`, `dealId` hoặc `modelType` không tồn tại.
- `409 Conflict`: Lead đã ở trạng thái `CONVERTED`/`LOST` hoặc Deal đã ở trạng thái `WON`/`LOST` (chỉ dự đoán thực thể đang mở).
- `422 Unprocessable Entity`: `leadIds`/`dealIds` rỗng hoặc vượt quá giới hạn tối đa **50 phần tử/batch**, hoặc tham số query sai kiểu.
- `503 Service Unavailable`: `AI_ENABLED=false`, mô hình chưa tải xong hoặc dịch vụ CRM nguồn không phản hồi.

---

## 4. Ví dụ Payload thực tế

### 4.1. `POST /api/v1/ai/leads/1/predict` (200 OK)

```json
{
  "leadId": 1,
  "conversionProbability": 0.6774,
  "score": 68,
  "priority": "HIGH",
  "predictionHorizonDays": 30,
  "modelVersion": "lead-scoring-v1",
  "modelStatus": "DEMO",
  "explanations": [
    {
      "featureName": "status",
      "displayName": "Trạng thái chăm sóc hiện tại",
      "featureValue": "QUALIFIED",
      "impactDirection": "POSITIVE",
      "importance": 0.7812,
      "description": "Trạng thái QUALIFIED làm tăng mạnh khả năng chuyển đổi trong 30 ngày."
    },
    {
      "featureName": "overdue_follow_up_count",
      "displayName": "Số lịch chăm sóc quá hạn",
      "featureValue": 5,
      "impactDirection": "NEGATIVE",
      "importance": 0.4125,
      "description": "Có lịch nhắc quá hạn làm giảm xác suất chuyển đổi."
    }
  ],
  "recommendedActions": [
    "Hoàn thành ngay các lịch chăm sóc đang quá hạn để tránh mất cơ hội.",
    "Ưu tiên chuyển đổi Lead thành Khách hàng và tạo Deal báo giá chính thức."
  ],
  "predictedAt": "2026-12-02T05:18:10Z",
  "cached": false
}
```

### 4.2. `GET /api/v1/ai/deals/forecast` (ADMIN — 200 OK)

```json
{
  "totalActiveDeals": 39,
  "totalPipelineValue": 5928767000.0,
  "weightedForecastValue": 2731912700.0,
  "aiExpectedRevenue": 974971205.0,
  "wonDealsCount": 48,
  "wonDealsValue": 9994928000.0,
  "currency": "VND",
  "predictionHorizonDays": 60,
  "modelVersion": "deal-prediction-v1",
  "modelStatus": "DEMO",
  "topPotentialDeals": [ ... ],
  "atRiskDeals": [ ... ],
  "probabilityDistribution": [
    { "bucket": "0-20%", "count": 32 },
    { "bucket": "20-40%", "count": 6 },
    { "bucket": "40-60%", "count": 1 },
    { "bucket": "60-80%", "count": 0 },
    { "bucket": "80-100%", "count": 0 }
  ],
  "generatedAt": "2026-12-02T05:13:50Z"
}
```
