# Dataset Provenance — Nguồn gốc và Minh bạch Dữ liệu Huấn luyện

Tài liệu công bố đầy đủ nguồn gốc, quy trình tạo lập, mã kiểm tra toàn vẹn (SHA-256) và giới hạn phạm vi của dữ liệu dùng để huấn luyện các mô hình Machine Learning trong STAPlus CRM.

---

## 1. Tuyên bố minh bạch (`modelStatus: "DEMO"`)

- **Không có dữ liệu CRM sản xuất giả mạo:** Toàn bộ bảng dữ liệu trong PostgreSQL (`crm_db`, `sales_db`, `chat_db`, `auth_db`, `support_db`, `notification_db`) và 21 tài khoản demo **không bị chỉnh sửa hoặc bơm thêm dữ liệu huấn luyện**.
- **Tách biệt hoàn toàn:** Dữ liệu huấn luyện được sinh bởi script tái lập `backend/ai-service/training/prepare_data.py` với hạt giống cố định `RANDOM_SEED = 20261202` và lưu riêng tại `backend/ai-service/datasets/`.
- **Gắn nhãn rõ ràng trên API & UI:** Mọi response của API AI và thẻ giao diện Frontend đều hiển thị công khai `modelStatus: "DEMO"` cùng `modelVersion` (`lead-scoring-v1`, `deal-prediction-v1`).

---

## 2. Manifest dữ liệu chính thức (`dataset_manifest.json`)

| Thuộc tính | Lead Scoring Dataset | Deal Win Prediction Dataset |
|---|---|---|
| Tập tin | `backend/ai-service/datasets/lead_training_v1.csv` | `backend/ai-service/datasets/deal_training_v1.csv` |
| Phiên bản (`datasetVersion`) | `lead-dataset-v1` | `deal-dataset-v1` |
| Nguồn gốc (`provenance`) | `SYNTHETIC_DEMO_B2B_CRM` | `SYNTHETIC_DEMO_B2B_CRM` |
| Thời điểm tạo | `2026-12-02T04:56:48Z` | `2026-12-02T04:56:48Z` |
| Random Seed | `20261202` | `20261202` |
| Số dòng / Số thực thể | 15,000 / 8,076 | 8,000 / 4,440 |
| Tỷ lệ nhãn dương | 54.75% (8,213) | 49.20% (3,936) |
| Cửa sổ dự đoán | 30 ngày | 60 ngày |
| SHA-256 | `b0b97fb7dbc6b3334cb062ea8cc176a745b64ac116eb4f5c031857f77de4d416` | `caa41aceb4bbe46ec99e7c976ec3a9580284aaff7e547d5d97ea60386c044348` |

---

## 3. Quy luật nghiệp vụ B2B được mô phỏng trong `prepare_data.py`

Thay vì tạo dữ liệu ngẫu nhiên vô nghĩa, `prepare_data.py` mô phỏng phân phối hành vi bán hàng B2B thực tế (kèm nhiễu ngẫu nhiên có kiểm soát để mô hình không đạt AUC 0.99 giả tạo):

1. **Lead Scoring:**
   - Lead từ kênh `REFERRAL`, `EVENT`, `WEBSITE` có xác suất chuyển đổi nền cao hơn `FACEBOOK`/`OTHER`.
   - Trạng thái `QUALIFIED` và `CONTACTED` có động lượng cao hơn `NEW`/`NURTURING`.
   - Email doanh nghiệp (`is_corporate_email`), ghi chú có tín hiệu ngân sách/số lượng (`has_budget_signal`, `has_quantity_signal`) và tỷ lệ hoàn thành nhắc lịch cao (`follow_up_completion_rate`) làm tăng log-odds chuyển đổi.
   - Nhắc lịch quá hạn (`overdue_follow_up_count`) và thời gian không cập nhật kéo dài (`days_since_last_update`) làm giảm mạnh xác suất chuyển đổi.
   - Nhiễu ẩn (`Gaussian noise`) đại diện cho các yếu tố ngoài CRM (đối thủ, thay đổi ngân sách khách hàng) giúp độ phân tách tự nhiên ở mức ROC-AUC ~0.73.
2. **Deal Win Prediction:**
   - Tiến độ giai đoạn (`NEGOTIATION` > `PROPOSAL` > `QUALIFIED` > `NEW`) kết hợp tần suất tương tác khách hàng (`customer_interaction_count`, `customer_meeting_count`) và lịch sử thắng trước đây (`customer_hist_win_rate`) là tín hiệu tích cực.
   - Trì trệ cập nhật (`days_since_last_activity`, `days_since_last_update`), nhắc lịch quá hạn (`overdue_follow_up_count`), chiết khấu cao hoặc bị từ chối (`discount_approval_status == REJECTED`) làm tăng rủi ro thất bại.

---

## 4. Khả năng tái lập (Reproducibility)

Chạy lại toàn bộ pipeline tạo dữ liệu và huấn luyện trên CPU (< 45 giây):

```bash
cd backend/ai-service
.venv/bin/python training/prepare_data.py
.venv/bin/python training/train_lead_model.py
.venv/bin/python training/train_deal_model.py
.venv/bin/python training/evaluate_models.py
```
