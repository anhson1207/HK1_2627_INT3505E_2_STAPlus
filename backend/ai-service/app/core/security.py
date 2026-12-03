"""JWT authentication and RBAC/ownership enforcement for AI Service.

Defense-in-depth: never trust client-supplied X-User-Id or X-User-Role headers directly;
always validate the signed JWT Bearer token using the shared JWT_SECRET.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import jwt
from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings

ALLOWED_AI_ROLES = {"ADMIN", "MANAGER", "SALES"}
ADMIN_MANAGER_ROLES = {"ADMIN", "MANAGER"}


@dataclass(frozen=True)
class AuthenticatedUser:
    user_id: int
    email: str
    role: str
    status: str
    raw_token: str

    @property
    def is_admin_or_manager(self) -> bool:
        return self.role in ADMIN_MANAGER_ROLES


def _decode_jwt(token: str, secret: str) -> dict:
    if not secret or len(secret) < 16:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cấu hình xác thực của AI Service chưa sẵn sàng.",
        )
    try:
        return jwt.decode(token, secret, algorithms=["HS256", "HS384", "HS512"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token xác thực không hợp lệ.",
        ) from exc


def get_current_user(
    request: Request,
) -> AuthenticatedUser:
    settings: Settings = getattr(request.app.state, "settings", None) or get_settings()
    auth_header = request.headers.get("Authorization") or ""
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu xác thực Bearer JWT để truy cập AI Service.",
        )

    raw_token = auth_header[7:].strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token xác thực trống.",
        )

    claims = _decode_jwt(raw_token, settings.jwt_secret)
    email = str(claims.get("sub") or "").strip()
    role = str(claims.get("role") or "").strip().upper()
    user_status = str(claims.get("status") or "ACTIVE").strip().upper()
    user_id = claims.get("userId")

    if not email or not role or user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Thông tin định danh trong JWT không hợp lệ.",
        )

    if user_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản chưa được kích hoạt để sử dụng tính năng AI.",
        )

    return AuthenticatedUser(
        user_id=int(user_id),
        email=email,
        role=role,
        status=user_status,
        raw_token=raw_token,
    )


def require_roles(allowed: Iterable[str]):
    allowed_set = {r.upper() for r in allowed}

    def dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền truy cập chức năng dự đoán AI này.",
            )
        return user

    return dependency


def enforce_lead_access(user: AuthenticatedUser, lead: dict) -> None:
    """Prevent IDOR/BOLA: SALES may only score Leads assigned to them."""
    if user.is_admin_or_manager:
        return
    assigned_id = lead.get("assignedUserId")
    if assigned_id is None or int(assigned_id) != user.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn chỉ có thể xem phân tích AI cho các Lead thuộc quyền phụ trách của mình.",
        )


def enforce_deal_access(user: AuthenticatedUser, deal: dict) -> None:
    """Prevent IDOR/BOLA: SALES may only score Deals belonging to them."""
    if user.is_admin_or_manager:
        return
    sales_id = deal.get("salesId")
    if sales_id is not None and int(sales_id) == user.user_id:
        return
    owner = str(deal.get("owner") or "").strip().lower()
    if owner and owner == user.email.lower():
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Bạn chỉ có thể xem phân tích AI cho các Deal thuộc quyền phụ trách của mình.",
    )
