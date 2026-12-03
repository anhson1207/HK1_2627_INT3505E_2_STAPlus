#!/usr/bin/env python3
"""
STAPlus CRM — Versioned, Idempotent, Resumable Demo Data Seeder (v1.0.0)

Imports the authoritative demo dataset (scripts/demo-data/demo_data.json) into
crm_db, sales_db, and chat_db with strict safety guarantees:
  - Manages seed version & dataset SHA-256 in crm_db (demo_seed_runs, demo_seed_refs)
  - Tracks every demo record by stable logical ref (LEAD-001, CUS-001, DEAL-001, ...)
  - Checks each entity group independently and backfills ONLY missing demo records
  - Reconciles pre-existing demo rows by stable natural keys (zero duplicates)
  - NEVER deletes, truncates, or overwrites non-demo business data or user accounts
  - Commits per-group DB transactions and checkpoints refs immediately (crash-resumable)
  - Marks demo_seed_runs.status = 'COMPLETED' ONLY after all groups verify cleanly

Target demo dataset (Công ty Thương mại CRM):
  - 1 ADMIN, 10 SALES, 10 SUPPORT (created by auth-service DemoAccountSeeder)
  - 200 Leads, 100 Customers, 300 Customer Activities
  - 80 Deals, 100 Tickets, 60 Follow-up Reminders, 100 Notifications
  - 30 DIRECT conversations, 5 GROUP conversations, 500 Messages

Usage:
  python3 scripts/demo-data/import_demo_data.py --dry-run
  CRM_DEMO_MODE=true python3 scripts/demo-data/import_demo_data.py --skip-backup
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_PATH = SCRIPT_DIR / "demo_data.json"
DEFAULT_STATE_PATH = SCRIPT_DIR / ".demo_ref_map.json"
DEFAULT_BACKUP_ROOT = SCRIPT_DIR / ".backups"
DEFAULT_SEED_VERSION = "demo-v1.0.0"

DEAL_STAGE_MAP = {
    "OPEN": "NEW",
    "NEW": "NEW",
    "QUALIFIED": "QUALIFIED",
    "PROPOSAL": "PROPOSAL",
    "NEGOTIATION": "NEGOTIATION",
    "WON": "WON",
    "LOST": "LOST",
}

DEAL_PROBABILITY_BY_STAGE = {
    "NEW": 10,
    "QUALIFIED": 30,
    "PROPOSAL": 50,
    "NEGOTIATION": 75,
    "WON": 100,
    "LOST": 0,
}

NOTIFICATION_TYPE_MAP = {
    "DEAL_WON": "DEAL",
    "TICKET_ASSIGNED": "TICKET",
    "TICKET_UPDATED": "TICKET",
    "FOLLOW_UP": "FOLLOW_UP",
    "LEAD_ASSIGNED": "SYSTEM",
}

ACTIVITY_TITLE_PREFIX = {
    "CALL": "Cuộc gọi trao đổi",
    "EMAIL": "Email chăm sóc",
    "NOTE": "Ghi chú chăm sóc",
    "MEETING": "Cuộc họp khách hàng",
}

ENTITY_GROUPS = [
    ("leads", "crm_db", "leads"),
    ("customers", "crm_db", "customers"),
    ("customerActivities", "crm_db", "customer_activities"),
    ("deals", "sales_db", "deals"),
    ("tickets", "sales_db", "tickets"),
    ("followUps", "sales_db", "follow_up_reminders"),
    ("notifications", "sales_db", "notifications"),
    ("conversations", "chat_db", "chat_conversations"),
    ("messages", "chat_db", "chat_messages"),
]

METADATA_DDL = """
CREATE TABLE IF NOT EXISTS demo_seed_runs (
    seed_version   VARCHAR(64) PRIMARY KEY,
    dataset_sha256 VARCHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at   TIMESTAMPTZ,
    last_error     TEXT,
    group_summary  JSONB
);

CREATE TABLE IF NOT EXISTS demo_seed_refs (
    seed_version   VARCHAR(64) NOT NULL,
    entity_group   VARCHAR(40) NOT NULL,
    demo_ref       VARCHAR(80) NOT NULL,
    db_name        VARCHAR(40) NOT NULL,
    table_name     VARCHAR(64) NOT NULL,
    record_id      BIGINT      NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (seed_version, entity_group, demo_ref)
);

CREATE INDEX IF NOT EXISTS idx_demo_seed_refs_group
    ON demo_seed_refs (seed_version, entity_group);
"""


def sql_str(val: Any) -> str:
    if val is None:
        return "NULL"
    s = str(val).replace("'", "''")
    return f"'{s}'"


def sql_num(val: Any) -> str:
    if val is None:
        return "NULL"
    return str(val)


def sql_bool(val: bool) -> str:
    return "TRUE" if val else "FALSE"


def parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts)


def shift_ts(ts: str | None, delta: timedelta) -> datetime | None:
    dt = parse_iso(ts)
    if dt is None:
        return None
    return dt + delta


def fmt_local_ts(dt: datetime | None) -> str:
    if dt is None:
        return "NULL"
    tz = timezone(timedelta(hours=7))
    local_dt = dt.astimezone(tz).replace(tzinfo=None)
    return f"'{local_dt.isoformat(sep=' ')}'"


def fmt_timestamptz(dt: datetime | None) -> str:
    if dt is None:
        return "NULL"
    return f"'{dt.isoformat()}'"


def fmt_date_str(dt: datetime | None) -> str:
    if dt is None:
        return "NULL"
    tz = timezone(timedelta(hours=7))
    return f"'{dt.astimezone(tz).strftime('%Y-%m-%d')}'"


def fmt_due_iso(dt: datetime | None) -> str:
    if dt is None:
        return "NULL"
    tz = timezone(timedelta(hours=7))
    return f"'{dt.astimezone(tz).replace(tzinfo=None).strftime('%Y-%m-%dT%H:%M:%S')}'"


class DbClient:
    def __init__(self, host: str, port: str, user: str, password: str | None):
        self.host = host
        self.port = str(port)
        self.user = user
        self.env = os.environ.copy()
        if password:
            self.env["PGPASSWORD"] = password

    def query(self, db: str, sql: str) -> list[str]:
        res = subprocess.run(
            [
                "psql", "-h", self.host, "-p", self.port, "-U", self.user, "-d", db,
                "-v", "ON_ERROR_STOP=1", "-t", "-A", "-F", "\x1f", "-c", sql,
            ],
            capture_output=True, text=True, env=self.env,
        )
        if res.returncode != 0:
            raise RuntimeError(f"psql query failed on {db}: {res.stderr.strip()}")
        out = res.stdout.strip()
        return out.splitlines() if out else []

    def exec_tx(self, db: str, sql: str) -> list[str]:
        wrapped = f"BEGIN;\n{sql}\nCOMMIT;\n"
        res = subprocess.run(
            [
                "psql", "-h", self.host, "-p", self.port, "-U", self.user, "-d", db,
                "-v", "ON_ERROR_STOP=1", "-q", "-t", "-A",
            ],
            input=wrapped, capture_output=True, text=True, env=self.env,
        )
        if res.returncode != 0:
            raise RuntimeError(f"psql transaction failed on {db}:\n{res.stderr.strip()}")
        return [line.strip() for line in res.stdout.splitlines() if line.strip().isdigit()]

    def backup(self, dbs: list[str], backup_dir: Path) -> None:
        backup_dir.mkdir(parents=True, exist_ok=True)
        for db in dbs:
            target = backup_dir / f"{db}.sql"
            res = subprocess.run(
                ["pg_dump", "-h", self.host, "-p", self.port, "-U", self.user, "-d", db, "-f", str(target)],
                capture_output=True, text=True, env=self.env,
            )
            if res.returncode != 0:
                raise RuntimeError(f"pg_dump failed for {db}: {res.stderr.strip()}")


def make_empty_state() -> dict[str, dict[str, int]]:
    state: dict[str, dict[str, int]] = {"organizations": {}, "users": {}}
    for sec, _, _ in ENTITY_GROUPS:
        state[sec] = {}
    return state


def load_file_state(path: Path | None) -> dict[str, dict[str, int]]:
    state = make_empty_state()
    if path and path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            for k, v in loaded.items():
                if k in state and isinstance(v, dict):
                    state[k].update({str(rk): int(rv) for rk, rv in v.items()})
        except Exception:
            pass
    return state


def save_file_state(path: Path | None, state: dict[str, dict[str, int]]) -> None:
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        # Read-only container filesystem is fine because PostgreSQL demo_seed_refs is the primary store
        pass


def persist_refs_db(
    db: DbClient,
    crm_db: str,
    seed_version: str,
    entity_group: str,
    db_name: str,
    table_name: str,
    pairs: list[tuple[str, int]],
) -> None:
    if not pairs:
        return
    values = ",\n".join(
        f"({sql_str(seed_version)}, {sql_str(entity_group)}, {sql_str(ref)}, "
        f"{sql_str(db_name)}, {sql_str(table_name)}, {rid}, NOW())"
        for ref, rid in pairs
    )
    sql = (
        "INSERT INTO demo_seed_refs (seed_version, entity_group, demo_ref, db_name, table_name, record_id, created_at)\n"
        f"VALUES\n{values}\n"
        "ON CONFLICT (seed_version, entity_group, demo_ref) "
        "DO UPDATE SET record_id = EXCLUDED.record_id, db_name = EXCLUDED.db_name, table_name = EXCLUDED.table_name;"
    )
    db.exec_tx(crm_db, sql)


def delete_stale_refs_db(
    db: DbClient,
    crm_db: str,
    seed_version: str,
    entity_group: str,
    stale_refs: list[str],
) -> None:
    if not stale_refs:
        return
    in_list = ", ".join(sql_str(r) for r in stale_refs)
    db.exec_tx(
        crm_db,
        f"DELETE FROM demo_seed_refs WHERE seed_version = {sql_str(seed_version)} "
        f"AND entity_group = {sql_str(entity_group)} AND demo_ref IN ({in_list});",
    )


def update_seed_run(
    db: DbClient,
    crm_db: str,
    seed_version: str,
    dataset_sha256: str,
    status: str,
    summary: dict[str, Any] | None = None,
    last_error: str | None = None,
) -> None:
    completed_expr = "NOW()" if status == "COMPLETED" else "NULL"
    summary_sql = f"{sql_str(json.dumps(summary, ensure_ascii=False))}::jsonb" if summary is not None else "NULL"
    sql = (
        "INSERT INTO demo_seed_runs (seed_version, dataset_sha256, status, started_at, updated_at, completed_at, last_error, group_summary)\n"
        f"VALUES ({sql_str(seed_version)}, {sql_str(dataset_sha256)}, {sql_str(status)}, NOW(), NOW(), {completed_expr}, {sql_str(last_error)}, {summary_sql})\n"
        "ON CONFLICT (seed_version) DO UPDATE SET\n"
        "  dataset_sha256 = EXCLUDED.dataset_sha256,\n"
        "  status = EXCLUDED.status,\n"
        "  updated_at = NOW(),\n"
        f"  completed_at = {completed_expr},\n"
        "  last_error = EXCLUDED.last_error,\n"
        "  group_summary = COALESCE(EXCLUDED.group_summary, demo_seed_runs.group_summary);"
    )
    db.exec_tx(crm_db, sql)


def build_activity_title(item: dict[str, Any]) -> str:
    act_type = item["type"]
    prefix = ACTIVITY_TITLE_PREFIX.get(act_type, "Hoạt động chăm sóc")
    short_content = item["content"].split(".")[0][:120]
    return f"{prefix}: {short_content}"[:250]


def main() -> None:
    parser = argparse.ArgumentParser(description="STAPlus CRM versioned, idempotent, resumable demo seeder")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--state", type=Path, default=None, help="Optional secondary JSON ref cache path")
    parser.add_argument("--seed-version", default=os.environ.get("DEMO_SEED_VERSION", DEFAULT_SEED_VERSION))
    parser.add_argument("--dry-run", action="store_true", help="Audit only; do not write to any database")
    parser.add_argument("--demo-env", action="store_true", help="Explicitly allow demo writes (or set CRM_DEMO_MODE=true)")
    parser.add_argument("--skip-backup", action="store_true", help="Skip pg_dump backup")
    parser.add_argument("--preserve-timestamps", action="store_true", help="Keep exact JSON timestamps without date shift")
    parser.add_argument("--pg-host", default=os.environ.get("DB_HOST", os.environ.get("PGHOST", "localhost")))
    parser.add_argument("--pg-port", default=os.environ.get("DB_PORT", os.environ.get("PGPORT", "5432")))
    parser.add_argument("--pg-user", default=os.environ.get("DB_USERNAME", os.environ.get("POSTGRES_USER", "postgres")))
    parser.add_argument("--crm-db", default=os.environ.get("CRM_DB_NAME", "crm_db"))
    parser.add_argument("--sales-db", default=os.environ.get("SALES_DB_NAME", "sales_db"))
    parser.add_argument("--chat-db", default=os.environ.get("CHAT_DB_NAME", "chat_db"))
    parser.add_argument(
        "--simulate-interrupt-after",
        default=None,
        choices=[g[0] for g in ENTITY_GROUPS],
        help="Testing hook: exit with code 99 right after committing the specified entity group",
    )
    args = parser.parse_args()

    is_demo_mode = args.demo_env or os.environ.get("CRM_DEMO_MODE", "").lower() == "true"
    if not args.dry_run and not is_demo_mode:
        print("[BLOCKED] Live import requires CRM_DEMO_MODE=true or --demo-env. Use --dry-run to inspect first.", file=sys.stderr)
        sys.exit(2)

    raw_bytes = args.data.read_bytes()
    dataset_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    data = json.loads(raw_bytes.decode("utf-8"))
    db_password = os.environ.get("DB_PASSWORD") or os.environ.get("POSTGRES_PASSWORD")
    db = DbClient(args.pg_host, args.pg_port, args.pg_user, db_password)

    db_map = {"crm_db": args.crm_db, "sales_db": args.sales_db, "chat_db": args.chat_db}
    table_db_map = [(sec, db_map[db_key], tbl) for sec, db_key, tbl in ENTITY_GROUPS]

    # Compute timestamp delta
    ref_time = parse_iso(data["metadata"]["referenceTime"])
    assert ref_time is not None
    if args.preserve_timestamps:
        delta = timedelta(0)
    else:
        now_tz = datetime.now(ref_time.tzinfo)
        delta = timedelta(days=(now_tz.date() - ref_time.date()).days)

    print("====================================================================")
    print(f"STAPlus CRM Demo Seeder ({'DRY-RUN' if args.dry_run else 'LIVE'})")
    print(f"Seed Version : {args.seed_version} (sha256={dataset_sha256[:12]})")
    print(f"Dataset      : {args.data} (shiftDays={delta.days})")
    print(f"Targets      : {args.crm_db}, {args.sales_db}, {args.chat_db} @ {args.pg_host}:{args.pg_port}")
    print("====================================================================")

    # Validate logical referential integrity in JSON
    user_refs = {u["ref"] for u in data["users"]}
    lead_refs = {l["ref"] for l in data["leads"]}
    cust_refs = {c["ref"] for c in data["customers"]}
    deal_refs = {d["ref"] for d in data["deals"]}
    conv_refs = {c["ref"] for c in data["conversations"]}
    msg_refs = {m["ref"] for m in data["messages"]}

    missing_rels: list[str] = []
    for l in data["leads"]:
        if l["assignedUserRef"] not in user_refs:
            missing_rels.append(f"lead {l['ref']} -> user {l['assignedUserRef']}")
    for c in data["customers"]:
        if c["leadRef"] not in lead_refs or c["assignedUserRef"] not in user_refs:
            missing_rels.append(f"customer {c['ref']} missing ref")
    for a in data["customerActivities"]:
        if a["customerRef"] not in cust_refs or a["authorRef"] not in user_refs:
            missing_rels.append(f"activity {a['ref']} missing ref")
    for d in data["deals"]:
        if d["customerRef"] not in cust_refs or d["salesRef"] not in user_refs:
            missing_rels.append(f"deal {d['ref']} missing ref")
    for t in data["tickets"]:
        if t["customerRef"] not in cust_refs or t["supportRef"] not in user_refs or t["dealRef"] not in deal_refs:
            missing_rels.append(f"ticket {t['ref']} missing ref")
    for f in data["followUps"]:
        target_pool = {"LEAD": lead_refs, "CUSTOMER": cust_refs, "DEAL": deal_refs}.get(f["targetType"], set())
        if f["targetRef"] not in target_pool or f["assignedUserRef"] not in user_refs:
            missing_rels.append(f"followUp {f['ref']} missing ref")
    for n in data["notifications"]:
        if n["userRef"] not in user_refs:
            missing_rels.append(f"notification {n['ref']} missing userRef")
    for c in data["conversations"]:
        if c["creatorRef"] not in user_refs:
            missing_rels.append(f"conversation {c['ref']} missing creatorRef")
        for p in c["participants"]:
            if p["userRef"] not in user_refs:
                missing_rels.append(f"conversation {c['ref']} missing participant {p['userRef']}")
            if p.get("readThroughMessageRef") and p["readThroughMessageRef"] not in msg_refs:
                missing_rels.append(f"conversation {c['ref']} missing readThrough {p['readThroughMessageRef']}")
    for m in data["messages"]:
        if m["conversationRef"] not in conv_refs or m["senderRef"] not in user_refs:
            missing_rels.append(f"message {m['ref']} missing ref")

    # Audit Organization & 21 Demo Users in crm_db (strictly read-only; NEVER modify or recreate accounts!)
    conflicts: list[str] = []
    existing_orgs = db.query(args.crm_db, "SELECT id, name FROM organizations ORDER BY id;")
    target_org = data["organizations"][0]
    resolved_org_id: int | None = None
    if existing_orgs:
        for row in existing_orgs:
            oid_s, oname = row.split("\x1f", 1)
            if oname == target_org["name"]:
                resolved_org_id = int(oid_s)
                break
        if resolved_org_id is None:
            oid_s, oname = existing_orgs[0].split("\x1f", 1)
            conflicts.append(f"Organization conflict: DB has '{oname}', dataset expects '{target_org['name']}'")
    else:
        conflicts.append("Organization missing in crm_db: start auth-service with APP_DEMO_SEED_ENABLED=true first.")

    existing_users_rows = db.query(
        args.crm_db,
        "SELECT id, lower(email), COALESCE(role,''), status, username, COALESCE(full_name,'') FROM users;",
    )
    db_users_by_email: dict[str, dict[str, Any]] = {}
    for row in existing_users_rows:
        uid_s, email_l, role, status, username, full_name = row.split("\x1f", 5)
        db_users_by_email[email_l] = {
            "id": int(uid_s),
            "email": email_l,
            "role": role,
            "status": status,
            "username": username,
            "full_name": full_name,
        }

    resolved_users: dict[str, dict[str, Any]] = {}
    missing_users: list[str] = []
    for u in data["users"]:
        em = u["email"].lower()
        if em in db_users_by_email:
            found = db_users_by_email[em]
            if found["role"] != u["role"]:
                conflicts.append(f"User role conflict for {em}: DB={found['role']}, dataset={u['role']}")
            elif found["status"] != u["status"]:
                conflicts.append(f"User status conflict for {em}: DB={found['status']}, dataset={u['status']}")
            else:
                resolved_users[u["ref"]] = found
        else:
            missing_users.append(f"{u['ref']} ({u['email']}, {u['role']})")

    if missing_users:
        conflicts.append(
            f"Missing {len(missing_users)} demo users in {args.crm_db} (e.g. {missing_users[0]}). "
            "Start auth-service with APP_DEMO_SEED_ENABLED=true first."
        )

    if missing_rels or conflicts:
        for m in missing_rels[:10]:
            print(f"  [MISSING REF] {m}", file=sys.stderr)
        for c in conflicts:
            print(f"  [CONFLICT] {c}", file=sys.stderr)
        print("[ABORTED] Pre-flight validation failed.", file=sys.stderr)
        sys.exit(1)

    # Ensure metadata tables exist (when live; in dry-run check if they exist first)
    meta_tables_exist = bool(
        db.query(args.crm_db, "SELECT to_regclass('public.demo_seed_refs')::text;")
        and db.query(args.crm_db, "SELECT to_regclass('public.demo_seed_refs')::text;")[0] != ""
    )
    if not args.dry_run:
        db.exec_tx(args.crm_db, METADATA_DDL)
        meta_tables_exist = True

    # Load state from optional file + authoritative PostgreSQL demo_seed_refs
    state = load_file_state(args.state)
    if meta_tables_exist:
        rows = db.query(
            args.crm_db,
            f"SELECT entity_group, demo_ref, record_id FROM demo_seed_refs "
            f"WHERE seed_version = {sql_str(args.seed_version)};",
        )
        for row in rows:
            eg, ref, rid = row.split("\x1f", 2)
            if eg in state:
                state[eg][ref] = int(rid)

    state["organizations"][target_org["ref"]] = resolved_org_id  # type: ignore[assignment]
    for uref, uinfo in resolved_users.items():
        state["users"][uref] = uinfo["id"]

    # Prune stale mappings whose record_id no longer exists in the real target DB
    existing_ids_by_group: dict[str, set[int]] = {}
    pruned_by_group: dict[str, list[str]] = {}
    for sec, db_name, tbl in table_db_map:
        ids = {int(x) for x in db.query(db_name, f"SELECT id FROM {tbl};")}
        existing_ids_by_group[sec] = ids
        stale = [ref for ref, rid in state[sec].items() if rid not in ids]
        pruned_by_group[sec] = stale
        for ref in stale:
            del state[sec][ref]
        if stale and not args.dry_run:
            delete_stale_refs_db(db, args.crm_db, args.seed_version, sec, stale)

    # Pre-load natural-key lookup indexes for safe reconciliation (zero duplicates, zero overwrite of non-demo rows)
    leads_by_email: dict[str, int] = {}
    for row in db.query(args.crm_db, "SELECT id, lower(COALESCE(email,'')) FROM leads WHERE email IS NOT NULL;"):
        rid, em = row.split("\x1f", 1)
        leads_by_email.setdefault(em, int(rid))

    customers_by_email: dict[str, int] = {}
    for row in db.query(args.crm_db, "SELECT id, lower(COALESCE(email,'')) FROM customers WHERE email IS NOT NULL;"):
        rid, em = row.split("\x1f", 1)
        customers_by_email.setdefault(em, int(rid))

    activities_by_key: dict[tuple[int, str, str, str], list[int]] = defaultdict(list)
    for row in db.query(
        args.crm_db,
        "SELECT id, customer_id, COALESCE(type,''), COALESCE(title,''), COALESCE(created_by,'') FROM customer_activities ORDER BY id;",
    ):
        rid, cid, typ, title, cby = row.split("\x1f", 4)
        activities_by_key[(int(cid), typ, title, cby)].append(int(rid))

    deals_by_key: dict[tuple[int, int, str], int] = {}
    for row in db.query(args.sales_db, "SELECT id, COALESCE(sales_id,0), COALESCE(customer_id,0), COALESCE(deal_name,'') FROM deals ORDER BY id;"):
        rid, sid, cid, dname = row.split("\x1f", 3)
        deals_by_key.setdefault((int(sid), int(cid), dname), int(rid))

    tickets_by_key: dict[tuple[int, int, str], int] = {}
    for row in db.query(args.sales_db, "SELECT id, COALESCE(sales_id,0), COALESCE(support_id,0), COALESCE(subject,'') FROM tickets ORDER BY id;"):
        rid, cid, spid, subj = row.split("\x1f", 3)
        tickets_by_key.setdefault((int(cid), int(spid), subj), int(rid))

    followups_by_key: dict[tuple[int, str, int, str], int] = {}
    for row in db.query(
        args.sales_db,
        "SELECT id, COALESCE(user_id,0), COALESCE(entity_type,''), COALESCE(entity_id,0), COALESCE(title,'') FROM follow_up_reminders ORDER BY id;",
    ):
        rid, uid, etype, eid, title = row.split("\x1f", 4)
        followups_by_key.setdefault((int(uid), etype, int(eid), title), int(rid))

    notifications_by_key: dict[tuple[int, str, str], list[int]] = defaultdict(list)
    for row in db.query(
        args.sales_db,
        "SELECT id, COALESCE(user_id,0), COALESCE(title,''), COALESCE(message,'') FROM notifications ORDER BY id;",
    ):
        rid, uid, title, msg = row.split("\x1f", 3)
        notifications_by_key[(int(uid), title, msg)].append(int(rid))

    direct_convs_by_key: dict[str, int] = {}
    group_convs_by_key: dict[tuple[str, int], int] = {}
    for row in db.query(
        args.chat_db,
        "SELECT id, type, COALESCE(direct_key,''), COALESCE(name,''), COALESCE(creator_id,0) FROM chat_conversations ORDER BY id;",
    ):
        rid, ctype, dkey, cname, crid = row.split("\x1f", 4)
        if ctype == "DIRECT" and dkey:
            direct_convs_by_key.setdefault(dkey, int(rid))
        elif ctype == "GROUP" and cname:
            group_convs_by_key.setdefault((cname, int(crid)), int(rid))

    messages_by_key: dict[tuple[int, str], int] = {}
    for row in db.query(
        args.chat_db,
        "SELECT id, conversation_id, COALESCE(client_message_id,'') FROM chat_messages WHERE client_message_id IS NOT NULL;",
    ):
        rid, cid, cmid = row.split("\x1f", 2)
        if cmid:
            messages_by_key.setdefault((int(cid), cmid), int(rid))

    print("\n--- Pre-flight Audit ---")
    print(f"Organization : REUSE id={resolved_org_id} ({target_org['name']})")
    print(f"Users        : {len(resolved_users)}/{len(data['users'])} verified (zero accounts recreated)")
    for sec, _, _ in table_db_map:
        total = len(data[sec])
        mapped = len(state[sec])
        pruned = len(pruned_by_group[sec])
        print(f"  {sec:20s}: expected={total:4d} | tracked_live={mapped:4d} | pruned_missing={pruned:4d} | pending_check={total - mapped:4d}")

    if args.dry_run:
        print("\n[DRY-RUN COMPLETE] Zero database changes were made.")
        return

    if not args.skip_backup:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = DEFAULT_BACKUP_ROOT / stamp
        print(f"\n--- Backing up databases to {backup_dir} ---")
        db.backup([args.crm_db, args.sales_db, args.chat_db], backup_dir)
        print("[OK] Backup completed.")

    # Mark run IN_PROGRESS — will NOT be marked COMPLETED until all groups succeed & verify
    update_seed_run(db, args.crm_db, args.seed_version, dataset_sha256, "IN_PROGRESS", summary=None, last_error=None)

    stats: dict[str, dict[str, int]] = {
        sec: {"created": 0, "reconciled": 0, "skipped": 0, "failed": 0, "expected": len(data[sec])}
        for sec, _, _ in table_db_map
    }
    lead_by_ref = {x["ref"]: x for x in data["leads"]}
    cust_by_ref = {x["ref"]: x for x in data["customers"]}
    deal_by_ref = {x["ref"]: x for x in data["deals"]}

    def maybe_interrupt(group_name: str) -> None:
        if args.simulate_interrupt_after == group_name:
            err_msg = f"Simulated interruption right after entity group '{group_name}'"
            update_seed_run(db, args.crm_db, args.seed_version, dataset_sha256, "IN_PROGRESS", summary=stats, last_error=err_msg)
            print(f"\n[INTERRUPTED] {err_msg} (status remains IN_PROGRESS; safe to resume)", file=sys.stderr)
            sys.exit(99)

    try:
        # ---------------------------------------------------------------------
        # 1. Leads (crm_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["leads"]:
            ref = item["ref"]
            if ref in state["leads"]:
                stats["leads"]["skipped"] += 1
                continue
            em = (item.get("email") or "").lower()
            if em and em in leads_by_email:
                rid = leads_by_email[em]
                state["leads"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["leads"]["reconciled"] += 1
                continue
            assigned_id = state["users"][item["assignedUserRef"]]
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            updated = fmt_local_ts(shift_ts(item["updatedAt"], delta))
            sql_lines.append(
                f"INSERT INTO leads (full_name, email, phone, company, source, status, assigned_user_id, notes, created_at, updated_at) "
                f"VALUES ({sql_str(item['fullName'])}, {sql_str(item['email'])}, {sql_str(item['phone'])}, "
                f"{sql_str(item['company'])}, {sql_str(item['source'])}, {sql_str(item['status'])}, "
                f"{assigned_id}, {sql_str(item['notes'])}, {created}, {updated}) RETURNING id;"
            )
            pending_refs.append((ref, em))

        created_pairs: list[tuple[str, int]] = []
        if sql_lines:
            ids = db.exec_tx(args.crm_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, em), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["leads"][ref] = rid
                if em:
                    leads_by_email[em] = rid
                created_pairs.append((ref, rid))
                stats["leads"]["created"] += 1
        persist_refs_db(db, args.crm_db, args.seed_version, "leads", args.crm_db, "leads", reconciled_pairs + created_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("leads")

        # ---------------------------------------------------------------------
        # 2. Customers (crm_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["customers"]:
            ref = item["ref"]
            if ref in state["customers"]:
                stats["customers"]["skipped"] += 1
                continue
            em = (item.get("email") or "").lower()
            if em and em in customers_by_email:
                rid = customers_by_email[em]
                state["customers"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["customers"]["reconciled"] += 1
                continue
            assigned_id = state["users"][item["assignedUserRef"]]
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            updated = fmt_local_ts(shift_ts(item["updatedAt"], delta))
            sql_lines.append(
                f"INSERT INTO customers (full_name, email, phone, company, status, assigned_user_id, notes, created_at, updated_at) "
                f"VALUES ({sql_str(item['fullName'])}, {sql_str(item['email'])}, {sql_str(item['phone'])}, "
                f"{sql_str(item['company'])}, {sql_str(item['status'])}, {assigned_id}, "
                f"{sql_str(item['notes'])}, {created}, {updated}) RETURNING id;"
            )
            pending_refs.append((ref, em))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.crm_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, em), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["customers"][ref] = rid
                if em:
                    customers_by_email[em] = rid
                created_pairs.append((ref, rid))
                stats["customers"]["created"] += 1
        persist_refs_db(db, args.crm_db, args.seed_version, "customers", args.crm_db, "customers", reconciled_pairs + created_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("customers")

        # ---------------------------------------------------------------------
        # 3. Customer Activities (crm_db)
        # ---------------------------------------------------------------------
        used_activity_ids = set(state["customerActivities"].values())
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["customerActivities"]:
            ref = item["ref"]
            if ref in state["customerActivities"]:
                stats["customerActivities"]["skipped"] += 1
                continue
            cust_id = state["customers"][item["customerRef"]]
            author_name = resolved_users[item["authorRef"]]["full_name"]
            act_type = item["type"]
            title = build_activity_title(item)
            key = (cust_id, act_type, title, author_name)
            matched_id = next((cid for cid in activities_by_key.get(key, []) if cid not in used_activity_ids), None)
            if matched_id is not None:
                state["customerActivities"][ref] = matched_id
                used_activity_ids.add(matched_id)
                reconciled_pairs.append((ref, matched_id))
                stats["customerActivities"]["reconciled"] += 1
                continue
            occurred = fmt_local_ts(shift_ts(item["occurredAt"], delta))
            sql_lines.append(
                f"INSERT INTO customer_activities (customer_id, type, title, description, created_by, created_at) "
                f"VALUES ({cust_id}, {sql_str(act_type)}, {sql_str(title)}, {sql_str(item['content'])}, "
                f"{sql_str(author_name)}, {occurred}) RETURNING id;"
            )
            pending_refs.append((ref, key))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.crm_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, key), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["customerActivities"][ref] = rid
                used_activity_ids.add(rid)
                activities_by_key[key].append(rid)
                created_pairs.append((ref, rid))
                stats["customerActivities"]["created"] += 1
        persist_refs_db(
            db, args.crm_db, args.seed_version, "customerActivities",
            args.crm_db, "customer_activities", reconciled_pairs + created_pairs,
        )
        save_file_state(args.state, state)
        maybe_interrupt("customerActivities")

        # ---------------------------------------------------------------------
        # 4. Deals (sales_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["deals"]:
            ref = item["ref"]
            if ref in state["deals"]:
                stats["deals"]["skipped"] += 1
                continue
            sales_id = state["users"][item["salesRef"]]
            owner_name = resolved_users[item["salesRef"]]["full_name"]
            cust_id = state["customers"][item["customerRef"]]
            dkey = (sales_id, cust_id, item["dealName"])
            if dkey in deals_by_key:
                rid = deals_by_key[dkey]
                state["deals"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["deals"]["reconciled"] += 1
                continue
            stage = DEAL_STAGE_MAP[item["stage"]]
            prob = DEAL_PROBABILITY_BY_STAGE[stage]
            exp_close = fmt_date_str(shift_ts(item.get("expectedCloseAt"), delta))
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            updated_raw = item.get("closedAt") or item.get("updatedAt") or item["createdAt"]
            updated = fmt_local_ts(shift_ts(updated_raw, delta))
            sql_lines.append(
                f"INSERT INTO deals (sales_id, customer_id, deal_name, owner, amount, stage, probability, "
                f"expected_closing_date, description, discount_percent, approval_status, created_at, updated_at) "
                f"VALUES ({sales_id}, {cust_id}, {sql_str(item['dealName'])}, {sql_str(owner_name)}, "
                f"{sql_num(item['amount'])}, {sql_str(stage)}, {prob}, {exp_close}, {sql_str(item['notes'])}, "
                f"0.0, 'NOT_REQUIRED', {created}, {updated}) RETURNING id;"
            )
            pending_refs.append((ref, dkey))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.sales_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, dkey), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["deals"][ref] = rid
                deals_by_key[dkey] = rid
                created_pairs.append((ref, rid))
                stats["deals"]["created"] += 1
        persist_refs_db(db, args.crm_db, args.seed_version, "deals", args.sales_db, "deals", reconciled_pairs + created_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("deals")

        # ---------------------------------------------------------------------
        # 5. Tickets (sales_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["tickets"]:
            ref = item["ref"]
            if ref in state["tickets"]:
                stats["tickets"]["skipped"] += 1
                continue
            cust_id = state["customers"][item["customerRef"]]
            support_id = state["users"][item["supportRef"]]
            subj = item["subject"][:255]
            tkey = (cust_id, support_id, subj)
            if tkey in tickets_by_key:
                rid = tickets_by_key[tkey]
                state["tickets"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["tickets"]["reconciled"] += 1
                continue
            assigned_name = resolved_users[item["supportRef"]]["full_name"]
            sla_due = fmt_local_ts(shift_ts(item.get("slaDueAt"), delta))
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            updated = fmt_local_ts(shift_ts(item.get("resolvedAt") or item.get("updatedAt") or item["createdAt"], delta))
            desc = item["description"][:255]
            sql_lines.append(
                f"INSERT INTO tickets (subject, description, priority, status, sales_id, support_id, assigned_to, sla_deadline, created_at, updated_at) "
                f"VALUES ({sql_str(subj)}, {sql_str(desc)}, {sql_str(item['priority'])}, "
                f"{sql_str(item['status'])}, {cust_id}, {support_id}, {sql_str(assigned_name)}, "
                f"{sla_due}, {created}, {updated}) RETURNING id;"
            )
            pending_refs.append((ref, tkey))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.sales_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, tkey), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["tickets"][ref] = rid
                tickets_by_key[tkey] = rid
                created_pairs.append((ref, rid))
                stats["tickets"]["created"] += 1
        persist_refs_db(db, args.crm_db, args.seed_version, "tickets", args.sales_db, "tickets", reconciled_pairs + created_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("tickets")

        # ---------------------------------------------------------------------
        # 6. Follow-up Reminders (sales_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["followUps"]:
            ref = item["ref"]
            if ref in state["followUps"]:
                stats["followUps"]["skipped"] += 1
                continue
            user_id = state["users"][item["assignedUserRef"]]
            owner_name = resolved_users[item["assignedUserRef"]]["full_name"]
            ttype = item["targetType"]
            tref = item["targetRef"]
            if ttype == "LEAD":
                entity_id = state["leads"][tref]
                entity_name = f"{lead_by_ref[tref]['fullName']} - {lead_by_ref[tref]['company']}"
            elif ttype == "CUSTOMER":
                entity_id = state["customers"][tref]
                entity_name = f"{cust_by_ref[tref]['fullName']} - {cust_by_ref[tref]['company']}"
            else:
                entity_id = state["deals"][tref]
                entity_name = deal_by_ref[tref]["dealName"]
            title = item["title"][:255]
            fkey = (user_id, ttype, entity_id, title)
            if fkey in followups_by_key:
                rid = followups_by_key[fkey]
                state["followUps"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["followUps"]["reconciled"] += 1
                continue
            due_str = fmt_due_iso(shift_ts(item["dueAt"], delta))
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            updated = fmt_local_ts(shift_ts(item.get("completedAt") or item["createdAt"], delta))
            sql_lines.append(
                f"INSERT INTO follow_up_reminders (user_id, title, description, due_at, status, entity_type, entity_id, entity_name, owner_name, created_at, updated_at) "
                f"VALUES ({user_id}, {sql_str(title)}, {sql_str(item['description'])}, {due_str}, "
                f"{sql_str(item['status'])}, {sql_str(ttype)}, {entity_id}, {sql_str(entity_name[:255])}, "
                f"{sql_str(owner_name)}, {created}, {updated}) RETURNING id;"
            )
            pending_refs.append((ref, fkey))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.sales_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, fkey), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["followUps"][ref] = rid
                followups_by_key[fkey] = rid
                created_pairs.append((ref, rid))
                stats["followUps"]["created"] += 1
        persist_refs_db(
            db, args.crm_db, args.seed_version, "followUps",
            args.sales_db, "follow_up_reminders", reconciled_pairs + created_pairs,
        )
        save_file_state(args.state, state)
        maybe_interrupt("followUps")

        # ---------------------------------------------------------------------
        # 7. Notifications (sales_db)
        # ---------------------------------------------------------------------
        used_notif_ids = set(state["notifications"].values())
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        for item in data["notifications"]:
            ref = item["ref"]
            if ref in state["notifications"]:
                stats["notifications"]["skipped"] += 1
                continue
            user_id = state["users"][item["userRef"]]
            title = item["title"][:255]
            message = item["message"][:255]
            nkey = (user_id, title, message)
            matched_id = next((nid for nid in notifications_by_key.get(nkey, []) if nid not in used_notif_ids), None)
            if matched_id is not None:
                state["notifications"][ref] = matched_id
                used_notif_ids.add(matched_id)
                reconciled_pairs.append((ref, matched_id))
                stats["notifications"]["reconciled"] += 1
                continue
            ntype = NOTIFICATION_TYPE_MAP[item["type"]]
            tref = item.get("targetRef", "")
            if tref.startswith("LEAD-") and tref in state["leads"]:
                target_url = f"/leads/{state['leads'][tref]}"
            elif tref.startswith("CUS-") and tref in state["customers"]:
                target_url = f"/customers/{state['customers'][tref]}"
            elif tref.startswith("DEAL-") and tref in state["deals"]:
                target_url = f"/deals/{state['deals'][tref]}"
            elif tref.startswith("TICKET-") and tref in state["tickets"]:
                target_url = f"/tickets/{state['tickets'][tref]}"
            elif tref.startswith("FOLLOW-"):
                target_url = "/reminders"
            else:
                target_url = "/dashboard"
            created = fmt_local_ts(shift_ts(item["createdAt"], delta))
            sql_lines.append(
                f"INSERT INTO notifications (user_id, title, message, type, target_url, is_read, created_at) "
                f"VALUES ({user_id}, {sql_str(title)}, {sql_str(message)}, "
                f"{sql_str(ntype)}, {sql_str(target_url)}, {sql_bool(bool(item['read']))}, {created}) RETURNING id;"
            )
            pending_refs.append((ref, nkey))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.sales_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, nkey), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["notifications"][ref] = rid
                used_notif_ids.add(rid)
                notifications_by_key[nkey].append(rid)
                created_pairs.append((ref, rid))
                stats["notifications"]["created"] += 1
        persist_refs_db(
            db, args.crm_db, args.seed_version, "notifications",
            args.sales_db, "notifications", reconciled_pairs + created_pairs,
        )
        save_file_state(args.state, state)
        maybe_interrupt("notifications")

        # ---------------------------------------------------------------------
        # 8. Chat Conversations & Participants (chat_db)
        # ---------------------------------------------------------------------
        conv_pairs: list[tuple[str, int]] = []
        for item in data["conversations"]:
            ref = item["ref"]
            if ref in state["conversations"]:
                stats["conversations"]["skipped"] += 1
                continue
            ctype = item["type"]
            creator_id = state["users"][item["creatorRef"]]
            created = fmt_timestamptz(shift_ts(item["createdAt"], delta))
            direct_key = None
            conv_id: int | None = None

            if ctype == "DIRECT":
                p_ids = sorted(state["users"][p["userRef"]] for p in item["participants"])
                direct_key = f"{p_ids[0]}_{p_ids[1]}"
                if direct_key in direct_convs_by_key:
                    conv_id = direct_convs_by_key[direct_key]
            else:
                gkey = (item.get("name") or "", creator_id)
                if gkey in group_convs_by_key:
                    conv_id = group_convs_by_key[gkey]

            if conv_id is not None:
                # Ensure all expected demo participants exist (idempotent ON CONFLICT DO NOTHING)
                part_lines = []
                for p in item["participants"]:
                    uinfo = resolved_users[p["userRef"]]
                    part_lines.append(
                        f"INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) "
                        f"VALUES ({conv_id}, {uinfo['id']}, {sql_str(uinfo['username'])}, {sql_str(uinfo['email'])}, "
                        f"{sql_str(p['role'])}, {sql_str(p['status'])}, {created}) "
                        f"ON CONFLICT (conversation_id, user_id) DO NOTHING;"
                    )
                if part_lines:
                    db.exec_tx(args.chat_db, "\n".join(part_lines))
                state["conversations"][ref] = conv_id
                conv_pairs.append((ref, conv_id))
                stats["conversations"]["reconciled"] += 1
                continue

            conv_sql = (
                f"INSERT INTO chat_conversations (type, direct_key, name, creator_id, last_message_at, created_at, updated_at) "
                f"VALUES ({sql_str(ctype)}, {sql_str(direct_key)}, {sql_str(item.get('name'))}, {creator_id}, {created}, {created}, {created}) RETURNING id;"
            )
            conv_id = int(db.exec_tx(args.chat_db, conv_sql)[0])
            if direct_key:
                direct_convs_by_key[direct_key] = conv_id
            elif ctype == "GROUP":
                group_convs_by_key[(item.get("name") or "", creator_id)] = conv_id

            part_lines = []
            for p in item["participants"]:
                uinfo = resolved_users[p["userRef"]]
                part_lines.append(
                    f"INSERT INTO chat_participants (conversation_id, user_id, username, email, role, status, joined_at) "
                    f"VALUES ({conv_id}, {uinfo['id']}, {sql_str(uinfo['username'])}, {sql_str(uinfo['email'])}, "
                    f"{sql_str(p['role'])}, {sql_str(p['status'])}, {created}) "
                    f"ON CONFLICT (conversation_id, user_id) DO NOTHING;"
                )
            db.exec_tx(args.chat_db, "\n".join(part_lines))
            state["conversations"][ref] = conv_id
            conv_pairs.append((ref, conv_id))
            stats["conversations"]["created"] += 1

        persist_refs_db(db, args.crm_db, args.seed_version, "conversations", args.chat_db, "chat_conversations", conv_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("conversations")

        # ---------------------------------------------------------------------
        # 9. Chat Messages (chat_db)
        # ---------------------------------------------------------------------
        sql_lines, pending_refs, reconciled_pairs = [], [], []
        msg_ts_by_ref: dict[str, datetime] = {}
        for item in data["messages"]:
            ref = item["ref"]
            dt_shifted = shift_ts(item["createdAt"], delta)
            assert dt_shifted is not None
            msg_ts_by_ref[ref] = dt_shifted
            if ref in state["messages"]:
                stats["messages"]["skipped"] += 1
                continue
            conv_id = state["conversations"][item["conversationRef"]]
            mkey = (conv_id, item["clientMessageId"])
            if mkey in messages_by_key:
                rid = messages_by_key[mkey]
                state["messages"][ref] = rid
                reconciled_pairs.append((ref, rid))
                stats["messages"]["reconciled"] += 1
                continue
            sender = resolved_users[item["senderRef"]]
            created = fmt_timestamptz(dt_shifted)
            sql_lines.append(
                f"INSERT INTO chat_messages (conversation_id, sender_id, sender_name, type, content, client_message_id, created_at) "
                f"VALUES ({conv_id}, {sender['id']}, {sql_str(sender['full_name'])}, {sql_str(item['type'])}, "
                f"{sql_str(item['content'])}, {sql_str(item['clientMessageId'])}, {created}) "
                f"ON CONFLICT (conversation_id, client_message_id) DO UPDATE SET client_message_id = EXCLUDED.client_message_id "
                f"RETURNING id;"
            )
            pending_refs.append((ref, mkey))

        created_pairs = []
        if sql_lines:
            ids = db.exec_tx(args.chat_db, "\n".join(sql_lines))
            assert len(ids) == len(pending_refs)
            for (ref, mkey), rid_s in zip(pending_refs, ids):
                rid = int(rid_s)
                state["messages"][ref] = rid
                messages_by_key[mkey] = rid
                created_pairs.append((ref, rid))
                stats["messages"]["created"] += 1
        persist_refs_db(db, args.crm_db, args.seed_version, "messages", args.chat_db, "chat_messages", reconciled_pairs + created_pairs)
        save_file_state(args.state, state)
        maybe_interrupt("messages")

        # ---------------------------------------------------------------------
        # 10. Chat Conversation last_message_id & Participant Read Markers
        # ---------------------------------------------------------------------
        update_lines = []
        touched_conv_ids = sorted(set(state["conversations"].values()))
        if touched_conv_ids:
            id_list = ",".join(str(x) for x in touched_conv_ids)
            update_lines.append(
                f"UPDATE chat_conversations c "
                f"SET last_message_id = sub.max_id, last_message_at = sub.max_ts, updated_at = sub.max_ts "
                f"FROM (SELECT conversation_id, MAX(id) AS max_id, MAX(created_at) AS max_ts "
                f"      FROM chat_messages WHERE conversation_id IN ({id_list}) GROUP BY conversation_id) sub "
                f"WHERE c.id = sub.conversation_id;"
            )
        for conv in data["conversations"]:
            conv_id = state["conversations"][conv["ref"]]
            for p in conv["participants"]:
                read_ref = p.get("readThroughMessageRef")
                if read_ref and read_ref in state["messages"]:
                    msg_id = state["messages"][read_ref]
                    read_at = fmt_timestamptz(msg_ts_by_ref[read_ref])
                    user_id = state["users"][p["userRef"]]
                    update_lines.append(
                        f"UPDATE chat_participants "
                        f"SET last_read_message_id = GREATEST(COALESCE(last_read_message_id, 0), {msg_id}), "
                        f"    last_read_at = COALESCE(GREATEST(last_read_at, {read_at}), {read_at}) "
                        f"WHERE conversation_id = {conv_id} AND user_id = {user_id};"
                    )
        if update_lines:
            db.exec_tx(args.chat_db, "\n".join(update_lines))

        # ---------------------------------------------------------------------
        # 11. Final Verification Gate (before marking COMPLETED)
        # ---------------------------------------------------------------------
        verification_failures: list[str] = []
        for sec, db_name, tbl in table_db_map:
            expected = len(data[sec])
            mapped_ids = set(state[sec].values())
            live_ids = {int(x) for x in db.query(db_name, f"SELECT id FROM {tbl};")}
            present = len(mapped_ids & live_ids)
            stats[sec]["present"] = present
            if len(state[sec]) != expected or present != expected:
                stats[sec]["failed"] = expected - present
                verification_failures.append(f"{sec}: expected={expected}, mapped={len(state[sec])}, live={present}")

        if verification_failures:
            err = "Verification failed: " + "; ".join(verification_failures)
            update_seed_run(db, args.crm_db, args.seed_version, dataset_sha256, "FAILED", summary=stats, last_error=err)
            print(f"[ERROR] {err}", file=sys.stderr)
            sys.exit(1)

        update_seed_run(db, args.crm_db, args.seed_version, dataset_sha256, "COMPLETED", summary=stats, last_error=None)

    except SystemExit:
        raise
    except Exception as exc:
        update_seed_run(db, args.crm_db, args.seed_version, dataset_sha256, "FAILED", summary=stats, last_error=str(exc))
        print(f"[ERROR] Demo seeding failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print("\n--- Demo Seed Summary (COMPLETED) ---")
    for sec, _, _ in table_db_map:
        st = stats[sec]
        print(
            f"  {sec:20s}: created={st['created']:4d} | reconciled={st['reconciled']:4d} "
            f"| skipped={st['skipped']:4d} | failed={st['failed']:2d} | live={st.get('present', 0):4d}/{st['expected']:4d}"
        )
    print(f"\n[OK] Seed version '{args.seed_version}' verified and marked COMPLETED in {args.crm_db}.demo_seed_runs.")


if __name__ == "__main__":
    main()
