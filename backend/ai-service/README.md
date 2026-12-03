# STAPlus CRM — AI Machine Learning Microservice (`ai-service`)

Microservice độc lập (Python 3.13 + FastAPI + Scikit-learn + XGBoost + SHAP) chạy trên cổng `8089`, cung cấp:

- **AI Lead Scoring (30-day Conversion Prediction):** chấm điểm 0–100, xác suất chuyển đổi hiệu chỉnh (calibrated), mức độ ưu tiên (`VERY_HIGH` → `VERY_LOW`), giải thích SHAP tiếng Việt và gợi ý hành động tiếp theo.
- **AI Deal Win Prediction (60-day Win Prediction & Revenue Forecast):** dự đoán xác suất WON, phân loại rủi ro (`HIGH_POTENTIAL`, `MEDIUM_POTENTIAL`, `AT_RISK`), tính `Expected Revenue = Amount × Win Probability` và so sánh song song với Weighted Forecast truyền thống.
- **Loose Coupling & Security:** Không truy cập trực tiếp database của các service khác; giao tiếp qua REST nội bộ, xác thực độc lập Bearer JWT (`HS256`), chống IDOR/BOLA theo ownership và hỗ trợ tắt/bật qua `AI_ENABLED`.

## Lệnh nhanh (Local)

```bash
cd backend/ai-service

# 1. Tạo virtualenv & cài dependencies
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Sinh dữ liệu huấn luyện tổng hợp độc lập (không ghi vào DB CRM)
.venv/bin/python training/prepare_data.py

# 3. Huấn luyện, so sánh, hiệu chỉnh và lưu model artifacts + biểu đồ
.venv/bin/python training/train_lead_model.py
.venv/bin/python training/train_deal_model.py
.venv/bin/python training/evaluate_models.py

# 4. Chạy AI Service (port 8089)
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8089

# 5. Kiểm thử ML & API (Pytest)
.venv/bin/pytest -v
```

- **Swagger UI:** `http://localhost:8089/docs`
- **Health / Readiness:** `http://localhost:8089/health`, `http://localhost:8089/ready`
