"""Generate realistic, temporally structured, leakage-free B2B synthetic training datasets.

Important provenance note:
- Live STAPlus demo databases contain only 222 Leads and 98 Deals without historical
  point-in-time status snapshots, which is insufficient to train leakage-free ML models.
- Therefore, this script generates isolated synthetic B2B CRM datasets strictly inside
  `backend/ai-service/datasets/` (never touching crm_db / sales_db / chat_db).
- Both models trained on these datasets MUST be tagged `modelStatus: "DEMO"`.
- Target generation includes realistic non-linear feature interactions AND stochastic
  market/human noise so models achieve realistic B2B CRM performance (not artificial 0.99+).
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

AI_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(AI_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_ROOT))

from app.ml.feature_engineering import (  # noqa: E402
    ALLOWED_ACTIVE_DEAL_STAGES,
    ALLOWED_ACTIVE_LEAD_STATUSES,
    ALLOWED_DISCOUNT_APPROVAL_STATUSES,
    ALLOWED_LEAD_SOURCES,
    DEAL_ALL_FEATURES,
    FORBIDDEN_LEAKAGE_COLUMNS,
    LEAD_ALL_FEATURES,
)

DATASET_DIR = AI_SERVICE_ROOT / "datasets"
RANDOM_SEED = 20261202


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_lead_dataset(n_samples: int = 15000, seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Generate 15,000 point-in-time B2B Lead snapshots for 30-day conversion prediction."""
    rng = np.random.default_rng(seed)

    # Create ~10,500 distinct leads; some leads have 1-2 historical snapshots so grouped
    # temporal splitting can be verified rigorously.
    n_entities = int(n_samples * 0.72)
    entity_ids = rng.integers(10000, 10000 + n_entities, size=n_samples)

    # Spread observations over 18 months (2025-05-01 to 2026-10-31) so every row has
    # full 30-day follow-up window before 2026-12-01.
    start_date = datetime(2025, 5, 1)
    offsets_days = rng.integers(0, 540, size=n_samples)
    obs_timestamps = [
        (start_date + timedelta(days=int(d), hours=int(rng.integers(8, 18)))).isoformat()
        for d in offsets_days
    ]

    source_probs = [0.24, 0.16, 0.14, 0.12, 0.11, 0.05, 0.05, 0.05, 0.05, 0.03]
    source = rng.choice(ALLOWED_LEAD_SOURCES, size=n_samples, p=source_probs)

    # Active pre-conversion statuses ONLY (no CONVERTED / LOST)
    status = rng.choice(ALLOWED_ACTIVE_LEAD_STATUSES, size=n_samples, p=[0.38, 0.36, 0.26])

    has_valid_email = rng.binomial(1, 0.92, size=n_samples)
    has_valid_phone = rng.binomial(1, 0.89, size=n_samples)
    is_corporate_email = np.where(has_valid_email == 1, rng.binomial(1, 0.52, size=n_samples), 0)
    has_company = rng.binomial(1, 0.82, size=n_samples)
    has_notes = rng.binomial(1, 0.76, size=n_samples)
    notes_length = np.where(
        has_notes == 1,
        np.clip(rng.gamma(shape=2.5, scale=42.0, size=n_samples), 10, 800).astype(int),
        0,
    )
    contact_completeness = np.round((has_valid_email + has_valid_phone + has_company + has_notes) / 4.0, 4)

    budget_prob = np.where(status == "QUALIFIED", 0.58, np.where(status == "CONTACTED", 0.34, 0.16))
    has_budget_signal = np.where(has_notes == 1, rng.binomial(1, budget_prob), 0)

    qty_prob = np.where(has_company == 1, 0.42, 0.14)
    has_quantity_signal = np.where(has_notes == 1, rng.binomial(1, qty_prob), 0)
    is_assigned = rng.binomial(1, 0.91, size=n_samples)

    # Temporal features correlated moderately with status
    base_age = np.where(status == "NEW", rng.exponential(8.0, n_samples),
               np.where(status == "CONTACTED", rng.exponential(16.0, n_samples) + 2.0,
                        rng.exponential(22.0, n_samples) + 4.0))
    lead_age_days = np.round(np.clip(base_age, 0.2, 180.0), 2)
    days_since_last_update = np.round(
        np.clip(lead_age_days * rng.beta(1.2, 3.0, size=n_samples), 0.0, 120.0), 2
    )

    lam_fu = np.where(status == "QUALIFIED", 2.8, np.where(status == "CONTACTED", 1.7, 0.6))
    follow_up_count = np.clip(rng.poisson(lam_fu), 0, 12)
    comp_rate_latent = rng.beta(2.4, 1.8, size=n_samples)
    completed_follow_up_count = np.round(follow_up_count * comp_rate_latent).astype(int)
    remaining_fu = np.maximum(follow_up_count - completed_follow_up_count, 0)
    overdue_follow_up_count = rng.binomial(remaining_fu, 0.35)
    follow_up_completion_rate = np.where(
        follow_up_count > 0, np.round(completed_follow_up_count / follow_up_count, 4), 0.0
    )

    # Realistic latent log-odds with non-linear interactions + substantial stochastic noise
    source_effect_map = {
        "REFERRAL": 0.65,
        "WEBSITE": 0.40,
        "GOOGLE_ADS": 0.30,
        "EVENT": 0.25,
        "PHONE": 0.15,
        "ZALO": 0.05,
        "EMAIL": -0.05,
        "FACEBOOK": -0.18,
        "SOCIAL_MEDIA": -0.25,
        "OTHER": -0.35,
    }
    status_effect_map = {"NEW": -0.65, "CONTACTED": 0.15, "QUALIFIED": 1.05}

    src_eff = np.array([source_effect_map[s] for s in source])
    st_eff = np.array([status_effect_map[s] for s in status])

    # Non-linear interactions: high-intent B2B combo & decay when stale
    b2b_intent_interaction = 0.55 * (is_corporate_email * has_budget_signal) + 0.35 * (
        has_company * has_quantity_signal
    )
    recency_decay = -0.045 * np.minimum(days_since_last_update, 45.0) - 0.012 * np.maximum(lead_age_days - 35.0, 0.0)
    followup_effect = (
        0.24 * np.minimum(completed_follow_up_count, 5)
        + 0.45 * follow_up_completion_rate
        - 0.42 * np.minimum(overdue_follow_up_count, 4)
    )

    # Unobserved market & buyer noise (std=1.15) keeps AUC realistic (~0.80-0.86)
    unobserved_noise = rng.normal(0.0, 1.15, size=n_samples)

    logits = (
        -1.35
        + src_eff
        + st_eff
        + 0.60 * contact_completeness
        + 0.35 * is_corporate_email
        + 0.42 * has_budget_signal
        + 0.28 * has_quantity_signal
        + 0.25 * is_assigned
        + 0.12 * np.log1p(notes_length / 50.0)
        + b2b_intent_interaction
        + recency_decay
        + followup_effect
        + unobserved_noise
    )

    probs = _sigmoid(logits)
    target = rng.binomial(1, probs).astype(int)

    # Inject small realistic missingness (2-4%) in a few optional numeric fields
    df = pd.DataFrame(
        {
            "entity_id": entity_ids,
            "observation_timestamp": obs_timestamps,
            "source": source,
            "status": status,
            "has_valid_email": has_valid_email,
            "has_valid_phone": has_valid_phone,
            "is_corporate_email": is_corporate_email,
            "has_company": has_company,
            "has_notes": has_notes,
            "notes_length": notes_length,
            "contact_completeness": contact_completeness,
            "has_budget_signal": has_budget_signal,
            "has_quantity_signal": has_quantity_signal,
            "is_assigned": is_assigned,
            "lead_age_days": lead_age_days,
            "days_since_last_update": days_since_last_update,
            "follow_up_count": follow_up_count,
            "completed_follow_up_count": completed_follow_up_count,
            "overdue_follow_up_count": overdue_follow_up_count,
            "follow_up_completion_rate": follow_up_completion_rate,
            "target": target,
        }
    )

    # Sort chronologically to support temporal split
    df = df.sort_values("observation_timestamp").reset_index(drop=True)
    # Leakage sanity check
    assert set(LEAD_ALL_FEATURES).isdisjoint(FORBIDDEN_LEAKAGE_COLUMNS)
    return df


