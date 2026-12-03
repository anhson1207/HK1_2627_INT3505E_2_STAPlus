# Data Dictionary — STAPlus CRM AI Machine Learning

Tài liệu mô tả đầy đủ các trường đặc trưng (features), nhãn mục tiêu (target), kiểu dữ liệu, nguồn trích xuất từ microservice và quy tắc chống rò rỉ dữ liệu (data leakage prevention) cho cả hai mô hình Machine Learning trong STAPlus CRM.

---

## 1. Mô hình 1: AI Lead Scoring (`lead-scoring-v1`)

- **Bài toán:** Binary Classification — dự đoán khả năng một Lead đang được chăm sóc chuyển đổi thành Customer trong **30 ngày** tiếp theo.
- **Định nghĩa nhãn (`converted_within_30d`):**
  - `1`: Lead chuyển đổi thành Customer trong vòng 30 ngày kể từ thời điểm quan sát (`as_of_time`).
  - `0`: Lead không chuyển đổi trong cửa sổ 30 ngày, với điều kiện đã quan sát đủ ≥ 30 ngày (không gán nhãn `0` cho Lead mới tạo chưa đủ cửa sổ quan sát).
- **Nguồn dữ liệu tại thời điểm inference:** `lead-service` (`GET /api/v1/leads/{id}`) và `notification-service` (`GET /api/v1/reminders?entityType=LEAD&entityId={id}`). Không đọc trực tiếp PostgreSQL.

### 1.1. Danh sách 18 đặc trưng đầu vào

| # | Tên Feature | Nhóm | Kiểu | Nguồn trích xuất / Công thức | Ghi chú & Giá trị thiếu |
|---|---|---|---|---|---|
| 1 | `source` | Categorical | `string` | `lead.source` (`WEBSITE`, `FACEBOOK`, `REFERRAL`, `GOOGLE_ADS`, `EVENT`, `PHONE`, `ZALO`, `EMAIL`, `OTHER`) | Chuẩn hóa uppercase; thiếu → `"UNKNOWN"` |
| 2 | `status` | Categorical | `string` | `lead.status` tại thời điểm quan sát (`NEW`, `CONTACTED`, `QUALIFIED`, `NURTURING`) | Chặn `CONVERTED`/`LOST` bằng HTTP `409 Conflict` |
| 3 | `has_valid_email` | Numeric (0/1) | `int` | Regex kiểm tra định dạng email chuẩn trên `lead.email` | Thiếu/sai định dạng → `0` |
| 4 | `has_valid_phone` | Numeric (0/1) | `int` | Kiểm tra `lead.phone` sau khi bỏ ký tự phân tách có ≥ 9 chữ số | Thiếu → `0` |
| 5 | `is_corporate_email` | Numeric (0/1) | `int` | `has_valid_email == 1` và domain không thuộc nhóm miễn phí (`gmail.com`, `yahoo.com`, `outlook.com`, `hotmail.com`, `icloud.com`) | Phản ánh mức độ B2B |
| 6 | `has_company` | Numeric (0/1) | `int` | `lead.company` không rỗng và độ dài ≥ 2 ký tự | Thiếu → `0` |
| 7 | `has_notes` | Numeric (0/1) | `int` | `lead.notes` không rỗng | Thiếu → `0` |
| 8 | `notes_length` | Numeric | `int` | Độ dài ký tự của `lead.notes` (clip `[0, 1000]`) | Thiếu → `0` |
| 9 | `contact_completeness` | Numeric | `float [0,1]` | Trung bình cộng của `[has_valid_email, has_valid_phone, has_company, has_notes]` | Luôn nằm trong `[0.0, 1.0]` |
| 10 | `has_budget_signal` | Numeric (0/1) | `int` | Regex tìm tín hiệu ngân sách trong `lead.notes` (`triệu`, `tỷ`, `vnd`, `ngân sách`, `giá trị`, `báo giá`, số tiền) | Giải pháp thay thế trung thực vì bảng `leads` chưa có cột `estimatedBudget` |
| 11 | `has_quantity_signal` | Numeric (0/1) | `int` | Regex tìm tín hiệu số lượng/quy mô trong `lead.notes` (`máy`, `bộ`, `chi nhánh`, `gói`, `nhân sự`, `hệ thống`) | Giải pháp thay thế trung thực vì bảng `leads` chưa có cột `companySize` |
| 12 | `is_assigned` | Numeric (0/1) | `int` | `1` nếu `lead.assignedUserId != null`, ngược lại `0` | Lead có nhân viên phụ trách |
| 13 | `lead_age_days` | Numeric | `float` | `max(0, (as_of - createdAt).days)`, clip `[0, 365]` | Tuổi Lead tính đến thời điểm quan sát |
| 14 | `days_since_last_update` | Numeric | `float` | `max(0, (as_of - updatedAt).days)`, clip `[0, 365]` | Nếu thiếu `updatedAt` dùng `createdAt` |
| 15 | `follow_up_count` | Numeric | `int` | Tổng số reminder (`entityType=LEAD`) có `createdAt <= as_of` | Clip `[0, 100]` |
| 16 | `completed_follow_up_count` | Numeric | `int` | Số reminder có trạng thái `COMPLETED`/`DONE` và `createdAt <= as_of` | |
| 17 | `overdue_follow_up_count` | Numeric | `int` | Số reminder chưa hoàn thành có `remindAt < as_of` | Phản ánh rủi ro bỏ quên chăm sóc |
| 18 | `follow_up_completion_rate` | Numeric | `float [0,1]` | `completed_follow_up_count / follow_up_count` (nếu `follow_up_count == 0` → `0.0`) | Tỷ lệ hoàn thành lịch chăm sóc |

