"""Train, evaluate, calibrate and export Lead Scoring v1 model."""

from __future__ import annotations

import json
import sys
from pathlib import Path

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from app.ml.feature_engineering import LEAD_CATEGORICAL_FEATURES, LEAD_NUMERIC_FEATURES  # noqa: E402
from training.training_utils import train_and_evaluate_suite  # noqa: E402


def main() -> None:
    dataset_path = AI_SERVICE_ROOT / "datasets" / "lead_training_v1.csv"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Missing dataset: {dataset_path}. Run training/prepare_data.py first.")

    metadata = train_and_evaluate_suite(
        task_name="LeadScoring",
        dataset_path=dataset_path,
        dataset_version="lead-dataset-v1",
        categorical_features=LEAD_CATEGORICAL_FEATURES,
        numeric_features=LEAD_NUMERIC_FEATURES,
        prediction_horizon_days=30,
        model_version="lead-scoring-v1",
        model_output_dir=AI_SERVICE_ROOT / "models" / "lead_scoring" / "v1",
        reports_dir=AI_SERVICE_ROOT / "reports",
        charts_dir=AI_SERVICE_ROOT / "reports" / "charts",
        comparison_csv_name="lead_model_comparison.csv",
    )
    print(json.dumps({
        "modelVersion": metadata["modelVersion"],
        "selectedModel": metadata["modelAlgorithm"],
        "calibration": metadata["calibrationMethod"],
        "metrics": metadata["evaluationMetrics"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
