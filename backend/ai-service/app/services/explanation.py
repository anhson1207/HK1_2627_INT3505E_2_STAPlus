"""Explainable AI service converting SHAP / linear model contributions into Vietnamese insights."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

from app.ml.feature_engineering import (
    DEAL_FEATURE_DISPLAY_NAMES,
    LEAD_FEATURE_DISPLAY_NAMES,
)
from app.ml.model_loader import LoadedModel
from app.schemas.ai_schemas import FeatureExplanation

logger = logging.getLogger("ai_service.explanation")


def _map_transformed_to_raw_feature(transformed_name: str, raw_features: list[str]) -> str:
    """Aggregate one-hot encoded feature names (e.g. cat__source_WEBSITE) back to raw feature."""
    stripped = transformed_name
    for prefix in ("cat__", "num__"):
        if stripped.startswith(prefix):
            stripped = stripped[len(prefix):]
            break
    if stripped in raw_features:
        return stripped
    # Match longest raw categorical feature prefix (e.g. discount_approval_status_APPROVED)
    for raw in sorted(raw_features, key=len, reverse=True):
        if stripped.startswith(raw + "_"):
            return raw
    return stripped


def _format_feature_value(feature_name: str, value: Any) -> Any:
    if isinstance(value, (int, float)) and feature_name in (
        "has_valid_email",
        "has_valid_phone",
        "is_corporate_email",
        "has_company",
        "has_notes",
        "has_budget_signal",
        "has_quantity_signal",
        "is_assigned",
        "has_expected_close_date",
        "discount_requested",
        "has_description",
    ):
        return "Có" if value else "Không"
    if isinstance(value, float):
        if feature_name in ("contact_completeness", "follow_up_completion_rate", "customer_hist_win_rate"):
            return f"{round(value * 100)}%"
        if feature_name in ("amount", "customer_hist_won_value"):
            return f"{int(round(value)):,} VNĐ".replace(",", ".")
        return round(value, 1)
    return value


def _build_description(display_name: str, formatted_value: Any, direction: str) -> str:
    if direction == "POSITIVE":
        return f"{display_name} ({formatted_value}) đang đóng góp tích cực vào xác suất dự đoán."
    if direction == "NEGATIVE":
        return f"{display_name} ({formatted_value}) đang làm giảm xác suất dự đoán của mô hình."
    return f"{display_name} ({formatted_value}) có tác động trung tính đến dự đoán."


def explain_single_prediction(
    loaded: LoadedModel,
    raw_features_dict: dict[str, Any],
    *,
    is_lead: bool,
    top_k: int = 5,
) -> list[FeatureExplanation]:
    """Compute local model explanations using SHAP (TreeExplainer / LinearExplainer)."""
    bundle = loaded.bundle
    raw_cols: list[str] = bundle["feature_columns"]
    base_pipeline = bundle["base_pipeline"]
    preprocessor = base_pipeline.named_steps["preprocessor"]
    display_map = LEAD_FEATURE_DISPLAY_NAMES if is_lead else DEAL_FEATURE_DISPLAY_NAMES

    row_df = pd.DataFrame([{col: raw_features_dict.get(col) for col in raw_cols}])
    transformed = preprocessor.transform(row_df)

    # Compute local SHAP vector in transformed space
    shap_vec: np.ndarray | None = None
    try:
        if loaded.shap_explainer is not None:
            raw_shap = loaded.shap_explainer.shap_values(transformed)
            if isinstance(raw_shap, list):
                arr = np.asarray(raw_shap[1] if len(raw_shap) > 1 else raw_shap[0])
            else:
                arr = np.asarray(raw_shap)
            if arr.ndim == 3:
                shap_vec = arr[0, :, 1]
            elif arr.ndim == 2:
                shap_vec = arr[0]
            else:
                shap_vec = arr.ravel()
    except Exception as exc:
        logger.warning("SHAP local explanation fallback: %s", exc)

    # Fallback for linear model coefficients if explainer unavailable
    if shap_vec is None:
        clf = base_pipeline.named_steps["clf"]
        if hasattr(clf, "coef_"):
            shap_vec = (clf.coef_[0] * transformed[0]).ravel()
        else:
            shap_vec = np.zeros(len(loaded.transformed_feature_names), dtype=float)

    # Aggregate transformed contributions back to raw business features
    aggregated: dict[str, float] = {col: 0.0 for col in raw_cols}
    for t_name, contrib in zip(loaded.transformed_feature_names, shap_vec):
        raw_name = _map_transformed_to_raw_feature(t_name, raw_cols)
        if raw_name in aggregated:
            aggregated[raw_name] += float(contrib)

    # Merge log_amount into amount for cleaner user-facing explanation
    if "log_amount" in aggregated and "amount" in aggregated:
        aggregated["amount"] += aggregated.pop("log_amount")

    ranked = sorted(
        aggregated.items(),
        key=lambda item: abs(item[1]),
        reverse=True,
    )

    explanations: list[FeatureExplanation] = []
    for feat_name, contrib in ranked[:top_k]:
        if abs(contrib) < 1e-5 and len(explanations) >= 3:
            continue
        direction = "POSITIVE" if contrib > 1e-4 else ("NEGATIVE" if contrib < -1e-4 else "NEUTRAL")
        display_name = display_map.get(feat_name, feat_name)
        formatted_val = _format_feature_value(feat_name, raw_features_dict.get(feat_name))
        explanations.append(
            FeatureExplanation(
                featureName=feat_name,
                displayName=display_name,
                featureValue=formatted_val,
                impactDirection=direction,
                importance=round(abs(contrib), 4),
                description=_build_description(display_name, formatted_val, direction),
            )
        )
    return explanations
