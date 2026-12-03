"""Model registry loader with startup caching, version switching, and SHAP explainer preparation."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap

from app.core.config import Settings

logger = logging.getLogger("ai_service.model_loader")


@dataclass
class LoadedModel:
    model_type: str
    version_dir: str
    bundle: dict[str, Any]
    metadata: dict[str, Any]
    loaded_at: float
    load_time_ms: float
    shap_explainer: Any | None
    transformed_feature_names: list[str]


class ModelRegistry:
    """Loads validated ML artifacts from internal disk directory once at startup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._models: dict[str, LoadedModel] = {}
        self._errors: dict[str, str] = {}

    def load_all(self) -> None:
        self.load_model("lead_scoring", self._settings.ai_lead_model_version)

    def available_versions(self, model_type: str) -> list[str]:
        base = self._settings.resolved_model_dir / model_type
        if not base.exists():
            return []
        return sorted(
            d.name for d in base.iterdir() if d.is_dir() and (d / "pipeline.joblib").exists()
        )

    def load_model(self, model_type: str, version_dir: str) -> LoadedModel | None:
        # Strict path traversal protection: only allow simple directory names inside model_dir
        if "/" in version_dir or "\\" in version_dir or ".." in version_dir:
            self._errors[model_type] = f"Invalid model version name: {version_dir}"
            return None

        target_dir = self._settings.resolved_model_dir / model_type / version_dir
        pipeline_file = target_dir / "pipeline.joblib"
        metadata_file = target_dir / "metadata.json"

        if not pipeline_file.exists() or not metadata_file.exists():
            msg = f"Missing model artifact or metadata in {target_dir}"
            logger.error(msg)
            self._errors[model_type] = msg
            return None

        t0 = time.perf_counter()
        try:
            bundle = joblib.load(pipeline_file)
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))

            base_pipeline = bundle["base_pipeline"]
            preprocessor = base_pipeline.named_steps["preprocessor"]
            clf = base_pipeline.named_steps["clf"]
            feat_names = list(preprocessor.get_feature_names_out())

            shap_explainer = self._build_explainer(bundle["model_algorithm"], clf, preprocessor, bundle["feature_columns"])
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

            loaded = LoadedModel(
                model_type=model_type,
                version_dir=version_dir,
                bundle=bundle,
                metadata=metadata,
                loaded_at=time.time(),
                load_time_ms=elapsed_ms,
                shap_explainer=shap_explainer,
                transformed_feature_names=feat_names,
            )
            self._models[model_type] = loaded
            self._errors.pop(model_type, None)
            logger.info(
                "Loaded model %s/%s (%s) in %.2fms",
                model_type,
                version_dir,
                bundle["model_algorithm"],
                elapsed_ms,
            )
            return loaded
        except Exception as exc:
            msg = f"Failed to load model {model_type}/{version_dir}: {exc}"
            logger.exception(msg)
            self._errors[model_type] = msg
            return None

    def _build_explainer(
        self,
        algorithm: str,
        clf: Any,
        preprocessor: Any,
        feature_columns: list[str],
    ) -> Any | None:
        try:
            if algorithm in ("XGBoost", "RandomForest", "DecisionTree"):
                return shap.TreeExplainer(clf)
            if algorithm == "LogisticRegression":
                # Build zero-mean reference in scaled space for fast linear SHAP
                n_out = len(preprocessor.get_feature_names_out())
                bg = np.zeros((1, n_out), dtype=float)
                return shap.LinearExplainer(clf, bg)
        except Exception as exc:
            logger.warning("SHAP explainer init fallback for %s: %s", algorithm, exc)
        return None

    def get(self, model_type: str) -> LoadedModel | None:
        return self._models.get(model_type)

    def is_ready(self) -> bool:
        return self._settings.ai_enabled and "lead_scoring" in self._models

    def status_summary(self) -> dict[str, Any]:
        return {
            "aiEnabled": self._settings.ai_enabled,
            "ready": self.is_ready(),
            "models": {
                k: {
                    "versionDir": m.version_dir,
                    "modelVersion": m.metadata.get("modelVersion"),
                    "algorithm": m.metadata.get("modelAlgorithm"),
                    "status": m.metadata.get("modelStatus"),
                    "loadTimeMs": m.load_time_ms,
                }
                for k, m in self._models.items()
            },
            "errors": dict(self._errors),
        }
