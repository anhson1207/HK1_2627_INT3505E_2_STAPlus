"""FastAPI routes for AI Lead Scoring & Ranking."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.core.security import ALLOWED_AI_ROLES, AuthenticatedUser, require_roles
from app.schemas.ai_schemas import (
    LeadBatchPredictRequest,
    LeadBatchPredictResponse,
    LeadPredictionResponse,
    LeadRankingResponse,
)

router = APIRouter(prefix="/api/v1/ai/leads", tags=["AI Lead Scoring"])


@router.post("/{lead_id}/predict", response_model=LeadPredictionResponse)
async def predict_lead(
    lead_id: int,
    request: Request,
    forceRefresh: bool = Query(default=False, description="Bỏ qua cache và chạy lại inference"),
    user: AuthenticatedUser = Depends(require_roles(ALLOWED_AI_ROLES)),
) -> LeadPredictionResponse:
    return await request.app.state.lead_service.predict_lead(
        lead_id,
        user,
        force_refresh=forceRefresh,
    )


@router.get("/{lead_id}/score", response_model=LeadPredictionResponse)
async def get_lead_score(
    lead_id: int,
    request: Request,
    user: AuthenticatedUser = Depends(require_roles(ALLOWED_AI_ROLES)),
) -> LeadPredictionResponse:
    return await request.app.state.lead_service.get_lead_score(lead_id, user)


@router.post("/predict-batch", response_model=LeadBatchPredictResponse)
async def predict_leads_batch(
    payload: LeadBatchPredictRequest,
    request: Request,
    user: AuthenticatedUser = Depends(require_roles(ALLOWED_AI_ROLES)),
) -> LeadBatchPredictResponse:
    return await request.app.state.lead_service.predict_batch(
        payload.leadIds,
        user,
        force_refresh=payload.forceRefresh,
    )


@router.get("/ranking", response_model=LeadRankingResponse)
async def get_lead_ranking(
    request: Request,
    page: int = Query(default=0, ge=0),
    size: int = Query(default=10, ge=1, le=100),
    priority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sortDir: str = Query(default="desc", pattern="^(asc|desc)$"),
    user: AuthenticatedUser = Depends(require_roles(ALLOWED_AI_ROLES)),
) -> LeadRankingResponse:
    return await request.app.state.lead_service.get_ranking(
        user,
        page=page,
        size=size,
        priority=priority,
        search=search,
        sort_dir=sortDir,
    )