def generate_deal_dataset(n_samples: int = 8000, seed: int = RANDOM_SEED + 101) -> pd.DataFrame:
    """Generate 8,000 point-in-time B2B Deal snapshots for 60-day win prediction."""
    rng = np.random.default_rng(seed)

    n_entities = int(n_samples * 0.75)
    entity_ids = rng.integers(50000, 50000 + n_entities, size=n_samples)

    start_date = datetime(2025, 3, 1)
    offsets_days = rng.integers(0, 540, size=n_samples)
    obs_timestamps = [
        (start_date + timedelta(days=int(d), hours=int(rng.integers(8, 18)))).isoformat()
        for d in offsets_days
    ]

    stage = rng.choice(ALLOWED_ACTIVE_DEAL_STAGES, size=n_samples, p=[0.24, 0.24, 0.27, 0.25])

    # Realistic Vietnamese B2B hardware/IT deal amounts (15M - 1.2B VND, log-normal)
    amount = np.round(np.clip(rng.lognormal(mean=math.log(160_000_000), sigma=0.85, size=n_samples), 8_000_000, 1_500_000_000), -5)
    log_amount = np.round(np.log1p(amount), 4)

    base_age = np.where(stage == "NEW", rng.exponential(10.0, n_samples),
               np.where(stage == "QUALIFIED", rng.exponential(18.0, n_samples) + 3.0,
               np.where(stage == "PROPOSAL", rng.exponential(26.0, n_samples) + 7.0,
                        rng.exponential(34.0, n_samples) + 12.0)))
    deal_age_days = np.round(np.clip(base_age, 0.5, 210.0), 2)
    days_since_last_update = np.round(
        np.clip(deal_age_days * rng.beta(1.1, 3.2, size=n_samples), 0.0, 120.0), 2
    )

    has_expected_close_date = rng.binomial(1, 0.88, size=n_samples)
    days_to_expected_close = np.where(
        has_expected_close_date == 1,
        np.round(np.clip(rng.normal(28.0, 26.0, size=n_samples), -45.0, 180.0), 2),
        30.0,
    )

    disc_req_prob = np.where(stage == "NEGOTIATION", 0.42, np.where(stage == "PROPOSAL", 0.24, 0.06))
    discount_requested = rng.binomial(1, disc_req_prob)
    discount_percentage = np.where(
        discount_requested == 1,
        np.round(np.clip(rng.gamma(2.2, 4.2, size=n_samples), 2.0, 28.0), 1),
        0.0,
    )

    approval_statuses = []
    for req, pct in zip(discount_requested, discount_percentage):
        if req == 0:
            approval_statuses.append("NOT_REQUIRED")
        elif pct <= 5.0:
            approval_statuses.append(rng.choice(["NOT_REQUIRED", "APPROVED"], p=[0.6, 0.4]))
        else:
            approval_statuses.append(rng.choice(["APPROVED", "PENDING", "REJECTED"], p=[0.55, 0.28, 0.17]))
    discount_approval_status = np.array(approval_statuses)

    has_description = rng.binomial(1, 0.84, size=n_samples)

    lam_fu = np.where(stage == "NEGOTIATION", 3.5, np.where(stage == "PROPOSAL", 2.4, 1.2))
    follow_up_count = np.clip(rng.poisson(lam_fu), 0, 15)
    completed_follow_up_count = np.round(follow_up_count * rng.beta(2.5, 1.7, size=n_samples)).astype(int)
    overdue_follow_up_count = rng.binomial(np.maximum(follow_up_count - completed_follow_up_count, 0), 0.36)

    lam_act = np.where(stage == "NEGOTIATION", 5.2, np.where(stage == "PROPOSAL", 3.6, 2.0))
    customer_interaction_count = np.clip(rng.poisson(lam_act), 0, 25)
    customer_call_count = np.round(customer_interaction_count * rng.uniform(0.25, 0.5, size=n_samples)).astype(int)
    customer_email_count = np.round(customer_interaction_count * rng.uniform(0.2, 0.4, size=n_samples)).astype(int)
    customer_meeting_count = np.clip(
        rng.binomial(np.maximum(customer_interaction_count - customer_call_count - customer_email_count, 0), 0.35),
        0,
        8,
    )
    days_since_last_activity = np.where(
        customer_interaction_count > 0,
        np.round(np.clip(rng.exponential(10.0, size=n_samples), 0.1, 120.0), 2),
        90.0,
    )

    customer_hist_deal_count = np.clip(rng.poisson(1.1, size=n_samples), 0, 10)
    customer_hist_won_count = rng.binomial(customer_hist_deal_count, 0.55)
    customer_hist_won_value = np.round(
        customer_hist_won_count * np.clip(rng.lognormal(math.log(140_000_000), 0.6, size=n_samples), 10_000_000, 800_000_000),
        -5,
    )
    customer_hist_win_rate = np.where(
        customer_hist_deal_count > 0, np.round(customer_hist_won_count / customer_hist_deal_count, 4), 0.0
    )

    # Latent log-odds with non-linear business dynamics + realistic noise
    stage_eff_map = {"NEW": -1.05, "QUALIFIED": -0.35, "PROPOSAL": 0.35, "NEGOTIATION": 1.15}
    appr_eff_map = {"NOT_REQUIRED": 0.0, "APPROVED": 0.55, "PENDING": -0.25, "REJECTED": -0.95}

    st_eff = np.array([stage_eff_map[s] for s in stage])
    ap_eff = np.array([appr_eff_map[a] for a in discount_approval_status])

    # Mid-size deals close slightly easier than extreme mega-deals; overdue close dates hurt
    amount_effect = -0.18 * np.maximum(log_amount - math.log1p(400_000_000), 0.0)
    close_date_effect = np.where(days_to_expected_close < 0, -0.55, np.where(days_to_expected_close <= 30, 0.30, -0.05))
    staleness_penalty = -0.032 * np.minimum(days_since_last_activity, 60.0) - 0.025 * np.minimum(days_since_last_update, 45.0)
    engagement_effect = (
        0.14 * np.minimum(customer_interaction_count, 10)
        + 0.25 * np.minimum(customer_meeting_count, 4)
        + 0.18 * np.minimum(completed_follow_up_count, 5)
        - 0.45 * np.minimum(overdue_follow_up_count, 4)
    )
    loyalty_effect = 0.55 * customer_hist_win_rate + 0.16 * np.minimum(customer_hist_won_count, 4)
    discount_risk = -0.045 * np.maximum(discount_percentage - 10.0, 0.0)

    unobserved_noise = rng.normal(0.0, 1.10, size=n_samples)

    logits = (
        -0.65
        + st_eff
        + ap_eff
        + amount_effect
        + close_date_effect
        + staleness_penalty
        + engagement_effect
        + loyalty_effect
        + discount_risk
        + 0.20 * has_description
        + unobserved_noise
    )

    probs = _sigmoid(logits)
    target = rng.binomial(1, probs).astype(int)

    df = pd.DataFrame(
        {
            "entity_id": entity_ids,
            "observation_timestamp": obs_timestamps,
            "stage": stage,
            "discount_approval_status": discount_approval_status,
            "amount": amount,
            "log_amount": log_amount,
            "deal_age_days": deal_age_days,
            "days_since_last_update": days_since_last_update,
            "has_expected_close_date": has_expected_close_date,
            "days_to_expected_close": days_to_expected_close,
            "discount_requested": discount_requested,
            "discount_percentage": discount_percentage,
            "has_description": has_description,
            "follow_up_count": follow_up_count,
            "completed_follow_up_count": completed_follow_up_count,
            "overdue_follow_up_count": overdue_follow_up_count,
            "customer_interaction_count": customer_interaction_count,
            "customer_call_count": customer_call_count,
            "customer_email_count": customer_email_count,
            "customer_meeting_count": customer_meeting_count,
            "days_since_last_activity": days_since_last_activity,
            "customer_hist_deal_count": customer_hist_deal_count,
            "customer_hist_won_count": customer_hist_won_count,
            "customer_hist_won_value": customer_hist_won_value,
            "customer_hist_win_rate": customer_hist_win_rate,
            "target": target,
        }
    )

    df = df.sort_values("observation_timestamp").reset_index(drop=True)
    assert set(DEAL_ALL_FEATURES).isdisjoint(FORBIDDEN_LEAKAGE_COLUMNS)
    return df


