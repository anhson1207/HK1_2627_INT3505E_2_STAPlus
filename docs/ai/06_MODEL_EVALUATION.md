# Model Evaluation Report — Kết quả Đánh giá Mô hình ML

Báo cáo tổng hợp đầy đủ các chỉ số định lượng thực tế (từ `lead_model_comparison.csv`, `deal_model_comparison.csv` và `models/*/v1/metadata.json`) cùng 10 biểu đồ đánh giá đã sinh trực tiếp trong quá trình huấn luyện.

---

## 1. Kết quả AI Lead Scoring (`lead-scoring-v1`)

- **Mô hình được chọn:** `LogisticRegression` (`C=0.2`, `class_weight=None`, Sigmoid Calibration trên Validation).
- **Trạng thái:** `DEMO` (Dataset `lead-dataset-v1`, 15,000 dòng; Train 11,034 / Val 1,949 / Test 2,017).

### 1.1. Bảng so sánh 5 mô hình trên tập Validation & Test

| Mô hình | Val ROC-AUC | Val PR-AUC | Val Brier | Test Accuracy | Test Precision | Test Recall | Test F1 | Test ROC-AUC | Test PR-AUC | Test Brier | Precision@10% | Lift@10% | Precision@20% | Lift@20% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **LogisticRegression (Selected)** | **0.7292** | **0.7494** | **0.2097** | **0.6639** | **0.6878** | **0.7316** | **0.7090** | **0.7299** | **0.7774** | **0.2079** | **0.8861** | **1.58x** | **0.8660** | **1.55x** |
| XGBoost | 0.7251 | 0.7452 | 0.2113 | 0.6594 | 0.6867 | 0.7201 | 0.7030 | 0.7168 | 0.7640 | 0.2121 | 0.8861 | 1.58x | 0.8412 | 1.50x |
| RandomForest | 0.7189 | 0.7397 | 0.2137 | 0.6515 | 0.6752 | 0.7272 | 0.7002 | 0.7071 | 0.7556 | 0.2151 | 0.8911 | 1.59x | 0.8313 | 1.49x |
| DecisionTree | 0.6899 | 0.7037 | 0.2212 | 0.6515 | 0.6865 | 0.6944 | 0.6904 | 0.6858 | 0.7253 | 0.2218 | 0.8614 | 1.54x | 0.7916 | 1.41x |
| DummyClassifier (Baseline) | 0.4906 | 0.5310 | 0.5069 | 0.5107 | 0.5656 | 0.5421 | 0.5536 | 0.5064 | 0.5629 | 0.4893 | 0.5792 | 1.03x | 0.5658 | 1.01x |

- **Chỉ số sau Calibration trên Test:** Accuracy `0.6693`, Precision `0.6998`, Recall `0.7166`, F1 `0.7081`, ROC-AUC `0.7299`, PR-AUC `0.7774`, Brier `0.2079`.
- **Confusion Matrix (Test, ngưỡng 0.5):** TN = `541`, FP = `347`, FN = `320`, TP = `809`.
- **Giá trị nghiệp vụ Ranking:** Nhóm Top 10% Lead điểm cao nhất đạt **88.61% chuyển đổi thành công** (gấp **1.58 lần** chọn ngẫu nhiên); Top 20% đạt **86.60%** (gấp **1.55 lần**).

### 1.2. Top Global Feature Importance (Permutation Importance trên Test)

| Hạng | Feature | Importance Mean (Δ ROC-AUC) | Std |
|---:|---|---:|---:|
| 1 | `status` | 0.08977 | ±0.00960 |
| 2 | `has_quantity_signal` | 0.01583 | ±0.00233 |
| 3 | `source` | 0.01404 | ±0.00211 |
| 4 | `has_budget_signal` | 0.01323 | ±0.00288 |
| 5 | `overdue_follow_up_count` | 0.00859 | ±0.00145 |
| 6 | `is_corporate_email` | 0.00730 | ±0.00160 |
| 7 | `days_since_last_update` | 0.00702 | ±0.00146 |

### 1.3. Biểu đồ đánh giá Lead Scoring

- [leadscoring_model_comparison.png](../../backend/ai-service/reports/charts/leadscoring_model_comparison.png)
- [leadscoring_roc_pr_curves.png](../../backend/ai-service/reports/charts/leadscoring_roc_pr_curves.png)
- [leadscoring_confusion_calibration.png](../../backend/ai-service/reports/charts/leadscoring_confusion_calibration.png)
- [leadscoring_feature_importance.png](../../backend/ai-service/reports/charts/leadscoring_feature_importance.png)
- [leadscoring_shap_summary.png](../../backend/ai-service/reports/charts/leadscoring_shap_summary.png)

