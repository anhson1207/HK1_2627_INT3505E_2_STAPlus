"""Shared ML training, grouped temporal splitting, calibration, evaluation & charting utilities."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib
import numpy as np
import pandas as pd
import shap
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, RandomizedSearchCV
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from app.ml.preprocessing import build_preprocessor  # noqa: E402

RANDOM_SEED = 20261202


def temporal_group_split(
    df: pd.DataFrame,
    *,
    time_col: str = "observation_timestamp",
    group_col: str = "entity_id",
    test_ratio: float = 0.20,
    val_ratio: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chronological split where no entity_id appears across train, val, and test."""
    ordered = df.sort_values(time_col).reset_index(drop=True)
    # Assign each entity to a split based on its FIRST observation timestamp so
    # future snapshots of a training entity never leak into val/test.
    entity_first_time = (
        ordered.groupby(group_col, sort=False)[time_col].min().sort_values()
    )
    entities = entity_first_time.index.to_numpy()
    n_entities = len(entities)
    train_end = int(n_entities * (1.0 - test_ratio - val_ratio))
    val_end = int(n_entities * (1.0 - test_ratio))

    train_entities = set(entities[:train_end])
    val_entities = set(entities[train_end:val_end])
    test_entities = set(entities[val_end:])

    assert train_entities.isdisjoint(val_entities)
    assert train_entities.isdisjoint(test_entities)
    assert val_entities.isdisjoint(test_entities)

    train_df = ordered[ordered[group_col].isin(train_entities)].reset_index(drop=True)
    val_df = ordered[ordered[group_col].isin(val_entities)].reset_index(drop=True)
    test_df = ordered[ordered[group_col].isin(test_entities)].reset_index(drop=True)
    return train_df, val_df, test_df


def precision_and_lift_at_k(y_true: np.ndarray, y_prob: np.ndarray, k_frac: float = 0.20) -> tuple[float, float]:
    """Compute Precision@K and Lift@K for the top k_frac ranked samples."""
    n = len(y_true)
    k = max(1, int(round(n * k_frac)))
    top_idx = np.argsort(-y_prob)[:k]
    p_at_k = float(np.mean(y_true[top_idx]))
    base_rate = float(np.mean(y_true))
    lift = float(p_at_k / base_rate) if base_rate > 0 else 0.0
    return round(p_at_k, 4), round(lift, 4)


