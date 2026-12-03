"""Machine Learning unit & leakage-prevention tests for STAPlus AI Lead Scoring."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd

from app.core.config import Settings
from app.ml.feature_engineering import (
    FORBIDDEN_LEAKAGE_COLUMNS,
    LEAD_ALL_FEATURES,
    extract_lead_features,
)
from app.ml.model_loader import ModelRegistry
from app.services.explanation import explain_single_prediction
from training.training_utils import temporal_group_split

AI_ROOT = Path(__file__).resolve().parents[1]


def test_no_forbidden_columns_in_lead_feature_schema():
    assert set(LEAD_ALL_FEATURES).isdisjoint(FORBIDDEN_LEAKAGE_COLUMNS)


def test_temporal_group_split_has_zero_entity_overlap():
    df = pd.read_csv(AI_ROOT / "datasets" / "lead_training_v1.csv")
    train_df, val_df, test_df = temporal_group_split(df)
    tr_ids = set(train_df["entity_id"])
    va_ids = set(val_df["entity_id"])
    te_ids = set(test_df["entity_id"])
    assert tr_ids.isdisjoint(va_ids)
    assert tr_ids.isdisjoint(te_ids)
    assert va_ids.isdisjoint(te_ids)
    assert len(train_df) + len(val_df) + len(test_df) == len(df)


def test_lead_feature_extraction_handles_missing_and_unseen_values():
    raw_lead = {
        "id": 999,
        "fullName": "Nguyễn Văn Minh",
        "email": None,
        "phone": "",
        "company": None,
        "source": "TIKTOK_UNKNOWN",
        "status": "UNKNOWN_STATE",
        "notes": "Cần mua 20 laptop ngân sách 400 triệu",
        "assignedUserId": 2,
        "createdAt": "2026-11-20T09:00:00",
        "updatedAt": "2026-11-28T09:00:00",
    }
    feats = extract_lead_features(raw_lead, reminders=[], observation_time=datetime(2026, 12, 1, 9, 0, 0))
    assert feats["source"] == "OTHER"
    assert feats["status"] == "NEW"
    assert feats["has_valid_email"] == 0
    assert feats["has_budget_signal"] == 1
    assert feats["has_quantity_signal"] == 1
    assert set(feats.keys()) == set(LEAD_ALL_FEATURES)


def test_saved_lead_model_loads_predicts_and_explains_deterministically():
    settings = Settings(jwt_secret="test-secret-key-at-least-32-chars-long")
    registry = ModelRegistry(settings)
    registry.load_all()
    assert registry.is_ready()

    lead_model = registry.get("lead_scoring")
    assert lead_model is not None

    lead_feats = extract_lead_features({
        "id": 1,
        "email": "minh@minhphat.vn",
        "phone": "0900000001",
        "company": "Công ty Minh Phát",
        "source": "WEBSITE",
        "status": "QUALIFIED",
        "notes": "Mua 20 laptop ngân sách 400 triệu",
        "assignedUserId": 2,
        "createdAt": "2026-11-25T09:00:00",
        "updatedAt": "2026-12-01T09:00:00",
    })
    df_lead = pd.DataFrame([{c: lead_feats[c] for c in lead_model.bundle["feature_columns"]}])
    p1 = float(lead_model.bundle["predictor"].predict_proba(df_lead)[0, 1])
    p2 = float(lead_model.bundle["predictor"].predict_proba(df_lead)[0, 1])
    assert 0.0 <= p1 <= 1.0
    assert abs(p1 - p2) < 1e-12

    explanations = explain_single_prediction(lead_model, lead_feats, is_lead=True, top_k=5)
    assert 3 <= len(explanations) <= 5
    assert all(e.displayName for e in explanations)


def test_lead_model_metadata_declares_demo_status_and_metrics():
    meta = json.loads((AI_ROOT / "models" / "lead_scoring" / "v1" / "metadata.json").read_text(encoding="utf-8"))
    assert meta["modelStatus"] == "DEMO"
    assert meta["evaluationMetrics"]["roc_auc"] > 0.65
    assert meta["evaluationMetrics"]["brier_score"] < 0.25
    assert joblib.load(AI_ROOT / "models" / "lead_scoring" / "v1" / "pipeline.joblib") is not None
