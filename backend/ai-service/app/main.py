"""Main FastAPI application entry point for STAPlus AI Service (port 8089)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health_routes import router as health_router
from app.api.lead_routes import router as lead_router
from app.clients.crm_client import CrmServiceClient
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, correlation_id_middleware
from app.ml.model_loader import ModelRegistry
from app.services.lead_scoring import LeadScoringService
from app.services.prediction_cache import PredictionCache


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    configure_logging()
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        registry = ModelRegistry(settings)
        if settings.ai_enabled:
            registry.load_all()
        cache = PredictionCache(
            db_path=settings.resolved_cache_db_path,
            ttl_seconds=settings.ai_prediction_cache_ttl,
        )
        crm_client = CrmServiceClient(settings)
        app.state.settings = settings
        app.state.model_registry = registry
        app.state.prediction_cache = cache
        app.state.crm_client = crm_client
        app.state.lead_service = LeadScoringService(settings, registry, crm_client, cache)
        yield

    app = FastAPI(
        title="STAPlus CRM — AI Lead Scoring Service",
        version="1.0.0",
        description=(
            "Microservice độc lập cung cấp mô hình Machine Learning dự đoán khả năng chuyển đổi Lead trong 30 ngày "
            "(AI Lead Scoring) và giải thích SHAP cho hệ thống STAPlus CRM."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(correlation_id_middleware)

    app.include_router(health_router)
    app.include_router(lead_router)
    return app


app = create_app()
