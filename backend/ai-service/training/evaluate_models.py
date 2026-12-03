"""Evaluate saved model artifacts and verify reproducibility + artifact consistency."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from training.training_utils import compute_metrics, temporal_group_split  # noqa: E402


def verify_saved_model(model_type: str, version: str, dataset_name: str) -> dict:
    model_dir = AI_SERVICE_ROOT / "models" / model_type / version
    bundle = joblib.load(model_dir / "pipeline.joblib")
    metadata = json.loads((model_dir / "metadata.json").read_text(encoding="utf-8"))
    df = pd.read_csv(AI_SERVICE_ROOT / "datasets" / dataset_name)
    _, _, test_df = temporal_group_split(df)

    cols = bundle["feature_columns"]
    probs = bundle["predictor"].predict_proba(test_df[cols])[:, 1]
    assert np.all((probs >= 0.0) & (probs <= 1.0)), "Probabilities out of [0, 1]!"
    recomputed = compute_metrics(test_df["target"].to_numpy(), probs)
    saved = metadata["evaluationMetrics"]
    assert abs(recomputed["roc_auc"] - saved["roc_auc"]) < 1e-4, "Artifact ROC-AUC drift detected!"
    return {
        "modelType": model_type,
        "version": metadata["modelVersion"],
        "algorithm": metadata["modelAlgorithm"],
        "status": metadata["modelStatus"],
        "recomputedMetrics": recomputed,
    }


def main() -> None:
    report = {
        "lead_scoring": verify_saved_model("lead_scoring", "v1", "lead_training_v1.csv"),
        "deal_prediction": verify_saved_model("deal_prediction", "v1", "deal_training_v1.csv"),
    }
    out = AI_SERVICE_ROOT / "reports" / "artifact_verification.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
