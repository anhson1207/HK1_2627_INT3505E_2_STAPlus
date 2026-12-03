#!/usr/bin/env python3
"""
End-to-end verification suite for STAPlus CRM Demo Dataset.
Verifies:
1. Ref-scoped counts across crm_db, sales_db, chat_db (excluding non-demo rows)
2. Relational integrity & per-role distribution (10 SALES, 10 SUPPORT, WON revenue, read/unread, chat read markers)
3. Live API authentication (ADMIN/SALES/SUPPORT), 401/403 RBAC, and Lead/Customer/Deal/Ticket/Analytics/Reminders/Notifications/Chat APIs.
"""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DATA_PATH = SCRIPT_DIR / "demo_data.json"
STATE_PATH = SCRIPT_DIR / ".demo_ref_map.json"


def psql_query(db: str, sql: str) -> list[str]:
    env = os.environ.copy()
    if os.environ.get("DB_PASSWORD"):
        env["PGPASSWORD"] = os.environ["DB_PASSWORD"]
    res = subprocess.run(
        ["psql", "-U", os.environ.get("DB_USERNAME", "postgres"), "-d", db, "-v", "ON_ERROR_STOP=1", "-t", "-A", "-c", sql],
        capture_output=True, text=True, env=env,
    )
    if res.returncode != 0:
        raise RuntimeError(f"psql ({db}) error: {res.stderr.strip()}")
    out = res.stdout.strip()
    return out.splitlines() if out else []


