"""Configuration settings for STAPlus AI Service."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ai_service_port: int = 8089
    ai_enabled: bool = True
    ai_model_dir: str = "models"
    ai_cache_db_path: str = "data/ai_predictions_cache.db"
    ai_prediction_cache_ttl: int = 300
    ai_max_batch_size: int = 50
    ai_http_timeout_seconds: float = 3.5

    ai_lead_model_version: str = "v1"
    ai_deal_model_version: str = "v1"

    # Priority thresholds for Lead Score (0-100), configurable
    lead_priority_very_high: int = 80
    lead_priority_high: int = 60
    lead_priority_medium: int = 40
    lead_priority_low: int = 20

    # Risk thresholds for Deal Win Score (0-100), configurable
    deal_high_potential_min: int = 65
    deal_medium_potential_min: int = 40

    lead_service_url: str = "http://localhost:8082"
    customer_service_url: str = "http://localhost:8083"
    sales_service_url: str = "http://localhost:8084"
    notification_service_url: str = "http://localhost:8087"

    jwt_secret: str = ""
    internal_service_key: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def service_root(self) -> Path:
        return Path(__file__).resolve().parents[2]

    @property
    def resolved_model_dir(self) -> Path:
        p = Path(self.ai_model_dir)
        return p if p.is_absolute() else (self.service_root / p)

    @property
    def resolved_cache_db_path(self) -> Path:
        p = Path(self.ai_cache_db_path)
        return p if p.is_absolute() else (self.service_root / p)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
