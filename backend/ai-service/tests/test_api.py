"""FastAPI API, RBAC, IDOR, Error Handling & Feature Flag tests for AI Lead Scoring Service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

TEST_SECRET = "unit-test-jwt-secret-key-at-least-32-characters"


def _make_token(user_id: int, role: str, email: str, status: str = "ACTIVE") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": email,
        "userId": user_id,
        "role": role,
        "status": status,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")


class FakeCrmClient:
    def __init__(self) -> None:
        self.leads = {
            101: {
                "id": 101,
                "fullName": "Nguyễn Văn Minh",
                "company": "Công ty Minh Phát",
                "email": "minh@minhphat.vn",
                "phone": "0900000001",
                "source": "WEBSITE",
                "status": "QUALIFIED",
                "notes": "Mua 20 laptop ngân sách 400 triệu",
                "assignedUserId": 2,
                "createdAt": "2026-11-25T09:00:00",
                "updatedAt": "2026-12-01T10:00:00",
            },
            102: {
                "id": 102,
                "fullName": "Lead Khác",
                "company": "Công ty Khác",
                "email": "other@gmail.com",
                "phone": "0900000002",
                "source": "FACEBOOK",
                "status": "NEW",
                "notes": "",
                "assignedUserId": 3,
                "createdAt": "2026-11-10T09:00:00",
                "updatedAt": "2026-11-11T09:00:00",
            },
            103: {
                "id": 103,
                "fullName": "Lead Đã Chuyển Đổi",
                "source": "WEBSITE",
                "status": "CONVERTED",
                "assignedUserId": 2,
                "createdAt": "2026-11-01T09:00:00",
                "updatedAt": "2026-11-15T09:00:00",
            },
        }

    async def get_lead(self, lead_id: int, _user):
        if lead_id not in self.leads:
            raise HTTPException(status_code=404, detail="Lead not found")
        return self.leads[lead_id]

    async def list_all_accessible_leads(self, user, *, search=None, max_pages=5):
        items = list(self.leads.values())
        if not user.is_admin_or_manager:
            items = [l for l in items if l.get("assignedUserId") == user.user_id]
        return items

    async def get_reminders(self, _entity_type: str, _entity_id: int, _user):
        return [{"status": "COMPLETED", "createdAt": "2026-11-26T09:00:00", "dueAt": "2026-11-27T09:00:00"}]


@pytest.fixture()
def client(tmp_path: Path):
    settings = Settings(
        jwt_secret=TEST_SECRET,
        ai_cache_db_path=str(tmp_path / "test_cache.db"),
    )
    app = create_app(settings)
    with TestClient(app) as tc:
        fake = FakeCrmClient()
        app.state.crm_client = fake
        app.state.lead_service._crm = fake
        yield tc


def test_health_and_readiness(client: TestClient):
    r_h = client.get("/health")
    assert r_h.status_code == 200
    assert r_h.json()["ready"] is True

    r_r = client.get("/ready")
    assert r_r.status_code == 200
    assert r_r.json()["ready"] is True
    assert list(r_r.json()["models"].keys()) == ["lead_scoring"]


def test_authentication_and_rbac(client: TestClient):
    assert client.post("/api/v1/ai/leads/101/predict").status_code == 401
    assert client.post("/api/v1/ai/leads/101/predict", headers={"Authorization": "Bearer invalid"}).status_code == 401

    t_supp = _make_token(12, "SUPPORT", "support01@crm.example")
    assert client.post("/api/v1/ai/leads/101/predict", headers={"Authorization": f"Bearer {t_supp}"}).status_code == 403
    assert client.get("/api/v1/ai/leads/ranking", headers={"Authorization": f"Bearer {t_supp}"}).status_code == 403

    t_sales = _make_token(2, "SALES", "sales01@crm.example")
    assert client.get("/api/v1/ai/models", headers={"Authorization": f"Bearer {t_sales}"}).status_code == 403


def test_lead_scoring_idor_and_terminal_conflict(client: TestClient):
    t_sales = _make_token(2, "SALES", "sales01@crm.example")
    hdr = {"Authorization": f"Bearer {t_sales}"}

    res = client.post("/api/v1/ai/leads/101/predict", headers=hdr)
    assert res.status_code == 200
    body = res.json()
    assert 0.0 <= body["conversionProbability"] <= 1.0
    assert 0 <= body["score"] <= 100
    assert body["modelStatus"] == "DEMO"
    assert len(body["explanations"]) >= 3
    assert len(body["recommendedActions"]) >= 1

    res2 = client.get("/api/v1/ai/leads/101/score", headers=hdr)
    assert res2.status_code == 200
    assert res2.json()["cached"] is True

    # IDOR on lead 102 owned by sales #3 -> 403
    assert client.post("/api/v1/ai/leads/102/predict", headers=hdr).status_code == 403
    # Converted lead -> 409
    assert client.post("/api/v1/ai/leads/103/predict", headers=hdr).status_code == 409
    # Non-existent lead -> 404
    assert client.post("/api/v1/ai/leads/99999/predict", headers=hdr).status_code == 404


def test_lead_ranking_model_metadata_and_batch_limits(client: TestClient):
    t_admin = _make_token(1, "ADMIN", "admin@crm.example")
    hdr = {"Authorization": f"Bearer {t_admin}"}

    rk = client.get("/api/v1/ai/leads/ranking?page=0&size=10", headers=hdr)
    assert rk.status_code == 200
    assert rk.json()["totalElements"] == 2

    m_res = client.get("/api/v1/ai/models", headers=hdr)
    assert m_res.status_code == 200
    assert len(m_res.json()["models"]) == 1
    assert m_res.json()["models"][0]["modelType"] == "lead_scoring"

    met_res = client.get("/api/v1/ai/models/lead_scoring/metrics", headers=hdr)
    assert met_res.status_code == 200
    assert met_res.json()["evaluationMetrics"]["roc_auc"] > 0.65

    b_res = client.post(
        "/api/v1/ai/leads/predict-batch",
        headers=hdr,
        json={"leadIds": list(range(1, 55))},
    )
    assert b_res.status_code == 422


def test_feature_flag_ai_disabled_returns_503(tmp_path: Path):
    settings = Settings(
        jwt_secret=TEST_SECRET,
        ai_enabled=False,
        ai_cache_db_path=str(tmp_path / "disabled_cache.db"),
    )
    app = create_app(settings)
    with TestClient(app) as tc:
        assert tc.get("/ready").status_code == 503
        t_admin = _make_token(1, "ADMIN", "admin@crm.example")
        assert tc.get("/api/v1/ai/leads/ranking", headers={"Authorization": f"Bearer {t_admin}"}).status_code == 503