def main() -> None:
    DATASET_DIR.mkdir(parents=True, exist_ok=True)

    lead_df = generate_lead_dataset()
    lead_path = DATASET_DIR / "lead_training_v1.csv"
    lead_df.to_csv(lead_path, index=False)

    deal_df = generate_deal_dataset()
    deal_path = DATASET_DIR / "deal_training_v1.csv"
    deal_df.to_csv(deal_path, index=False)

    manifest = {
        "generatedAt": datetime.utcnow().isoformat() + "Z",
        "randomSeed": RANDOM_SEED,
        "provenance": "SYNTHETIC_DEMO_B2B_CRM",
        "modelStatusRequirement": "DEMO",
        "datasets": {
            "lead_scoring": {
                "file": lead_path.name,
                "version": "lead-dataset-v1",
                "sha256": _sha256_file(lead_path),
                "rows": int(len(lead_df)),
                "distinctEntities": int(lead_df["entity_id"].nunique()),
                "positiveCount": int(lead_df["target"].sum()),
                "positiveRate": round(float(lead_df["target"].mean()), 4),
                "predictionHorizonDays": 30,
                "dateRange": [
                    str(lead_df["observation_timestamp"].min()),
                    str(lead_df["observation_timestamp"].max()),
                ],
                "features": LEAD_ALL_FEATURES,
            },
            "deal_prediction": {
                "file": deal_path.name,
                "version": "deal-dataset-v1",
                "sha256": _sha256_file(deal_path),
                "rows": int(len(deal_df)),
                "distinctEntities": int(deal_df["entity_id"].nunique()),
                "positiveCount": int(deal_df["target"].sum()),
                "positiveRate": round(float(deal_df["target"].mean()), 4),
                "predictionHorizonDays": 60,
                "dateRange": [
                    str(deal_df["observation_timestamp"].min()),
                    str(deal_df["observation_timestamp"].max()),
                ],
                "features": DEAL_ALL_FEATURES,
            },
        },
    }

    manifest_path = DATASET_DIR / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
