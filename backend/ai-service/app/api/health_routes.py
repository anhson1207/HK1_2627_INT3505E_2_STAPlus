"""Health, readiness, and Model Registry metadata routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.security import ADMIN_MANAGER_ROLES, AuthenticatedUser, require_roles
from app.schemas.ai_schemas import ModelListResponse, ModelSummaryItem

router = APIRouter(tags=["AI Health & Models"])


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    registry = request.app.state.model_registry
    cache = request.app.state.prediction_cache
    return {
        "status": "UP",
        "service": "ai-service",
        "ready": registry.is_ready(),
        "cache": cache.stats(),
    }


@router.get("/ready")
async def ready(request: Request) -> dict[str, Any]:
    registry = request.app.state.model_registry
    summary = registry.status_summary()
    if not summary["ready"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=summary,
        )
    return summary


@router.get("/api/v1/ai/models", response_model=ModelListResponse)
async def list_models(
    request: Request,
    _user: AuthenticatedUser = Depends(require_roles(ADMIN_MANAGER_ROLES)),
) -> ModelListResponse:
    registry = request.app.state.model_registry
    settings = request.app.state.settings
    items: list[ModelSummaryItem] = []
    for model_type in ("lead_scoring",):
        loaded = registry.get(model_type)
        if loaded is None:
            continue
        meta = loaded.metadata
        items.append(
            ModelSummaryItem(
                modelType=model_type,
                activeVersion=loaded.version_dir,
                modelVersion=str(meta.get("modelVersion")),
                modelAlgorithm=str(meta.get("modelAlgorithm")),
                modelStatus=str(meta.get("modelStatus", "DEMO")),
                trainedAt=str(meta.get("trainedAt")),
                datasetVersion=str(meta.get("datasetVersion")),
                predictionHorizonDays=int(meta.get("predictionHorizonDays", 30)),
                calibrationMethod=str(meta.get("calibrationMethod")),
                availableVersions=registry.available_versions(model_type),
            )
        )
    return ModelListResponse(aiEnabled=settings.ai_enabled, models=items)


@router.get("/api/v1/ai/models/{model_type}/metrics")
async def get_model_metrics(
    model_type: str,
    request: Request,
    _user: AuthenticatedUser = Depends(require_roles(ADMIN_MANAGER_ROLES)),
) -> dict[str, Any]:
    normalized = model_type.strip().lower()
    alias_map = {
        "lead": "lead_scoring",
        "lead_scoring": "lead_scoring",
    }
    key = alias_map.get(normalized)
    if not key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Không tìm thấy loại mô hình: {model_type}")
    loaded = request.app.state.model_registry.get(key)
    if loaded is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Mô hình chưa được tải.")
    return loaded.metadata
