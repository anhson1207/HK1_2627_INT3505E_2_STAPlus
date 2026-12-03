"""Lead Scoring inference & ranking orchestration service."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from fastapi import HTTPException, status

from app.clients.crm_client import CrmServiceClient
from app.core.config import Settings
from app.core.security import AuthenticatedUser, enforce_lead_access
from app.ml.feature_engineering import (
    TERMINAL_LEAD_STATUSES,
    compute_feature_hash,
    extract_lead_features,
)
from app.ml.model_loader import ModelRegistry
from app.schemas.ai_schemas import (
    LeadBatchPredictResponse,
    LeadPredictionResponse,
    LeadPriority,
    LeadRankingItem,
    LeadRankingResponse,
)
from app.services.explanation import explain_single_prediction
from app.services.prediction_cache import PredictionCache
from app.services.recommendation import recommend_lead_actions


class LeadScoringService:
    def __init__(
        self,
        settings: Settings,
        registry: ModelRegistry,
        crm_client: CrmServiceClient,
        cache: PredictionCache,
    ) -> None:
        self._settings = settings
        self._registry = registry
        self._crm = crm_client
        self._cache = cache

    def _classify_priority(self, score: int) -> LeadPriority:
        if score >= self._settings.lead_priority_very_high:
            return "VERY_HIGH"
        if score >= self._settings.lead_priority_high:
            return "HIGH"
        if score >= self._settings.lead_priority_medium:
            return "MEDIUM"
        if score >= self._settings.lead_priority_low:
            return "LOW"
        return "VERY_LOW"

    def _require_model(self):
        if not self._settings.ai_enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Tính năng AI đang tạm tắt bởi cấu hình hệ thống.",
            )
        loaded = self._registry.get("lead_scoring")
        if loaded is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Mô hình AI Lead Scoring chưa sẵn sàng.",
            )
        return loaded

    def predict_from_data(
        self,
        lead: dict[str, Any],
        reminders: list[dict[str, Any]],
        *,
        force_refresh: bool = False,
        include_explanations: bool = True,
    ) -> LeadPredictionResponse:
        loaded = self._require_model()
        lead_id = int(lead["id"])
        lead_status = str(lead.get("status") or "NEW").upper()
        if lead_status in TERMINAL_LEAD_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Lead #{lead_id} đã ở trạng thái kết thúc ({lead_status}), không cần dự đoán chuyển đổi.",
            )

        features = extract_lead_features(lead, reminders=reminders)
        feature_hash = compute_feature_hash(features)
        model_version = str(loaded.metadata.get("modelVersion", "lead-scoring-v1"))

        if not force_refresh:
            cached = self._cache.get("LEAD", lead_id, model_version, feature_hash)
            if cached is not None:
                return LeadPredictionResponse(**cached)

        cols = loaded.bundle["feature_columns"]
        df = pd.DataFrame([{c: features[c] for c in cols}])
        prob = float(loaded.bundle["predictor"].predict_proba(df)[0, 1])
        prob = max(0.0, min(1.0, prob))
        score = int(round(prob * 100))
        priority = self._classify_priority(score)

        explanations = (
            explain_single_prediction(loaded, features, is_lead=True, top_k=5)
            if include_explanations
            else []
        )
        actions = recommend_lead_actions(features, score, priority)
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        response = LeadPredictionResponse(
            leadId=lead_id,
            conversionProbability=round(prob, 4),
            score=score,
            priority=priority,
            predictionHorizonDays=int(loaded.metadata.get("predictionHorizonDays", 30)),
            modelVersion=model_version,
            modelStatus=str(loaded.metadata.get("modelStatus", "DEMO")),
            explanations=explanations,
            recommendedActions=actions,
            predictedAt=now_iso,
            cached=False,
        )
        if include_explanations:
            self._cache.set("LEAD", lead_id, model_version, feature_hash, response.model_dump())
        return response

    async def predict_lead(
        self,
        lead_id: int,
        user: AuthenticatedUser,
        *,
        force_refresh: bool = False,
    ) -> LeadPredictionResponse:
        self._require_model()
        lead = await self._crm.get_lead(lead_id, user)
        enforce_lead_access(user, lead)
        reminders = await self._crm.get_reminders("LEAD", lead_id, user)
        return self.predict_from_data(lead, reminders, force_refresh=force_refresh)

    async def get_lead_score(self, lead_id: int, user: AuthenticatedUser) -> LeadPredictionResponse:
        return await self.predict_lead(lead_id, user, force_refresh=False)

    async def predict_batch(
        self,
        lead_ids: list[int],
        user: AuthenticatedUser,
        *,
        force_refresh: bool = False,
    ) -> LeadBatchPredictResponse:
        self._require_model()
        if len(lead_ids) > self._settings.ai_max_batch_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Kích thước batch tối đa là {self._settings.ai_max_batch_size} Lead.",
            )

        sem = asyncio.Semaphore(8)
        predictions: list[LeadPredictionResponse] = []
        failed_ids: list[int] = []

        async def _score_one(lid: int) -> None:
            async with sem:
                try:
                    res = await self.predict_lead(lid, user, force_refresh=force_refresh)
                    predictions.append(res)
                except HTTPException:
                    failed_ids.append(lid)
                except Exception:
                    failed_ids.append(lid)

        await asyncio.gather(*(_score_one(lid) for lid in lead_ids))
        predictions.sort(key=lambda p: p.score, reverse=True)
        return LeadBatchPredictResponse(
            predictions=predictions,
            failedIds=failed_ids,
            totalRequested=len(lead_ids),
            totalSucceeded=len(predictions),
        )

    async def get_ranking(
        self,
        user: AuthenticatedUser,
        *,
        page: int = 0,
        size: int = 10,
        priority: str | None = None,
        search: str | None = None,
        sort_dir: str = "desc",
    ) -> LeadRankingResponse:
        loaded = self._require_model()
        leads = await self._crm.list_all_accessible_leads(user, search=search)

        # Keep only active leads within user's authorized scope
        active_leads: list[dict[str, Any]] = []
        for lead in leads:
            st = str(lead.get("status") or "NEW").upper()
            if st in TERMINAL_LEAD_STATUSES:
                continue
            if not user.is_admin_or_manager:
                if lead.get("assignedUserId") is None or int(lead["assignedUserId"]) != user.user_id:
                    continue
            active_leads.append(lead)

        if not active_leads:
            return LeadRankingResponse(
                content=[],
                page=page,
                size=size,
                totalElements=0,
                totalPages=0,
                priorityDistribution={k: 0 for k in ("VERY_HIGH", "HIGH", "MEDIUM", "LOW", "VERY_LOW")},
            )

        # Vectorized batch scoring for high throughput on ranking endpoint
        model_version = str(loaded.metadata.get("modelVersion", "lead-scoring-v1"))
        model_status = str(loaded.metadata.get("modelStatus", "DEMO"))
        cols = loaded.bundle["feature_columns"]
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

        # Fetch reminders concurrently with bounded concurrency for active leads (fast local calls)
        sem = asyncio.Semaphore(12)
        reminders_map: dict[int, list[dict[str, Any]]] = {}

        async def _fetch_rem(lid: int) -> None:
            async with sem:
                reminders_map[lid] = await self._crm.get_reminders("LEAD", lid, user)

        await asyncio.gather(*(_fetch_rem(int(l["id"])) for l in active_leads))

        feature_rows = [
            extract_lead_features(lead, reminders=reminders_map.get(int(lead["id"]), []))
            for lead in active_leads
        ]
        batch_df = pd.DataFrame([{c: row[c] for c in cols} for row in feature_rows])
        probs = loaded.bundle["predictor"].predict_proba(batch_df)[:, 1]

        dist = {k: 0 for k in ("VERY_HIGH", "HIGH", "MEDIUM", "LOW", "VERY_LOW")}
        ranked_items: list[LeadRankingItem] = []

        for lead, prob in zip(active_leads, probs):
            p = max(0.0, min(1.0, float(prob)))
            sc = int(round(p * 100))
            pr = self._classify_priority(sc)
            dist[pr] += 1
            if priority and pr != priority.upper():
                continue
            ranked_items.append(
                LeadRankingItem(
                    leadId=int(lead["id"]),
                    fullName=str(lead.get("fullName") or ""),
                    company=lead.get("company"),
                    status=str(lead.get("status") or "NEW"),
                    source=str(lead.get("source") or "OTHER"),
                    assignedUserId=lead.get("assignedUserId"),
                    conversionProbability=round(p, 4),
                    score=sc,
                    priority=pr,
                    modelVersion=model_version,
                    modelStatus=model_status,
                    predictedAt=now_iso,
                )
            )

        reverse = sort_dir.lower() != "asc"
        ranked_items.sort(key=lambda item: (item.score, item.conversionProbability), reverse=reverse)

        total = len(ranked_items)
        total_pages = (total + size - 1) // size if size > 0 else 0
        start = page * size
        page_items = ranked_items[start : start + size]

        return LeadRankingResponse(
            content=page_items,
            page=page,
            size=size,
            totalElements=total,
            totalPages=total_pages,
            priorityDistribution=dist,
        )
