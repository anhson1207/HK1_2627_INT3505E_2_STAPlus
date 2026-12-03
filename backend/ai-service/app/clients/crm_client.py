"""HTTP clients for inter-service communication (strictly loose coupling, no direct DB access)."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings
from app.core.logging import correlation_id_var
from app.core.security import AuthenticatedUser

logger = logging.getLogger("ai_service.clients")


class CrmServiceClient:
    """Async HTTP client talking to Lead, Customer, Sales, and Notification services."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._timeout = httpx.Timeout(settings.ai_http_timeout_seconds)

    def _headers(self, user: AuthenticatedUser) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {user.raw_token}",
            "X-User-Id": str(user.user_id),
            "X-User-Role": user.role,
            "X-User-Email": user.email,
            "X-Correlation-Id": correlation_id_var.get(),
            "Accept": "application/json",
        }
        if self._settings.internal_service_key:
            headers["X-Internal-Key"] = self._settings.internal_service_key
        return headers

    async def _get_json(
        self,
        url: str,
        user: AuthenticatedUser,
        *,
        params: dict[str, Any] | None = None,
        allow_404: bool = False,
        fallback_on_error: Any = None,
        retries: int = 1,
    ) -> Any:
        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for attempt in range(retries + 1):
                try:
                    resp = await client.get(url, headers=self._headers(user), params=params)
                    if resp.status_code == 404 and allow_404:
                        return None
                    if resp.status_code == 401:
                        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên đăng nhập không hợp lệ.")
                    if resp.status_code == 403:
                        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Không có quyền truy cập tài nguyên CRM.")
                    if resp.status_code == 404:
                        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài nguyên yêu cầu.")
                    resp.raise_for_status()
                    return resp.json()
                except HTTPException:
                    raise
                except Exception as exc:
                    last_exc = exc
                    if attempt < retries:
                        continue
        logger.warning("Downstream GET failed (%s): %s", url, last_exc)
        if fallback_on_error is not None:
            return fallback_on_error
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dịch vụ CRM phụ trợ tạm thời không phản hồi. Vui lòng thử lại sau.",
        )

    async def get_lead(self, lead_id: int, user: AuthenticatedUser) -> dict[str, Any]:
        url = f"{self._settings.lead_service_url.rstrip('/')}/api/v1/leads/{lead_id}"
        return await self._get_json(url, user)

    async def list_leads(
        self,
        user: AuthenticatedUser,
        *,
        page: int = 0,
        size: int = 100,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        url = f"{self._settings.lead_service_url.rstrip('/')}/api/v1/leads"
        params: dict[str, Any] = {"page": page, "size": min(size, 100)}
        if search:
            params["q"] = search
        if not user.is_admin_or_manager:
            params["assignedUserId"] = user.user_id
        data = await self._get_json(url, user, params=params)
        if isinstance(data, dict) and isinstance(data.get("content"), list):
            return data["content"]
        return data if isinstance(data, list) else []

    async def list_all_accessible_leads(
        self,
        user: AuthenticatedUser,
        *,
        search: str | None = None,
        max_pages: int = 20,
    ) -> list[dict[str, Any]]:
        url = f"{self._settings.lead_service_url.rstrip('/')}/api/v1/leads"
        results: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        for page in range(max_pages):
            params: dict[str, Any] = {"page": page, "size": 100}
            if search:
                params["q"] = search
            if not user.is_admin_or_manager:
                params["assignedUserId"] = user.user_id
            data = await self._get_json(url, user, params=params)
            if isinstance(data, list):
                for item in data:
                    item_id = item.get("id")
                    if item_id is None or item_id not in seen_ids:
                        if item_id is not None:
                            seen_ids.add(item_id)
                        results.append(item)
                break
            if not isinstance(data, dict):
                break
            batch = data.get("content", [])
            added = 0
            if isinstance(batch, list):
                for item in batch:
                    item_id = item.get("id")
                    if item_id is None or item_id not in seen_ids:
                        if item_id is not None:
                            seen_ids.add(item_id)
                        results.append(item)
                        added += 1
            total_pages = int(data.get("totalPages") or 1)
            if data.get("last") is True or page + 1 >= total_pages or not batch or added == 0:
                break
        return results

    async def get_deal(self, deal_id: int, user: AuthenticatedUser) -> dict[str, Any]:
        url = f"{self._settings.sales_service_url.rstrip('/')}/deals/{deal_id}"
        return await self._get_json(url, user)

    async def list_all_accessible_deals(
        self,
        user: AuthenticatedUser,
        *,
        max_pages: int = 25,
    ) -> list[dict[str, Any]]:
        url = f"{self._settings.sales_service_url.rstrip('/')}/deals"
        results: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        for page in range(max_pages):
            # sales-service DealFilterRequest binds pgNum (0-indexed) and pgSize (max 100)
            params: dict[str, Any] = {"pgNum": page, "pgSize": 100, "order": "desc", "sortedBy": "updatedAt"}
            if not user.is_admin_or_manager:
                params["salesId"] = user.user_id
            data = await self._get_json(url, user, params=params)
            if isinstance(data, list):
                for item in data:
                    item_id = item.get("id")
                    if item_id is None or item_id not in seen_ids:
                        if item_id is not None:
                            seen_ids.add(item_id)
                        results.append(item)
                break
            if not isinstance(data, dict):
                break
            batch = data.get("content", [])
            added = 0
            if isinstance(batch, list):
                for item in batch:
                    item_id = item.get("id")
                    if item_id is None or item_id not in seen_ids:
                        if item_id is not None:
                            seen_ids.add(item_id)
                        results.append(item)
                        added += 1
            total_pages = int(data.get("totalPages") or 1)
            if data.get("last") is True or page + 1 >= total_pages or not batch or added == 0:
                break
        return results

    async def get_customer_deals(self, customer_id: int, user: AuthenticatedUser) -> list[dict[str, Any]]:
        url = f"{self._settings.sales_service_url.rstrip('/')}/deals/customer/{customer_id}"
        data = await self._get_json(url, user, allow_404=True, fallback_on_error=[])
        if not isinstance(data, list):
            return []
        # sales-service legacy query returns customerId OR salesId == id; filter strictly to customerId
        return [d for d in data if isinstance(d, dict) and d.get("customerId") == customer_id]

    async def get_customer_activities(self, customer_id: int, user: AuthenticatedUser) -> list[dict[str, Any]]:
        url = f"{self._settings.customer_service_url.rstrip('/')}/api/v1/customers/{customer_id}/activities"
        data = await self._get_json(url, user, allow_404=True, fallback_on_error=[])
        return data if isinstance(data, list) else []

    async def get_reminders(
        self,
        entity_type: str,
        entity_id: int,
        user: AuthenticatedUser,
    ) -> list[dict[str, Any]]:
        url = f"{self._settings.notification_service_url.rstrip('/')}/api/v1/reminders"
        data = await self._get_json(
            url,
            user,
            params={"entityType": entity_type, "entityId": entity_id},
            allow_404=True,
            fallback_on_error=[],
        )
        return data if isinstance(data, list) else []

    async def get_weighted_forecast(self, user: AuthenticatedUser) -> dict[str, Any] | None:
        url = f"{self._settings.sales_service_url.rstrip('/')}/deals/forecast"
        data = await self._get_json(url, user, allow_404=True, fallback_on_error=None)
        return data if isinstance(data, dict) else None