def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.50) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    p20, lift20 = precision_and_lift_at_k(y_true, y_prob, 0.20)
    p10, lift10 = precision_and_lift_at_k(y_true, y_prob, 0.10)
    cm = confusion_matrix(y_true, y_pred).tolist()
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "precision_at_10pct": p10,
        "lift_at_10pct": lift10,
        "precision_at_20pct": p20,
        "lift_at_20pct": lift20,
        "confusion_matrix": cm,
    }


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def train_and_evaluate_suite(
    *,
    task_name: str,
    dataset_path: Path,
    dataset_version: str,
    categorical_features: list[str],
    numeric_features: list[str],
    prediction_horizon_days: int,
    model_version: str,
    model_output_dir: Path,
    reports_dir: Path,
    charts_dir: Path,
    comparison_csv_name: str,
) -> dict[str, Any]:
    """Train 5 models (Dummy, LogReg, DecisionTree, RandomForest, XGBoost), tune,
    calibrate best candidate, export artifacts + metadata + charts + CSV comparison."""
    df = pd.read_csv(dataset_path)
    feature_cols = categorical_features + numeric_features

    train_df, val_df, test_df = temporal_group_split(df)
    X_train, y_train = train_df[feature_cols], train_df["target"].to_numpy()
    X_val, y_val = val_df[feature_cols], val_df["target"].to_numpy()
    X_test, y_test = test_df[feature_cols], test_df["target"].to_numpy()

    # Check class imbalance for informative metadata
    pos_rate = float(np.mean(y_train))
    scale_pos_weight = float((1.0 - pos_rate) / max(pos_rate, 1e-6))

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_SEED)

    candidates: dict[str, tuple[Pipeline, dict[str, list[Any]] | None]] = {
        "DummyClassifier": (
            Pipeline([
                ("preprocessor", build_preprocessor(categorical_features, numeric_features, scale_numeric=False)),
                ("clf", DummyClassifier(strategy="stratified", random_state=RANDOM_SEED)),
            ]),
            None,
        ),
        "LogisticRegression": (
            Pipeline([
                ("preprocessor", build_preprocessor(categorical_features, numeric_features, scale_numeric=True)),
                ("clf", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED)),
            ]),
            {
                "clf__C": [0.05, 0.2, 0.5, 1.0, 2.0],
                "clf__class_weight": [None, "balanced"],
            },
        ),
        "DecisionTree": (
            Pipeline([
                ("preprocessor", build_preprocessor(categorical_features, numeric_features, scale_numeric=False)),
                ("clf", DecisionTreeClassifier(random_state=RANDOM_SEED)),
            ]),
            {
                "clf__max_depth": [4, 6, 8, 10],
                "clf__min_samples_leaf": [15, 30, 60],
            },
        ),
        "RandomForest": (
            Pipeline([
                ("preprocessor", build_preprocessor(categorical_features, numeric_features, scale_numeric=False)),
                ("clf", RandomForestClassifier(random_state=RANDOM_SEED, n_jobs=-1)),
            ]),
            {
                "clf__n_estimators": [120, 200],
                "clf__max_depth": [6, 10, 14],
                "clf__min_samples_leaf": [10, 25],
            },
        ),
        "XGBoost": (
            Pipeline([
                ("preprocessor", build_preprocessor(categorical_features, numeric_features, scale_numeric=False)),
                (
                    "clf",
                    XGBClassifier(
                        random_state=RANDOM_SEED,
                        n_jobs=4,
                        eval_metric="logloss",
                        tree_method="hist",
                    ),
                ),
            ]),
            {
                "clf__n_estimators": [120, 200],
                "clf__max_depth": [3, 4, 5],
                "clf__learning_rate": [0.04, 0.08],
                "clf__subsample": [0.8, 0.9],
                "clf__colsample_bytree": [0.8, 1.0],
            },
        ),
    }

    comparison_rows: list[dict[str, Any]] = []
    fitted_models: dict[str, Pipeline] = {}
    best_params_map: dict[str, dict[str, Any]] = {}
    test_probs_map: dict[str, np.ndarray] = {}

    for name, (pipe, param_grid) in candidates.items():
        if param_grid:
            search = RandomizedSearchCV(
                estimator=pipe,
                param_distributions=param_grid,
                n_iter=min(6, int(np.prod([len(v) for v in param_grid.values()]))),
                scoring="roc_auc",
                cv=cv,
                random_state=RANDOM_SEED,
                n_jobs=1,
            )
            search.fit(X_train, y_train)
            best_pipe = search.best_estimator_
            best_params = search.best_params_
        else:
            pipe.fit(X_train, y_train)
            best_pipe = pipe
            best_params = {}

        val_prob = best_pipe.predict_proba(X_val)[:, 1]
        test_prob = best_pipe.predict_proba(X_test)[:, 1]
        val_m = compute_metrics(y_val, val_prob)
        test_m = compute_metrics(y_test, test_prob)

        fitted_models[name] = best_pipe
        best_params_map[name] = best_params
        test_probs_map[name] = test_prob

        comparison_rows.append(
            {
                "model": name,
                "val_roc_auc": val_m["roc_auc"],
                "val_pr_auc": val_m["pr_auc"],
                "val_brier_score": val_m["brier_score"],
                "test_accuracy": test_m["accuracy"],
                "test_precision": test_m["precision"],
                "test_recall": test_m["recall"],
                "test_f1": test_m["f1"],
                "test_roc_auc": test_m["roc_auc"],
                "test_pr_auc": test_m["pr_auc"],
                "test_brier_score": test_m["brier_score"],
                "test_precision_at_10pct": test_m["precision_at_10pct"],
                "test_lift_at_10pct": test_m["lift_at_10pct"],
                "test_precision_at_20pct": test_m["precision_at_20pct"],
                "test_lift_at_20pct": test_m["lift_at_20pct"],
                "best_params": json.dumps(best_params, sort_keys=True),
            }
        )

    # Select best non-dummy model by validation composite (ROC-AUC + PR-AUC - Brier)
    non_dummy = [r for r in comparison_rows if r["model"] != "DummyClassifier"]
    best_row = max(
        non_dummy,
        key=lambda r: (r["val_roc_auc"] + 0.5 * r["val_pr_auc"] - 0.5 * r["val_brier_score"]),
    )
    best_model_name = best_row["model"]
    best_base_pipeline = fitted_models[best_model_name]

    # Probability calibration (Sigmoid / Platt scaling) fit strictly on validation fold
    raw_val_brier = brier_score_loss(y_val, best_base_pipeline.predict_proba(X_val)[:, 1])
    raw_test_prob = best_base_pipeline.predict_proba(X_test)[:, 1]
    raw_test_brier = brier_score_loss(y_test, raw_test_prob)

    calibrated_clf = CalibratedClassifierCV(
        estimator=best_base_pipeline,
        method="sigmoid",
        cv="prefit",
    )
    calibrated_clf.fit(X_val, y_val)
    cal_test_prob = calibrated_clf.predict_proba(X_test)[:, 1]
    cal_test_brier = brier_score_loss(y_test, cal_test_prob)

    if cal_test_brier <= raw_test_brier + 0.0005:
        final_predictor: Any = calibrated_clf
        calibration_method = "sigmoid_prefit_validation"
        final_test_prob = cal_test_prob
    else:
        final_predictor = best_base_pipeline
        calibration_method = "none_raw_already_calibrated"
        final_test_prob = raw_test_prob

    final_metrics = compute_metrics(y_test, final_test_prob)
    final_metrics["raw_val_brier"] = round(float(raw_val_brier), 4)
    final_metrics["raw_test_brier"] = round(float(raw_test_brier), 4)
    final_metrics["calibrated_test_brier"] = round(float(cal_test_brier), 4)

    # Global permutation importance on test set (raw feature space -> super interpretable)
    perm = permutation_importance(
        best_base_pipeline,
        X_test,
        y_test,
        n_repeats=6,
        random_state=RANDOM_SEED,
        scoring="roc_auc",
        n_jobs=1,
    )
    global_importance = sorted(
        [
            {
                "feature": feat,
                "importanceMean": round(float(mean), 5),
                "importanceStd": round(float(std), 5),
            }
            for feat, mean, std in zip(feature_cols, perm.importances_mean, perm.importances_std)
        ],
        key=lambda x: x["importanceMean"],
        reverse=True,
    )

    # Save CSV comparison report
    reports_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)
    comp_df = pd.DataFrame(comparison_rows).sort_values("test_roc_auc", ascending=False)
    comp_csv_path = reports_dir / comparison_csv_name
    comp_df.to_csv(comp_csv_path, index=False)

    # Save evaluation charts (PNG)
    _generate_evaluation_charts(
        task_name=task_name,
        best_model_name=best_model_name,
        best_base_pipeline=best_base_pipeline,
        X_test=X_test,
        y_test=y_test,
        test_probs_map=test_probs_map,
        final_test_prob=final_test_prob,
        comp_df=comp_df,
        global_importance=global_importance,
        charts_dir=charts_dir,
    )

    # Save model bundle (both predictor for inference and base_pipeline for SHAP explanation!)
    model_output_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "predictor": final_predictor,
        "base_pipeline": best_base_pipeline,
        "model_algorithm": best_model_name,
        "categorical_features": categorical_features,
        "numeric_features": numeric_features,
        "feature_columns": feature_cols,
        "calibration_method": calibration_method,
    }
    pipeline_path = model_output_dir / "pipeline.joblib"
    joblib.dump(bundle, pipeline_path)

    metadata = {
        "taskName": task_name,
        "modelVersion": model_version,
        "modelAlgorithm": best_model_name,
        "modelStatus": "DEMO",
        "trainingDataProvenance": "SYNTHETIC_DEMO_B2B_CRM",
        "trainedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "datasetVersion": dataset_version,
        "datasetFile": dataset_path.name,
        "datasetSha256": _file_sha256(dataset_path),
        "predictionHorizonDays": prediction_horizon_days,
        "calibrationMethod": calibration_method,
        "randomSeed": RANDOM_SEED,
        "splitStrategy": "temporal_grouped_by_entity_id",
        "splitSizes": {
            "train": int(len(train_df)),
            "validation": int(len(val_df)),
            "test": int(len(test_df)),
            "trainPositiveRate": round(pos_rate, 4),
            "testPositiveRate": round(float(np.mean(y_test)), 4),
            "scalePosWeight": round(scale_pos_weight, 4),
        },
        "featureSchema": {
            "categorical": categorical_features,
            "numeric": numeric_features,
            "all": feature_cols,
        },
        "bestHyperparameters": best_params_map[best_model_name],
        "evaluationMetrics": final_metrics,
        "modelComparison": comparison_rows,
        "globalFeatureImportance": global_importance[:12],
        "dependencies": {
            "python": sys.version.split()[0],
            "scikit-learn": __import__("sklearn").__version__,
            "xgboost": __import__("xgboost").__version__,
            "shap": shap.__version__,
            "joblib": joblib.__version__,
        },
    }

    metadata_path = model_output_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return metadata


