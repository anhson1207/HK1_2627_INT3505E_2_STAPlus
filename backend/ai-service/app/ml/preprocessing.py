"""Scikit-learn ColumnTransformer builders ensuring identical train/inference preprocessing."""

from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def build_preprocessor(
    categorical_features: list[str],
    numeric_features: list[str],
    *,
    scale_numeric: bool = True,
) -> ColumnTransformer:
    """Build a leakage-safe ColumnTransformer fit strictly on training folds."""
    numeric_steps: list[tuple[str, object]] = [
        ("imputer", SimpleImputer(strategy="median")),
    ]
    if scale_numeric:
        numeric_steps.append(("scaler", StandardScaler()))

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="OTHER")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("cat", categorical_pipeline, categorical_features),
            ("num", Pipeline(steps=numeric_steps), numeric_features),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )
