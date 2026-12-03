# Data Quality Report — Kiểm toán chất lượng dữ liệu STAPlus CRM

Báo cáo đánh giá chất lượng dữ liệu thực tế trong cơ sở dữ liệu PostgreSQL của STAPlus CRM và đối chiếu với bộ dữ liệu huấn luyện tổng hợp tách biệt (`backend/ai-service/datasets/`).

---

## 1. Kiểm toán cơ sở dữ liệu CRM thực tế (Snapshot 02/12/2026)

| Database | Bảng | Số bản ghi thực tế | Đánh giá khả năng dùng để huấn luyện ML |
|---|---|---:|---|
| `crm_db` | `leads` | 222 | Quá nhỏ để chia Train/Val/Test theo thời gian; thiếu lịch sử thay đổi trạng thái theo mốc `as_of_time` |
| `crm_db` | `customers` | 116 | Dùng tốt cho suy luận lịch sử khách hàng (activities, deals cũ) |
| `crm_db` | `activities` | 312 | Chủ yếu gắn ở cấp Customer (`customer_id`), không gắn trực tiếp `lead_id` |
| `sales_db` | `deals` | 98 (39 đang mở, 48 WON, 11 LOST) | Quá nhỏ (chỉ 59 bản ghi đã kết thúc) để huấn luyện & kiểm định thống kê mô hình ML |
| `notification_db` / `sales_db` | `reminders` / `follow_ups` | 72 | Dùng tốt ở giai đoạn inference thời gian thực qua API |

### 1.1. Các vấn đề chất lượng dữ liệu phát hiện ở DB thực tế

1. **Thiếu kích thước mẫu lịch sử (Sample Size Deficit):** 222 Lead và 59 Deal đã đóng không đủ để huấn luyện mô hình phân loại có độ tin cậy cao, dễ overfitting và sai số phương sai lớn khi chia tập kiểm tra theo thời gian.
2. **Thiếu bảng lịch sử chuyển trạng thái (Point-in-Time Snapshot Gap):** Hệ thống hiện chỉ lưu `status`/`stage` cuối cùng và `updated_at`, không có bảng `lead_status_history` hay `deal_stage_history`. Nếu dùng trực tiếp bảng `leads`/`deals` hiện có để huấn luyện sẽ bị rò rỉ nhãn (label leakage).
3. **Các trường đặc trưng chưa tồn tại trong schema CRM:**
   - Bảng `leads` chưa có các cột `industry`, `companySize`, `estimatedBudget`.
   - **Giải pháp trung thực:** Không tạo cột giả trong PostgreSQL CRM; trích xuất tín hiệu `has_budget_signal` và `has_quantity_signal` từ cột `notes` hiện có bằng regex có kiểm thử.
4. **Cơ chế phân trang đặc thù tại `sales-service`:** `DealFilterRequest` dùng tham số `pgNum` (0-indexed) và `pgSize` (tối đa 100) thay vì `page`/`size`. Đã phát hiện và khắc phục triệt để trong `CrmServiceClient.list_all_accessible_deals()` kèm khử trùng lặp theo `deal.id`.
5. **Query kế thừa `findByCustomerIdOrLegacySalesId` tại `sales-service`:** Khi `customerId` nhỏ (`1..10`), API `/deals/customer/{customerId}` trả thêm deal có `salesId == customerId`. `CrmServiceClient.get_customer_deals()` đã lọc nghiêm ngặt `d.get("customerId") == customer_id` để đảm bảo nhất quán 100% giữa `predict_deal` và `get_forecast`.

---

## 2. Kiểm toán chất lượng bộ dữ liệu huấn luyện tách biệt (`datasets/`)

Do dữ liệu CRM hiện có không đủ điều kiện huấn luyện trực tiếp, hệ thống tạo bộ dữ liệu mô phỏng B2B tách biệt hoàn toàn trong `backend/ai-service/datasets/` (không ghi vào PostgreSQL CRM) và gắn nhãn minh bạch `modelStatus: "DEMO"`.

| Chỉ tiêu kiểm tra | `lead_training_v1.csv` | `deal_training_v1.csv` | Kết quả |
|---|---:|---:|---|
| Tổng số dòng (snapshots) | 15,000 | 8,000 | Đạt |
| Số thực thể độc lập (`entity_id`) | 8,076 | 4,440 | Đạt |
| Tỷ lệ nhãn dương (Positive Rate) | 54.75% (8,213 / 15,000) | 49.20% (3,936 / 8,000) | Cân bằng tốt |
| Giá trị `NaN` ở cột nhãn / timestamp | 0 | 0 | Sạch 100% |
| Giá trị thiếu có kiểm soát (mô phỏng thực tế) | Có (`source`, `notes`, `email`, `phone`) | Có (`expectedClosingDate`, `description`) | Xử lý qua `SimpleImputer` trong Pipeline |
| Trùng lặp `entity_id` giữa Train / Val / Test | **0** | **0** | Đã kiểm chứng tự động bằng pytest |
| Trạng thái kết thúc lọt vào feature | **0** (`CONVERTED`/`LOST` bị loại) | **0** (`WON`/`LOST` bị loại) | Đã kiểm chứng tự động bằng pytest |
| Khoảng thời gian quan sát | `2025-05-01` → `2026-10-22` | `2025-03-01` → `2026-08-22` | Chia tăng dần theo thời gian |

---

## 3. Khuyến nghị nâng cấp dữ liệu để chuyển sang `PRODUCTION`

1. Bổ sung bảng audit chuyển trạng thái (`lead_stage_history`, `deal_stage_history`) ghi nhận `(entity_id, old_status, new_status, changed_at)` qua RabbitMQ events.
2. Thu thập tối thiểu **1,500 Lead đã qua cửa sổ 30 ngày** và **800 Deal đã đóng (WON/LOST)** trong vận hành thực tế.
3. Chạy lại `training/train_lead_model.py` và `training/train_deal_model.py` trên dữ liệu thật → phát hành artifact `v2` với `modelStatus: "PRODUCTION"` mà **không cần sửa code API hay Frontend**.