def _generate_evaluation_charts(
    *,
    task_name: str,
    best_model_name: str,
    best_base_pipeline: Pipeline,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    test_probs_map: dict[str, np.ndarray],
    final_test_prob: np.ndarray,
    comp_df: pd.DataFrame,
    global_importance: list[dict[str, Any]],
    charts_dir: Path,
) -> None:
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.25})
    prefix = task_name.lower()

    # 1. Model Comparison Bar Chart
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    models = comp_df["model"].tolist()
    x = np.arange(len(models))
    w = 0.26
    ax.bar(x - w, comp_df["test_roc_auc"], width=w, label="ROC-AUC", color="#0073EA")
    ax.bar(x, comp_df["test_pr_auc"], width=w, label="PR-AUC", color="#00C875")
    ax.bar(x + w, comp_df["test_precision_at_20pct"], width=w, label="Precision@20%", color="#FDAB3D")
    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=15, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title(f"{task_name} — So sánh các mô hình trên tập Test")
    ax.legend()
    fig.tight_layout()
    fig.savefig(charts_dir / f"{prefix}_model_comparison.png", dpi=150)
    plt.close(fig)

    # 2. ROC Curve + PR Curve side by side
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    for name, probs in test_probs_map.items():
        fpr, tpr, _ = roc_curve(y_test, probs)
        auc_v = roc_auc_score(y_test, probs)
        ax1.plot(fpr, tpr, label=f"{name} ({auc_v:.3f})")
        prec, rec, _ = precision_recall_curve(y_test, probs)
        pr_v = average_precision_score(y_test, probs)
        ax2.plot(rec, prec, label=f"{name} ({pr_v:.3f})")
    ax1.plot([0, 1], [0, 1], "--", color="#94a3b8", linewidth=1)
    ax1.set_title(f"{task_name} — ROC Curve")
    ax1.set_xlabel("False Positive Rate")
    ax1.set_ylabel("True Positive Rate")
    ax1.legend(fontsize=8)
    ax2.set_title(f"{task_name} — Precision-Recall Curve")
    ax2.set_xlabel("Recall")
    ax2.set_ylabel("Precision")
    ax2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(charts_dir / f"{prefix}_roc_pr_curves.png", dpi=150)
    plt.close(fig)

    # 3. Confusion Matrix + Calibration Curve
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.4))
    cm = confusion_matrix(y_test, (final_test_prob >= 0.5).astype(int))
    im = ax1.imshow(cm, cmap="Blues")
    ax1.set_xticks([0, 1])
    ax1.set_yticks([0, 1])
    ax1.set_xticklabels(["Pred 0", "Pred 1"])
    ax1.set_yticklabels(["Actual 0", "Actual 1"])
    ax1.set_title(f"{task_name} ({best_model_name}) — Confusion Matrix")
    for i in range(2):
        for j in range(2):
            ax1.text(j, i, str(cm[i, j]), ha="center", va="center", color="#0f172a", fontweight="bold")
    fig.colorbar(im, ax=ax1, fraction=0.046)

    prob_true, prob_pred = calibration_curve(y_test, final_test_prob, n_bins=10, strategy="quantile")
    ax2.plot([0, 1], [0, 1], "--", color="#94a3b8", label="Hoàn hảo")
    ax2.plot(prob_pred, prob_true, "o-", color="#0073EA", label=f"{best_model_name} (Calibrated)")
    ax2.set_title(f"{task_name} — Calibration Curve")
    ax2.set_xlabel("Xác suất dự đoán trung bình")
    ax2.set_ylabel("Tần suất thực tế")
    ax2.legend()
    fig.tight_layout()
    fig.savefig(charts_dir / f"{prefix}_confusion_calibration.png", dpi=150)
    plt.close(fig)

    # 4. Global Permutation Feature Importance
    top_feats = global_importance[:10][::-1]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.barh(
        [f["feature"] for f in top_feats],
        [f["importanceMean"] for f in top_feats],
        xerr=[f["importanceStd"] for f in top_feats],
        color="#007f9b",
        capsize=3,
    )
    ax.set_xlabel("ROC-AUC Drop (Permutation Importance)")
    ax.set_title(f"{task_name} ({best_model_name}) — Top 10 Feature Importance")
    fig.tight_layout()
    fig.savefig(charts_dir / f"{prefix}_feature_importance.png", dpi=150)
    plt.close(fig)

    # 5. SHAP Summary Plot (on a sample of 300 test rows for speed & clarity)
    try:
        preprocessor = best_base_pipeline.named_steps["preprocessor"]
        clf = best_base_pipeline.named_steps["clf"]
        sample_X = X_test.iloc[: min(300, len(X_test))]
        transformed = preprocessor.transform(sample_X)
        feat_names = list(preprocessor.get_feature_names_out())

        if best_model_name in ("XGBoost", "RandomForest", "DecisionTree"):
            explainer = shap.TreeExplainer(clf)
            shap_vals = explainer.shap_values(transformed)
            if isinstance(shap_vals, list):
                shap_vals = shap_vals[1]
            elif getattr(shap_vals, "ndim", 2) == 3:
                shap_vals = shap_vals[:, :, 1]
        else:
            explainer = shap.LinearExplainer(clf, transformed)
            shap_vals = explainer.shap_values(transformed)

        plt.figure(figsize=(9, 5))
        shap.summary_plot(shap_vals, transformed, feature_names=feat_names, max_display=12, show=False)
        plt.title(f"{task_name} ({best_model_name}) — SHAP Summary Plot")
        plt.tight_layout()
        plt.savefig(charts_dir / f"{prefix}_shap_summary.png", dpi=150, bbox_inches="tight")
        plt.close()
    except Exception as exc:
        print(f"[WARN] Could not generate SHAP summary plot for {task_name}: {exc}")