---

## 2. Kết quả AI Deal Win Prediction (`deal-prediction-v1`)

- **Mô hình được chọn:** `LogisticRegression` (`C=1.0`, `class_weight=None`, Sigmoid Calibration trên Validation).
- **Trạng thái:** `DEMO` (Dataset `deal-dataset-v1`, 8,000 dòng; Train 5,843 / Val 1,028 / Test 1,129).

### 2.1. Bảng so sánh 5 mô hình trên tập Validation & Test

| Mô hình | Val ROC-AUC | Val PR-AUC | Val Brier | Test Accuracy | Test Precision | Test Recall | Test F1 | Test ROC-AUC | Test PR-AUC | Test Brier | Precision@10% | Lift@10% | Precision@20% | Lift@20% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **LogisticRegression (Selected)** | **0.7851** | **0.7871** | **0.1898** | **0.6980** | **0.6507** | **0.7182** | **0.6828** | **0.7607** | **0.7300** | **0.2004** | **0.8673** | **1.92x** | **0.7920** | **1.75x** |
| XGBoost | 0.7763 | 0.7730 | 0.1927 | 0.6900 | 0.6410 | 0.7162 | 0.6765 | 0.7595 | 0.7219 | 0.2006 | 0.8584 | 1.90x | 0.7920 | 1.75x |
| RandomForest | 0.7683 | 0.7643 | 0.1976 | 0.6873 | 0.6353 | 0.7260 | 0.6776 | 0.7523 | 0.7098 | 0.2052 | 0.8142 | 1.80x | 0.7832 | 1.73x |
| DecisionTree | 0.7434 | 0.7063 | 0.2057 | 0.6696 | 0.6250 | 0.6751 | 0.6491 | 0.7237 | 0.6414 | 0.2135 | 0.7345 | 1.62x | 0.7212 | 1.59x |
| DummyClassifier (Baseline) | 0.4949 | 0.5062 | 0.5049 | 0.4907 | 0.4456 | 0.5127 | 0.4768 | 0.4926 | 0.4490 | 0.5093 | 0.5044 | 1.11x | 0.4956 | 1.09x |

- **Chỉ số sau Calibration trên Test:** Accuracy `0.6980`, Precision `0.6502`, Recall `0.7202`, F1 `0.6834`, ROC-AUC `0.7607`, PR-AUC `0.7300`, Brier `0.2008`.
- **Confusion Matrix (Test, ngưỡng 0.5):** TN = `420`, FP = `198`, FN = `143`, TP = `368`.
- **Giá trị nghiệp vụ Ranking:** Top 10% Deal có xác suất thắng cao nhất đạt **86.73% WON** (Lift **1.92x**); Top 20% đạt **79.20% WON** (Lift **1.75x**).

### 2.2. Top Global Feature Importance (Permutation Importance trên Test)

| Hạng | Feature | Importance Mean (Δ ROC-AUC) | Std |
|---:|---|---:|---:|
| 1 | `stage` | 0.10869 | ±0.01008 |
| 2 | `customer_interaction_count` | 0.03377 | ±0.00572 |
| 3 | `days_since_last_activity` | 0.03163 | ±0.00620 |
| 4 | `discount_percentage` | 0.01120 | ±0.00268 |
| 5 | `overdue_follow_up_count` | 0.01098 | ±0.00244 |
| 6 | `discount_approval_status` | 0.00831 | ±0.00382 |
| 7 | `customer_hist_win_rate` | 0.00766 | ±0.00214 |

### 2.3. Biểu đồ đánh giá Deal Win Prediction

- [dealprediction_model_comparison.png](../../backend/ai-service/reports/charts/dealprediction_model_comparison.png)
- [dealprediction_roc_pr_curves.png](../../backend/ai-service/reports/charts/dealprediction_roc_pr_curves.png)
- [dealprediction_confusion_calibration.png](../../backend/ai-service/reports/charts/dealprediction_confusion_calibration.png)
- [dealprediction_feature_importance.png](../../backend/ai-service/reports/charts/dealprediction_feature_importance.png)
- [dealprediction_shap_summary.png](../../backend/ai-service/reports/charts/dealprediction_shap_summary.png)

---

## 3. Kiểm chứng độ nhất quán Artifact (`artifact_verification.json`)

Script `training/evaluate_models.py` đã nạp lại trực tiếp `models/lead_scoring/v1/pipeline.joblib` và `models/deal_prediction/v1/pipeline.joblib` từ đĩa và kiểm chứng sai lệch ROC-AUC so với `metadata.json` nhỏ hơn `1e-4` (đạt 100% tính tái lập).
