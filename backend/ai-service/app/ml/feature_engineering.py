"""Shared, leakage-free feature engineering for Lead Scoring & Deal Win Prediction.

This module is the single source of truth used identically during offline training
and online FastAPI inference. Forbidden post-outcome / PII columns are never
included in feature dictionaries.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timezone
from typing import Any

# ---------------------------------------------------------------------------
# Constants & Canonical Feature Schemas
# ---------------------------------------------------------------------------

ALLOWED_LEAD_SOURCES = (
    "WEBSITE",
    "FACEBOOK",
    "ZALO",
    "GOOGLE_ADS",
    "REFERRAL",
    "SOCIAL_MEDIA",
    "EMAIL",
    "PHONE",
    "EVENT",
    "OTHER",
)

ALLOWED_ACTIVE_LEAD_STATUSES = ("NEW", "CONTACTED", "QUALIFIED")
TERMINAL_LEAD_STATUSES = ("CONVERTED", "LOST")

ALLOWED_ACTIVE_DEAL_STAGES = ("NEW", "QUALIFIED", "PROPOSAL", "NEGOTIATION")
TERMINAL_DEAL_STAGES = ("WON", "LOST")

ALLOWED_DISCOUNT_APPROVAL_STATUSES = ("NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED")

CONSUMER_EMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.com.vn",
    "hotmail.com",
    "outlook.com",
    "icloud.com",
    "live.com",
    "protonmail.com",
}

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^(?:\+?84|0)[0-9 .-]{7,14}[0-9]$")
BUDGET_RE = re.compile(
    r"(ngân sách|budget|triệu|tỷ|vnd|vnđ|đồng|\b\d{2,3}\s*(tr|m|trieu|ty)\b|\b\d{1,3}(?:[.,]\d{3}){2,}\b)",
    re.IGNORECASE,
)
QUANTITY_RE = re.compile(
    r"(\b\d+\s*(laptop|máy|thiết bị|bộ|ghế|màn hình|server|chi nhánh|nhân viên|license|gói)\b|số lượng|triển khai)",
    re.IGNORECASE,
)

LEAD_CATEGORICAL_FEATURES: list[str] = [
    "source",
    "status",
]

LEAD_NUMERIC_FEATURES: list[str] = [
    "has_valid_email",
    "has_valid_phone",
    "is_corporate_email",
    "has_company",
    "has_notes",
    "notes_length",
    "contact_completeness",
    "has_budget_signal",
    "has_quantity_signal",
    "is_assigned",
    "lead_age_days",
    "days_since_last_update",
    "follow_up_count",
    "completed_follow_up_count",
    "overdue_follow_up_count",
    "follow_up_completion_rate",
]

LEAD_ALL_FEATURES: list[str] = LEAD_CATEGORICAL_FEATURES + LEAD_NUMERIC_FEATURES

DEAL_CATEGORICAL_FEATURES: list[str] = [
    "stage",
    "discount_approval_status",
]

DEAL_NUMERIC_FEATURES: list[str] = [
    "amount",
    "log_amount",
    "deal_age_days",
    "days_since_last_update",
    "has_expected_close_date",
    "days_to_expected_close",
    "discount_requested",
    "discount_percentage",
    "has_description",
    "follow_up_count",
    "completed_follow_up_count",
    "overdue_follow_up_count",
    "customer_interaction_count",
    "customer_call_count",
    "customer_email_count",
    "customer_meeting_count",
    "days_since_last_activity",
    "customer_hist_deal_count",
    "customer_hist_won_count",
    "customer_hist_won_value",
    "customer_hist_win_rate",
]

DEAL_ALL_FEATURES: list[str] = DEAL_CATEGORICAL_FEATURES + DEAL_NUMERIC_FEATURES

# Strictly forbidden columns that must never enter model training or inference
FORBIDDEN_LEAKAGE_COLUMNS = {
    "id",
    "lead_id",
    "deal_id",
    "customer_id",
    "entity_id",
    "full_name",
    "email",
    "phone",
    "company",
    "notes",
    "deal_name",
    "owner",
    "converted_at",
    "closed_at",
    "won_at",
    "target",
    "is_converted",
    "is_won",
    "observation_timestamp",
}

LEAD_FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "source": "Nguồn tiếp cận",
    "status": "Trạng thái chăm sóc hiện tại",
    "has_valid_email": "Email hợp lệ",
    "has_valid_phone": "Số điện thoại hợp lệ",
    "is_corporate_email": "Email tên miền doanh nghiệp",
    "has_company": "Thông tin công ty",
    "has_notes": "Ghi chú nhu cầu",
    "notes_length": "Độ chi tiết ghi chú nhu cầu",
    "contact_completeness": "Độ đầy đủ thông tin liên hệ",
    "has_budget_signal": "Tín hiệu ngân sách trong ghi chú",
    "has_quantity_signal": "Tín hiệu quy mô/số lượng mua",
    "is_assigned": "Đã có nhân viên phụ trách",
    "lead_age_days": "Số ngày từ khi tiếp nhận Lead",
    "days_since_last_update": "Số ngày từ lần cập nhật gần nhất",
    "follow_up_count": "Tổng số lịch chăm sóc",
    "completed_follow_up_count": "Số lịch chăm sóc đã hoàn thành",
    "overdue_follow_up_count": "Số lịch chăm sóc quá hạn",
    "follow_up_completion_rate": "Tỷ lệ hoàn thành lịch chăm sóc",
}

DEAL_FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "stage": "Giai đoạn trong Sales Pipeline",
    "discount_approval_status": "Trạng thái duyệt chiết khấu",
    "amount": "Giá trị cơ hội (VNĐ)",
    "log_amount": "Quy mô giá trị cơ hội",
    "deal_age_days": "Tuổi của cơ hội (ngày)",
    "days_since_last_update": "Số ngày từ lần cập nhật cuối",
    "has_expected_close_date": "Có ngày dự kiến chốt",
    "days_to_expected_close": "Số ngày đến hạn chốt dự kiến",
    "discount_requested": "Có yêu cầu chiết khấu",
    "discount_percentage": "Mức chiết khấu (%)",
    "has_description": "Mô tả chi tiết cơ hội",
    "follow_up_count": "Tổng số lịch chăm sóc Deal",
    "completed_follow_up_count": "Lịch chăm sóc đã hoàn thành",
    "overdue_follow_up_count": "Lịch chăm sóc quá hạn",
    "customer_interaction_count": "Tổng số tương tác với khách hàng",
    "customer_call_count": "Số cuộc gọi tư vấn",
    "customer_email_count": "Số email trao đổi",
    "customer_meeting_count": "Số buổi họp/demo",
    "days_since_last_activity": "Số ngày từ lần tương tác gần nhất",
    "customer_hist_deal_count": "Số cơ hội lịch sử của khách hàng",
    "customer_hist_won_count": "Số hợp đồng đã chốt trước đây",
    "customer_hist_won_value": "Tổng giá trị hợp đồng lịch sử",
    "customer_hist_win_rate": "Tỷ lệ chốt lịch sử của khách hàng",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_timestamp(value: Any, fallback: datetime | None = None) -> datetime:
    """Parse ISO-8601 date/datetime strings safely into timezone-naive UTC datetime."""
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
    if isinstance(value, str) and value.strip():
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
            return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            try:
                return datetime.strptime(text[:10], "%Y-%m-%d")
            except ValueError:
                pass
    return fallback if fallback is not None else datetime.now(timezone.utc).replace(tzinfo=None)


def is_valid_email(email: str | None) -> bool:
    return bool(email and EMAIL_RE.match(email.strip()))


def is_corporate_email(email: str | None) -> bool:
    if not is_valid_email(email):
        return False
    domain = email.strip().lower().split("@", 1)[1]
    return domain not in CONSUMER_EMAIL_DOMAINS


def is_valid_phone(phone: str | None) -> bool:
    return bool(phone and PHONE_RE.match(phone.strip()))


def compute_feature_hash(features: dict[str, Any]) -> str:
    """Deterministic SHA-256 hash of a feature dict for cache invalidation."""
    canonical = json.dumps(features, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


def _summarize_reminders(
    reminders: list[dict[str, Any]],
    observation_time: datetime,
) -> tuple[int, int, int, float]:
    """Summarize follow-up reminders strictly created at/before observation_time."""
    total = 0
    completed = 0
    overdue = 0
    for rem in reminders:
        created_at = parse_timestamp(rem.get("createdAt"), observation_time)
        if created_at > observation_time:
            continue
        total += 1
        status = str(rem.get("status") or "PENDING").upper()
        if status == "COMPLETED":
            completed += 1
        else:
            due_at = parse_timestamp(rem.get("dueAt"), observation_time)
            if due_at < observation_time:
                overdue += 1
    completion_rate = round(completed / total, 4) if total > 0 else 0.0
    return total, completed, overdue, completion_rate


# ---------------------------------------------------------------------------
# Online Feature Extraction (Lead & Deal)
# ---------------------------------------------------------------------------

def extract_lead_features(
    lead: dict[str, Any],
    reminders: list[dict[str, Any]] | None = None,
    observation_time: datetime | None = None,
) -> dict[str, Any]:
    """Extract leakage-free feature vector for an active Lead."""
    obs = parse_timestamp(observation_time) if observation_time else datetime.now(timezone.utc).replace(tzinfo=None)

    raw_source = str(lead.get("source") or "OTHER").strip().upper()
    source = raw_source if raw_source in ALLOWED_LEAD_SOURCES else "OTHER"

    raw_status = str(lead.get("status") or "NEW").strip().upper()
    status = raw_status if raw_status in ALLOWED_ACTIVE_LEAD_STATUSES else "NEW"

    email = (lead.get("email") or "").strip()
    phone = (lead.get("phone") or "").strip()
    company = (lead.get("company") or "").strip()
    notes = (lead.get("notes") or "").strip()

    valid_email = 1 if is_valid_email(email) else 0
    valid_phone = 1 if is_valid_phone(phone) else 0
    corp_email = 1 if is_corporate_email(email) else 0
    has_company = 1 if len(company) >= 2 else 0
    has_notes = 1 if len(notes) >= 5 else 0
    notes_length = min(len(notes), 1000)
    contact_completeness = round((valid_email + valid_phone + has_company + has_notes) / 4.0, 4)
    has_budget_signal = 1 if (notes and BUDGET_RE.search(notes)) else 0
    has_quantity_signal = 1 if (notes and QUANTITY_RE.search(notes)) else 0
    is_assigned = 1 if lead.get("assignedUserId") else 0

    created_at = parse_timestamp(lead.get("createdAt"), obs)
    updated_at = parse_timestamp(lead.get("updatedAt"), created_at)
    lead_age_days = max(0.0, min((obs - created_at).total_seconds() / 86400.0, 365.0))
    days_since_last_update = max(0.0, min((obs - updated_at).total_seconds() / 86400.0, 365.0))

    fu_total, fu_completed, fu_overdue, fu_rate = _summarize_reminders(reminders or [], obs)

    return {
        "source": source,
        "status": status,
        "has_valid_email": valid_email,
        "has_valid_phone": valid_phone,
        "is_corporate_email": corp_email,
        "has_company": has_company,
        "has_notes": has_notes,
        "notes_length": notes_length,
        "contact_completeness": contact_completeness,
        "has_budget_signal": has_budget_signal,
        "has_quantity_signal": has_quantity_signal,
        "is_assigned": is_assigned,
        "lead_age_days": round(lead_age_days, 2),
        "days_since_last_update": round(days_since_last_update, 2),
        "follow_up_count": fu_total,
        "completed_follow_up_count": fu_completed,
        "overdue_follow_up_count": fu_overdue,
        "follow_up_completion_rate": fu_rate,
    }


def extract_deal_features(
    deal: dict[str, Any],
    customer_activities: list[dict[str, Any]] | None = None,
    customer_deals: list[dict[str, Any]] | None = None,
    reminders: list[dict[str, Any]] | None = None,
    observation_time: datetime | None = None,
) -> dict[str, Any]:
    """Extract leakage-free feature vector for an active Deal."""
    obs = parse_timestamp(observation_time) if observation_time else datetime.now(timezone.utc).replace(tzinfo=None)
    current_deal_id = deal.get("id")

    raw_stage = str(deal.get("stage") or "NEW").strip().upper()
    if raw_stage in ("PROSPECT", "OPEN"):
        raw_stage = "NEW"
    stage = raw_stage if raw_stage in ALLOWED_ACTIVE_DEAL_STAGES else "NEW"

    amount = max(0.0, float(deal.get("amount") or 0.0))
    log_amount = round(math.log1p(amount), 4)

    created_at = parse_timestamp(deal.get("createdAt"), obs)
    updated_at = parse_timestamp(deal.get("updatedAt"), created_at)
    deal_age_days = max(0.0, min((obs - created_at).total_seconds() / 86400.0, 365.0))
    days_since_last_update = max(0.0, min((obs - updated_at).total_seconds() / 86400.0, 365.0))

    raw_close = deal.get("expectedClosingDate") or deal.get("expectedCloseDate")
    if raw_close and str(raw_close).strip():
        close_dt = parse_timestamp(raw_close, obs)
        has_expected_close_date = 1
        days_to_expected_close = max(-90.0, min((close_dt - obs).total_seconds() / 86400.0, 365.0))
    else:
        has_expected_close_date = 0
        days_to_expected_close = 30.0

    discount_pct = max(0.0, min(float(deal.get("discountPercent") or 0.0), 100.0))
    discount_requested = 1 if discount_pct > 0 else 0
    raw_approval = str(deal.get("approvalStatus") or "NOT_REQUIRED").strip().upper()
    discount_approval_status = (
        raw_approval if raw_approval in ALLOWED_DISCOUNT_APPROVAL_STATUSES else "NOT_REQUIRED"
    )

    desc = (deal.get("description") or "").strip()
    has_description = 1 if len(desc) >= 5 else 0

    fu_total, fu_completed, fu_overdue, _ = _summarize_reminders(reminders or [], obs)

    # Customer activities strictly at/before observation_time
    act_total = 0
    act_call = 0
    act_email = 0
    act_meeting = 0
    latest_act_time: datetime | None = None
    for act in customer_activities or []:
        act_dt = parse_timestamp(act.get("createdAt"), obs)
        if act_dt > obs:
            continue
        act_total += 1
        atype = str(act.get("type") or "NOTE").strip().upper()
        if atype == "CALL":
            act_call += 1
        elif atype == "EMAIL":
            act_email += 1
        elif atype == "MEETING":
            act_meeting += 1
        if latest_act_time is None or act_dt > latest_act_time:
            latest_act_time = act_dt

    if latest_act_time is not None:
        days_since_last_activity = max(0.0, min((obs - latest_act_time).total_seconds() / 86400.0, 180.0))
    else:
        days_since_last_activity = 90.0

    # Customer historical closed deals BEFORE observation_time (strictly excluding current deal!)
    hist_deal_count = 0
    hist_won_count = 0
    hist_won_value = 0.0
    for other in customer_deals or []:
        if current_deal_id is not None and other.get("id") == current_deal_id:
            continue
        other_stage = str(other.get("stage") or "").strip().upper()
        if other_stage not in TERMINAL_DEAL_STAGES:
            continue
        other_closed = parse_timestamp(other.get("updatedAt") or other.get("createdAt"), obs)
        if other_closed > obs:
            continue
        hist_deal_count += 1
        if other_stage == "WON":
            hist_won_count += 1
            hist_won_value += max(0.0, float(other.get("amount") or 0.0))

    hist_win_rate = round(hist_won_count / hist_deal_count, 4) if hist_deal_count > 0 else 0.0

    return {
        "stage": stage,
        "discount_approval_status": discount_approval_status,
        "amount": round(amount, 2),
        "log_amount": log_amount,
        "deal_age_days": round(deal_age_days, 2),
        "days_since_last_update": round(days_since_last_update, 2),
        "has_expected_close_date": has_expected_close_date,
        "days_to_expected_close": round(days_to_expected_close, 2),
        "discount_requested": discount_requested,
        "discount_percentage": round(discount_pct, 2),
        "has_description": has_description,
        "follow_up_count": fu_total,
        "completed_follow_up_count": fu_completed,
        "overdue_follow_up_count": fu_overdue,
        "customer_interaction_count": act_total,
        "customer_call_count": act_call,
        "customer_email_count": act_email,
        "customer_meeting_count": act_meeting,
        "days_since_last_activity": round(days_since_last_activity, 2),
        "customer_hist_deal_count": hist_deal_count,
        "customer_hist_won_count": hist_won_count,
        "customer_hist_won_value": round(hist_won_value, 2),
        "customer_hist_win_rate": hist_win_rate,
    }
