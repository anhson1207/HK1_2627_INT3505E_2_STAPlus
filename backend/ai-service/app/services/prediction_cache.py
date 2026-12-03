"""Local SQLite + in-memory prediction cache owned exclusively by AI Service."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class PredictionCache:
    """Stores model predictions keyed by (entity_type, entity_id, model_version, feature_hash)."""

    def __init__(self, db_path: Path, ttl_seconds: int = 300) -> None:
        self._db_path = db_path
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self._db_path), timeout=5.0)

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ai_predictions (
                    entity_type TEXT NOT NULL,
                    entity_id INTEGER NOT NULL,
                    model_version TEXT NOT NULL,
                    feature_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    predicted_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    PRIMARY KEY (entity_type, entity_id, model_version)
                )
                """
            )
            conn.commit()

    def get(
        self,
        entity_type: str,
        entity_id: int,
        model_version: str,
        feature_hash: str,
    ) -> dict[str, Any] | None:
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT feature_hash, payload_json, expires_at
                FROM ai_predictions
                WHERE entity_type = ? AND entity_id = ? AND model_version = ?
                """,
                (entity_type, entity_id, model_version),
            ).fetchone()
        if not row:
            self._misses += 1
            return None
        stored_hash, payload_json, expires_at = row
        if stored_hash != feature_hash or now > float(expires_at):
            self._misses += 1
            return None
        self._hits += 1
        data = json.loads(payload_json)
        data["cached"] = True
        return data

    def get_latest_by_entity(
        self,
        entity_type: str,
        entity_id: int,
        model_version: str,
    ) -> dict[str, Any] | None:
        now = time.time()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload_json, expires_at
                FROM ai_predictions
                WHERE entity_type = ? AND entity_id = ? AND model_version = ?
                """,
                (entity_type, entity_id, model_version),
            ).fetchone()
        if not row:
            return None
        payload_json, expires_at = row
        if now > float(expires_at):
            return None
        data = json.loads(payload_json)
        data["cached"] = True
        return data

    def set(
        self,
        entity_type: str,
        entity_id: int,
        model_version: str,
        feature_hash: str,
        payload: dict[str, Any],
    ) -> None:
        now = time.time()
        expires_at = now + self._ttl
        to_store = {**payload, "cached": False}
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO ai_predictions
                (entity_type, entity_id, model_version, feature_hash, payload_json, predicted_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entity_type,
                    entity_id,
                    model_version,
                    feature_hash,
                    json.dumps(to_store, ensure_ascii=False),
                    now,
                    expires_at,
                ),
            )
            conn.commit()

    def stats(self) -> dict[str, Any]:
        total = self._hits + self._misses
        return {
            "hits": self._hits,
            "misses": self._misses,
            "hitRate": round(self._hits / total, 4) if total > 0 else 0.0,
            "ttlSeconds": self._ttl,
        }