### 1.2. Các cột bị cấm tuyệt đối (Anti-Leakage Guardrail)

Được kiểm tra tự động bằng unit test trong `tests/test_ml_pipeline.py`:
- `converted_customer_id`, `converted_at`, `conversion_date`, `customer_id`, `deal_id`, `final_status`, `status == CONVERTED/LOST`.

---

## 2. Mô hình 2: AI Deal Win Prediction (`deal-prediction-v1`)

- **Bài toán:** Binary Classification — dự đoán khả năng một Deal đang mở chuyển sang trạng thái `WON` trong **60 ngày** tiếp theo.
- **Định nghĩa nhãn (`won_within_60d`):**
  - `1`: Deal chuyển sang `WON` trong vòng 60 ngày kể từ `as_of_time`.
  - `0`: Deal chuyển sang `LOST` hoặc không chốt thành công trong cửa sổ 60 ngày.
- **Nguồn dữ liệu tại thời điểm inference:** `sales-service` (`GET /deals/{id}`, `GET /deals/customer/{customerId}`), `customer-service` (`GET /api/v1/customers/{customerId}/activities`), `notification-service` (`GET /api/v1/reminders?entityType=DEAL&entityId={id}`).

### 2.1. Danh sách 23 đặc trưng đầu vào

| # | Tên Feature | Nhóm | Kiểu | Nguồn trích xuất / Công thức | Ghi chú |
|---|---|---|---|---|---|
| 1 | `stage` | Categorical | `string` | `deal.stage` (`NEW`, `QUALIFIED`, `PROPOSAL`, `NEGOTIATION`) | Chặn `WON`/`LOST` bằng HTTP `409 Conflict` |
| 2 | `discount_approval_status` | Categorical | `string` | `deal.approvalStatus` (`NOT_REQUIRED`, `PENDING`, `APPROVED`, `REJECTED`) | Trạng thái phê duyệt chiết khấu |
| 3 | `amount` | Numeric | `float` | `max(0, deal.amount)` (VND) | Giá trị cơ hội |
| 4 | `log_amount` | Numeric | `float` | `log1p(amount)` | Giảm độ lệch phân phối giá trị tiền tệ |
| 5 | `deal_age_days` | Numeric | `float` | `max(0, (as_of - createdAt).days)`, clip `[0, 365]` | Thời gian tồn tại của Deal |
| 6 | `days_since_last_update` | Numeric | `float` | `max(0, (as_of - updatedAt).days)`, clip `[0, 365]` | Độ đình trệ cập nhật |
| 7 | `has_expected_close_date` | Numeric (0/1) | `int` | `1` nếu có `expectedClosingDate` hợp lệ | |
| 8 | `days_to_expected_close` | Numeric | `float` | `(expectedClosingDate - as_of).days`, clip `[-90, 180]` | Âm = đã trễ ngày chốt dự kiến |
| 9 | `discount_requested` | Numeric (0/1) | `int` | `1` nếu `discountPercent > 0` hoặc `approvalStatus != NOT_REQUIRED` | |
| 10 | `discount_percentage` | Numeric | `float` | `clip(deal.discountPercent, 0, 100)` | Tỷ lệ chiết khấu (%) |
| 11 | `has_description` | Numeric (0/1) | `int` | `1` nếu `deal.description` không rỗng | |
| 12 | `follow_up_count` | Numeric | `int` | Số reminder của Deal có `createdAt <= as_of` | |
| 13 | `completed_follow_up_count` | Numeric | `int` | Số reminder của Deal đã hoàn thành (`<= as_of`) | |
| 14 | `overdue_follow_up_count` | Numeric | `int` | Số reminder của Deal quá hạn (`remindAt < as_of`) | |
| 15 | `customer_interaction_count` | Numeric | `int` | Tổng số hoạt động của Customer có `createdAt <= as_of` | Chặn hoạt động tương lai |
| 16 | `customer_call_count` | Numeric | `int` | Số hoạt động loại `CALL` (`<= as_of`) | |
| 17 | `customer_email_count` | Numeric | `int` | Số hoạt động loại `EMAIL` (`<= as_of`) | |
| 18 | `customer_meeting_count` | Numeric | `int` | Số hoạt động loại `MEETING` (`<= as_of`) | |
| 19 | `days_since_last_activity` | Numeric | `float` | Số ngày từ hoạt động Customer gần nhất (`<= as_of`), mặc định `90.0` nếu chưa có | |
| 20 | `customer_hist_deal_count` | Numeric | `int` | Số Deal **trước đó** của cùng Customer (`deal.id != current_deal.id` và đã đóng trước `as_of`) | **Không tính Deal hiện tại** |
| 21 | `customer_hist_won_count` | Numeric | `int` | Số Deal `WON` trước đó của cùng Customer | |
| 22 | `customer_hist_won_value` | Numeric | `float` | Tổng giá trị Deal `WON` trước đó (VND) | |
| 23 | `customer_hist_win_rate` | Numeric | `float [0,1]` | `customer_hist_won_count / customer_hist_deal_count` (mặc định `0.0`) | |

### 2.2. Các cột bị cấm tuyệt đối (Anti-Leakage Guardrail)

- `closed_at`, `won_at`, `lost_reason`, `final_stage`, `actual_revenue`, `probability` (xác suất nhập tay trên UI — bị loại để mô hình học độc lập từ dữ liệu hành vi & kinh doanh).
