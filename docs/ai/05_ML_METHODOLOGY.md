# ML Methodology — Phương pháp luận Machine Learning

Tài liệu trình bày chi tiết thiết kế bài toán, chiến lược chia dữ liệu chống rò rỉ, tiền xử lý, so sánh mô hình, hiệu chuẩn xác suất (probability calibration) và giải thích mô hình (Explainable AI).

---

## 1. Kiến trúc Pipeline chống Data Leakage

Toàn bộ bước tiền xử lý và huấn luyện được đóng gói trong `scikit-learn Pipeline` + `ColumnTransformer` (`app/ml/preprocessing.py`) và lưu đồng bộ thành 1 artifact `pipeline.joblib`:

1. **Feature Extraction đồng nhất (Training–Serving Parity):** Cả training và inference đều dùng chung schema và logic trích xuất tại `app/ml/feature_engineering.py`.
2. **Preprocessing bên trong Pipeline (fit duy nhất trên tập Train):**
   - Nhánh Numeric: `SimpleImputer(strategy="median")` → `StandardScaler()`.
   - Nhánh Categorical: `SimpleImputer(strategy="constant", fill_value="UNKNOWN")` → `OneHotEncoder(handle_unknown="ignore", sparse_output=False)`.
   - Xử lý an toàn mọi giá trị thiếu (`null`) hoặc danh mục mới chưa từng gặp khi inference thực tế.

---

## 2. Chiến lược chia dữ liệu: Grouped Temporal Split

Thay vì `train_test_split` ngẫu nhiên (dễ làm cùng một Lead/Deal xuất hiện ở cả Train và Test hoặc dùng tương lai dự đoán quá khứ), `training/training_utils.py` áp dụng **Temporal Split theo nhóm `entity_id`**:

1. Sắp xếp các thực thể theo mốc thời gian đầu tiên (`first_as_of_time`).
2. Chia theo tỷ lệ gần **73% Train / 13% Validation / 14% Test** ở cấp thực thể:
   - **Lead Scoring:** Train = 11,034 | Validation = 1,949 | Test = 2,017 (`0` entity trùng lặp).
   - **Deal Prediction:** Train = 5,843 | Validation = 1,028 | Test = 1,129 (`0` entity trùng lặp).
3. Kiểm định tự động bằng unit test `test_temporal_group_split_has_zero_entity_overlap`.

---

## 3. So sánh ứng viên & Lựa chọn mô hình

Cho mỗi bài toán, hệ thống huấn luyện và tối ưu siêu tham số trên CPU cho **5 ứng viên**:

1. `DummyClassifier` (`stratified`) — Baseline kiểm chứng mô hình thực sự học được tín hiệu.
2. `LogisticRegression` (L2 regularization, tinh chỉnh `C ∈ {0.05, 0.2, 1.0, 3.0}`, `class_weight ∈ {None, 'balanced'}`).
3. `DecisionTreeClassifier` (tinh chỉnh `max_depth`, `min_samples_leaf`).
4. `RandomForestClassifier` (200 cây, tinh chỉnh `max_depth`, `min_samples_leaf`).
5. `XGBClassifier` (`XGBoost 3.0.0`, CPU `hist`, tinh chỉnh `max_depth`, `learning_rate`, `subsample`, `colsample_bytree`).

**Tiêu chí chọn mô hình tốt nhất (trên tập Validation, không nhìn tập Test):**

$$\text{CompositeScore} = 0.5 \times \text{Val\_ROC\_AUC} + 0.35 \times \text{Val\_PR\_AUC} - 0.15 \times \text{Val\_Brier}$$

Kết quả khách quan: `LogisticRegression` (đã tinh chỉnh) đạt điểm tổng hợp Validation cao nhất cho cả **Lead Scoring** (`Val ROC-AUC 0.7292` vs XGBoost `0.7251`) và **Deal Win Prediction** (`Val ROC-AUC 0.7851` vs XGBoost `0.7763`), đồng thời mang lại tốc độ inference cực nhanh (< 5ms/mẫu trên CPU) và độ ổn định xác suất cao.

---

## 4. Hiệu chuẩn xác suất (Probability Calibration)

Vì `conversionProbability` và `winProbability` được dùng trực tiếp để tính **Doanh thu kỳ vọng**:

$$\text{Expected Revenue} = \text{Deal Amount} \times \text{Win Probability}$$

nên xác suất đầu ra phải được hiệu chuẩn tốt (Brier Score thấp). Hệ thống thực hiện **Platt / Sigmoid Calibration** trên tập Validation riêng biệt (tránh overfitting) và kiểm tra Brier Score trước/sau hiệu chuẩn trên tập Test (`0.2079` cho Lead, `0.2008` cho Deal).

---

## 5. Explainable AI (SHAP + Permutation Importance)

1. **Global Feature Importance:** Tính bằng `permutation_importance` trên tập Test (`scoring="roc_auc"`, 10 repeats) và lưu vào `metadata.json` cùng biểu đồ `*_feature_importance.png` và `*_shap_summary.png`.
2. **Local Explanation theo từng bản ghi (`app/services/explanation.py`):**
   - Sử dụng `shap.LinearExplainer` (cho LogisticRegression) hoặc `shap.TreeExplainer` (cho Tree/RF/XGBoost) trên background sample lưu trong artifact.
   - Gom nhóm (aggregate) các cột one-hot về tên đặc trưng nghiệp vụ gốc (ví dụ `cat__stage_NEGOTIATION` → `stage`).
   - Ánh xạ sang nhãn tiếng Việt dễ hiểu (ví dụ: *"Trạng thái chăm sóc hiện tại"*, *"Số lịch chăm sóc quá hạn"*, *"Tín hiệu ngân sách trong ghi chú"*), hướng tác động (`POSITIVE` / `NEGATIVE`) và độ lớn đóng góp (`importance`).
3. **Recommended Actions tách biệt (`app/services/recommendation.py`):**
   - Được sinh bởi tầng **Business Rules** dựa trên trạng thái thực tế của Lead/Deal và các yếu tố SHAP tiêu cực (ví dụ: có lịch quá hạn → gợi ý hoàn thành lịch chăm sóc; thiếu email/SĐT → gợi ý bổ sung thông tin liên hệ). AI chỉ hỗ trợ quyết định, **không tự động sửa trạng thái CRM**.
