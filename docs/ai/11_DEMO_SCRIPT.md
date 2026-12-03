# Demo Script — Kịch bản Trình diễn AI cho Giảng viên (SOA – INT3505E)

Thời lượng đề xuất: **10 – 12 phút**. Sử dụng nguyên vẹn 21 tài khoản và dữ liệu demo có sẵn (không chỉnh sửa mật khẩu hay dữ liệu gốc).

---

## Chuẩn bị trước khi demo

1. Kiểm tra toàn bộ dịch vụ đang chạy:
   ```bash
   ./status.sh
   curl -s http://localhost:8089/health
   ```
2. Mở trình duyệt tại `http://localhost:5173`.
3. Mở sẵn Postman import file `STAPlus_AI_Postman_Collection.json` (điền biến mật khẩu trong Environment khi trình diễn).

---

## Kịch bản 9 bước trình diễn trực tiếp

### Bước 1 — Chứng minh kiến trúc Polyglot SOA & Model Registry (1 phút)
- Chạy `curl http://localhost:8089/health` và `curl http://localhost:8089/ready`.
- Giải thích: `ai-service` viết bằng Python/FastAPI chạy độc lập ở port `8089`, nạp artifact thật (`pipeline.joblib` + `metadata.json`), **không kết nối PostgreSQL** của bất kỳ Java microservice nào.

### Bước 2 — SALES đăng nhập & xem Top Lead ưu tiên trên Dashboard (1.5 phút)
- Đăng nhập tài khoản **SALES**: `sales01@crm.example` / `Sales@123` (*Trần Minh Đức*).
- Tại **Trang chủ (Sales Dashboard)**, chỉ vào khối **Khách hàng cần ưu tiên** hiển thị Top 5 Lead do ML xếp hạng (ví dụ: *Lê Văn Hoàng — 68/100 — Cao*).

### Bước 3 — Danh sách Lead tích hợp AI Score, Sắp xếp & Lọc mức ưu tiên (1 phút)
- Vào mục **Lead**.
- Chỉ rõ cột **Điểm AI & Ưu tiên**, thử lọc theo mức ưu tiên và sắp xếp theo điểm AI.
- Nhấn mạnh: SALES01 chỉ thấy các Lead thuộc phạm vi phụ trách của mình.

### Bước 4 — Chi tiết Lead & Explainable AI bằng SHAP (1.5 phút)
- Nhấp vào **Lead #1 — Lê Văn Hoàng (Công ty CP Dược phẩm Vinamed)**.
- Quan sát thẻ **Phân tích tiềm năng khách hàng (`lead-scoring-v1 · DEMO`)**:
  - Điểm tiềm năng `68/100`, Xác suất chuyển đổi 30 ngày `67.7%`, Mức ưu tiên `Cao`.
  - **Yếu tố tác động tích cực (SHAP):** Trạng thái `QUALIFIED`, có tín hiệu ngân sách trong ghi chú, đã hoàn thành 3 lịch chăm sóc.
  - **Yếu tố cần cải thiện (SHAP):** Có 5 lịch chăm sóc quá hạn.
  - **Gợi ý hành động tiếp theo** + nút hành động nhanh (*Đặt lịch tư vấn*, *Gọi điện*, *Gửi email*).
- Nhấn nút **Cập nhật phân tích** để chứng minh inference chạy trực tiếp qua API Gateway.

### Bước 5 — AI Deal Win Prediction trên Pipeline Kanban & Chi tiết Deal (1.5 phút)
- Chuyển sang mục **Cơ hội (Deals)** ở dạng Kanban: các thẻ Deal đang mở hiển thị badge xác suất chốt AI + doanh thu kỳ vọng (các Deal đã WON/LOST không hiển thị dự đoán).
- Mở **Deal #4 — Triển khai hệ thống POS cho 4 chi nhánh Ánh Dương (450.000.000 ₫)**:
  - Xem thẻ **Phân tích khả năng chốt hợp đồng (`deal-prediction-v1 · DEMO`)**: Xác suất WON 60 ngày, Doanh thu kỳ vọng (`Amount × Win Probability`), Yếu tố thuận lợi, Yếu tố rủi ro (SHAP) và Gợi ý hành động.

### Bước 6 — ADMIN xem AI Revenue Forecast & So sánh Weighted Forecast (1.5 phút)
- Đăng xuất và đăng nhập tài khoản **ADMIN**: `admin@crm.example` / `Admin@123`.
- Vào mục **Phân tích (Analytics)**:
  - Quan sát 4 KPI so sánh trực diện:
    1. **Tổng giá trị Pipeline (39 Deal mở):** `5.928.767.000 ₫`
    2. **Weighted Forecast (theo giai đoạn):** `2.731.912.700 ₫`
    3. **AI Expected Revenue (ML 60 ngày):** `974.971.205 ₫`
    4. **Doanh thu đã chốt WON (48 Deal):** `9.994.928.000 ₫`
  - Xem 2 biểu đồ phân bố xác suất WON & mức độ ưu tiên Lead, cùng 2 danh sách **Top Deal tiềm năng cao** và **Deal có nguy cơ đình trệ**.
  - Bấm nút **Dark Mode** trên thanh công cụ để chứng minh giao diện hỗ trợ tốt cả Light Mode và Dark Mode.

### Bước 7 — Chứng minh Bảo mật RBAC & Chống IDOR trên Postman (1 phút)
- Chạy nhanh Folder **6. Model Metadata** & **7. Negative Cases** trên Postman:
  - `ADMIN` gọi `GET /api/v1/ai/models` → `200 OK` (xem thông tin mô hình & ROC-AUC).
  - `SALES` gọi `GET /api/v1/ai/models` → `403 Forbidden`.
  - `SUPPORT` (`support01@crm.example`) gọi `/api/v1/ai/leads/ranking` → `403 Forbidden` (chặn ngay từ API Gateway).
  - `SALES 01` gọi điểm của Lead/Deal thuộc `SALES 02` → `403 Forbidden` (chống IDOR/BOLA).

### Bước 8 — Chứng minh Cô lập Sự cố (Failure Isolation) (1 phút)
- Tạm dừng `ai-service` (port `8089`).
- Tải lại trang **Lead** và **Cơ hội**: toàn bộ dữ liệu CRM vẫn hoạt động bình thường 100%, không crash trang, không hiển thị điểm giả.
- Khởi động lại `ai-service` → các thẻ AI tự động khôi phục.

### Bước 9 — Minh bạch Học thuật & Khả năng mở rộng (1 phút)
- Trình bày 10 biểu đồ đánh giá trong `backend/ai-service/reports/charts/` (ROC/PR, Calibration, Confusion Matrix, Feature Importance, SHAP Summary).
- Giải thích rõ nhãn `modelStatus: "DEMO"` và lộ trình thu thập lịch sử chuyển trạng thái thực để huấn luyện `v2` (`PRODUCTION`) mà không phải sửa code ứng dụng.