def http_req(method: str, url: str, body=None, token: str | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def id_list(mapping: dict[str, int]) -> str:
    return ",".join(str(v) for v in mapping.values())


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))

    print("=== 1. REF-SCOPED DATABASE COUNTS ===")
    expected = {
        ("organizations", "crm_db", "organizations"): 1,
        ("users", "crm_db", "users"): 21,
        ("leads", "crm_db", "leads"): 200,
        ("customers", "crm_db", "customers"): 100,
        ("customerActivities", "crm_db", "customer_activities"): 300,
        ("deals", "sales_db", "deals"): 80,
        ("tickets", "sales_db", "tickets"): 100,
        ("followUps", "sales_db", "follow_up_reminders"): 60,
        ("notifications", "sales_db", "notifications"): 100,
        ("conversations", "chat_db", "chat_conversations"): 35,
        ("messages", "chat_db", "chat_messages"): 500,
    }
    for (sec, db, tbl), exp in expected.items():
        ids = state[sec]
        actual = int(psql_query(db, f"SELECT count(*) FROM {tbl} WHERE id IN ({id_list(ids)});")[0])
        assert actual == exp, f"{sec}: expected {exp}, got {actual}"
        print(f"  [PASS] {sec:20s}: {actual}/{exp} verified in {db}.{tbl}")

    print("\n=== 2. RELATIONS, OWNERSHIP & BUSINESS TOTALS (BY DEMO REF) ===")
    # Per-sales lead & customer & deal distribution
    lead_dist = psql_query("crm_db", f"SELECT assigned_user_id, count(*) FROM leads WHERE id IN ({id_list(state['leads'])}) GROUP BY assigned_user_id ORDER BY assigned_user_id;")
    assert len(lead_dist) == 10 and all(int(r.split("|")[1]) == 20 for r in lead_dist), f"Lead dist mismatch: {lead_dist}"
    print("  [PASS] All 10 SALES users own exactly 20 demo leads each (200 total)")

    cust_dist = psql_query("crm_db", f"SELECT assigned_user_id, count(*) FROM customers WHERE id IN ({id_list(state['customers'])}) GROUP BY assigned_user_id ORDER BY assigned_user_id;")
    assert len(cust_dist) == 10 and all(int(r.split("|")[1]) == 10 for r in cust_dist), f"Customer dist mismatch: {cust_dist}"
    print("  [PASS] All 10 SALES users own exactly 10 demo customers each (100 total)")

    won_sum = float(psql_query("sales_db", f"SELECT COALESCE(SUM(amount),0) FROM deals WHERE id IN ({id_list(state['deals'])}) AND stage='WON';")[0])
    won_cnt = int(psql_query("sales_db", f"SELECT count(*) FROM deals WHERE id IN ({id_list(state['deals'])}) AND stage='WON';")[0])
    assert won_cnt == 40 and int(won_sum) == 3966928000, f"WON deals mismatch: cnt={won_cnt}, sum={won_sum}"
    print(f"  [PASS] 40 demo WON deals = {int(won_sum):,} VND (exact match with summary.json)")

    tkt_dist = psql_query("sales_db", f"SELECT support_id, count(*) FROM tickets WHERE id IN ({id_list(state['tickets'])}) GROUP BY support_id ORDER BY support_id;")
    assert len(tkt_dist) == 10 and all(int(r.split("|")[1]) == 10 for r in tkt_dist), f"Ticket dist mismatch: {tkt_dist}"
    print("  [PASS] All 10 SUPPORT users own exactly 10 demo tickets each (100 total)")

    notif_read = dict(r.split("|") for r in psql_query("sales_db", f"SELECT is_read, count(*) FROM notifications WHERE id IN ({id_list(state['notifications'])}) GROUP BY is_read;"))
    assert int(notif_read.get("t", 0)) == 60 and int(notif_read.get("f", 0)) == 40, f"Notif read mismatch: {notif_read}"
    print("  [PASS] Demo notifications: 60 READ, 40 UNREAD")

    read_markers = int(psql_query("chat_db", f"SELECT count(*) FROM chat_participants WHERE conversation_id IN ({id_list(state['conversations'])}) AND last_read_message_id > 0;")[0])
    assert read_markers >= 70, f"Expected chat read markers updated, got {read_markers}"
    print(f"  [PASS] Chat participants with updated read markers: {read_markers}")

    print("\n=== 3. LIVE API, AUTH & RBAC VERIFICATION ===")
    # 401 without token
    st, _ = http_req("GET", "http://localhost:8080/api/v1/leads")
    assert st == 401, f"Expected 401 without token, got {st}"
    print("  [PASS] Anonymous GET /api/v1/leads -> HTTP 401")

    admin_pw = os.environ.get("DEMO_ADMIN_PASSWORD", "Admin@123")
    sales_pw = os.environ.get("DEMO_SALES_PASSWORD", "Sales@123")
    support_pw = os.environ.get("DEMO_SUPPORT_PASSWORD", "Support@123")

    tokens = {}
    for role, email, pw in [
        ("ADMIN", "admin@crm.example", admin_pw),
        ("SALES", "sales01@crm.example", sales_pw),
        ("SUPPORT", "support01@crm.example", support_pw),
    ]:
        st, res = http_req("POST", "http://localhost:8081/api/v1/auth/login", {"email": email, "password": pw})
        assert st == 200 and res.get("role") == role, f"Login failed for {role}: {st} {res}"
        tokens[role] = res["accessToken"]
        print(f"  [PASS] Login {role:7s} ({email}) -> HTTP 200, org='{res['companyName']}'")

    # RBAC 403 checks
    for role in ("SALES", "SUPPORT"):
        st, _ = http_req("GET", "http://localhost:8080/api/v1/analytics/dashboard-stats?range=1y", token=tokens[role])
        assert st == 403, f"Expected 403 for {role} on analytics, got {st}"
        print(f"  [PASS] {role:7s} GET /api/v1/analytics/dashboard-stats -> HTTP 403")

    # Live data API checks
    st, dash = http_req("GET", "http://localhost:8080/api/v1/analytics/dashboard-stats?range=1y", token=tokens["ADMIN"])
    assert st == 200 and dash["totalLeads"] >= 200 and dash["totalCustomers"] >= 100 and dash["totalDeals"] >= 80, f"Dashboard stats invalid: {st} {dash}"
    print(f"  [PASS] ADMIN Dashboard live stats -> leads={dash['totalLeads']}, customers={dash['totalCustomers']}, deals={dash['totalDeals']}, won={dash['wonDeals']}, revenue={int(dash['totalRevenue']):,} VND")

    st, s_leads = http_req("GET", "http://localhost:8080/api/v1/leads?page=0&size=50", token=tokens["SALES"])
    assert st == 200 and s_leads["totalElements"] >= 20
    print(f"  [PASS] SALES01 GET /api/v1/leads -> scoped total={s_leads['totalElements']}")

    st, s_custs = http_req("GET", "http://localhost:8080/api/v1/customers?page=0&size=50", token=tokens["SALES"])
    assert st == 200 and s_custs["totalElements"] >= 10
    print(f"  [PASS] SALES01 GET /api/v1/customers -> scoped total={s_custs['totalElements']}")

    sample_cust_id = state["customers"]["CUS-001"]
    st, acts = http_req("GET", f"http://localhost:8080/api/v1/customers/{sample_cust_id}/activities", token=tokens["SALES"])
    assert st == 200 and len(acts) >= 1
    print(f"  [PASS] SALES01 GET /api/v1/customers/{sample_cust_id}/activities -> {len(acts)} activities")

    st, s_deals = http_req("GET", "http://localhost:8080/deals?page=0&size=50", token=tokens["SALES"])
    assert st == 200 and s_deals["totalElements"] >= 8
    print(f"  [PASS] SALES01 GET /deals -> scoped total={s_deals['totalElements']}")

    st, s_rem = http_req("GET", "http://localhost:8080/api/v1/reminders", token=tokens["SALES"])
    assert st == 200 and len(s_rem) >= 6
    print(f"  [PASS] SALES01 GET /api/v1/reminders -> {len(s_rem)} reminders")

    st, s_unread = http_req("GET", "http://localhost:8080/api/v1/notifications/unread-count", token=tokens["SALES"])
    assert st == 200 and (s_unread if isinstance(s_unread, int) else s_unread.get("count", 0)) >= 1
    print(f"  [PASS] SALES01 GET /api/v1/notifications/unread-count -> {s_unread}")

    st, ad_tkts = http_req("GET", "http://localhost:8080/tickets?page=0&size=50", token=tokens["ADMIN"])
    assert st == 200 and ad_tkts["totalElements"] >= 100
    print(f"  [PASS] ADMIN GET /tickets -> total={ad_tkts['totalElements']}")

    st, sp_tkts = http_req("GET", "http://localhost:8080/tickets?page=0&size=50", token=tokens["SUPPORT"])
    sp1_id = state["users"]["SUPPORT-001"]
    assert st == 200 and sp_tkts["totalElements"] >= 10 and all(t.get("supportId") == sp1_id for t in sp_tkts["content"])
    print(f"  [PASS] SUPPORT01 GET /tickets -> scoped total={sp_tkts['totalElements']} (all supportId={sp1_id})")

    st, sp_chats = http_req("GET", "http://localhost:8080/api/v1/chat/conversations", token=tokens["SUPPORT"])
    assert st == 200 and len(sp_chats) >= 4
    print(f"  [PASS] SUPPORT01 GET /api/v1/chat/conversations -> {len(sp_chats)} conversations")

    st, ad_chats = http_req("GET", "http://localhost:8080/api/v1/chat/conversations", token=tokens["ADMIN"])
    assert st == 200 and len(ad_chats) >= 5
    print(f"  [PASS] ADMIN GET /api/v1/chat/conversations -> {len(ad_chats)} conversations")

    print("\nALL DEMO DATA & LIVE API VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
