#!/usr/bin/env python3
"""Seed the BoardHub marketing demo tenant "afaq" through the real API.

Python stdlib only. Idempotent: every step looks its record up by a natural key (username,
board code, meeting number, decision number, vote number, document title, signature title)
and skips what already exists, so a second run changes nothing. Deterministic: the data is
in demo_data.py and the PDFs in docs/ (make_docs.py).

What goes through SQL instead of the API, and why (see demo/README.md):
  - the first tenant user (Majed, SYSTEM_ADMIN) and the ai-service login: a new tenant has no
    user who could create users, and provisioning ignores founderEmail;
  - James's preferred UI language (no API sets preferred_language);
  - back-dating: created/actual start-end/approval/sign timestamps on records that describe
    2026 history, so lists and timelines read in a real chronology.

    python3 seed.py [--api http://127.0.0.1:18080/api] [--ai http://127.0.0.1:18081]
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import mimetypes
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import demo_data as D  # noqa: E402

SLUG = D.TENANT["slug"]
PG_CONTAINER = "bhdemo-postgres"
AI_HMAC = "bhdemo-ai-hmac-secret-local-only-32-chars-min"   # demo compose value, local only
PLATFORM_ADMIN = ("admin", "P@ssw0rd", "acme")             # stock dev seed (data-postgres.sql)
SERVICE_PASSWORD_HASH = "$2a$10$SiEtifBCQEIBpToDXuYyxeqDMsagg9K.LH1x3eab19HGVX9mQZrDS"  # dev seed P@ssw0rd

LOG: list[str] = []
IDS: dict[str, str] = {}


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG.append(msg)


class ApiError(RuntimeError):
    def __init__(self, status, body, what):
        super().__init__(f"{what}: HTTP {status} {str(body)[:400]}")
        self.status, self.body = status, body


class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.tokens: dict[tuple[str, str], str] = {}

    def _do(self, method, path, token=None, body=None, params=None, slug=SLUG, raw=None, ctype=None, ok=(200, 201, 204)):
        url = self.base + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
        headers = {"X-Tenant-Slug": slug, "Accept": "application/json"}
        data = None
        if raw is not None:
            data, headers["Content-Type"] = raw, ctype
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    txt = r.read()
                    status = r.status
                break
            except urllib.error.HTTPError as e:
                txt, status = e.read(), e.code
                if status in (502, 503) and attempt < 3:
                    time.sleep(3)
                    continue
                break
            except urllib.error.URLError:
                if attempt < 3:
                    time.sleep(3)
                    continue
                raise
        try:
            parsed = json.loads(txt) if txt else None
        except ValueError:
            parsed = txt.decode(errors="replace")
        if status not in ok:
            raise ApiError(status, parsed, f"{method} {path}")
        return parsed

    def login(self, username, password=D.DEMO_PASSWORD, slug=SLUG) -> str:
        key = (slug, username)
        if key not in self.tokens:
            r = self._do("POST", "/auth/login", body={"identifier": username, "password": password}, slug=slug)
            tok = r.get("accessToken") or r.get("token")
            if not tok:
                raise RuntimeError(f"login {username}: no token ({list(r)})")
            self.tokens[key] = tok
        return self.tokens[key]

    def as_(self, username):
        tok = self.login(username)
        api = self

        class As:
            def get(self, path, **kw): return api._do("GET", path, tok, **kw)
            def post(self, path, body=None, **kw): return api._do("POST", path, tok, body=body, **kw)
            def put(self, path, body=None, **kw): return api._do("PUT", path, tok, body=body, **kw)
            def patch(self, path, body=None, **kw): return api._do("PATCH", path, tok, body=body, **kw)
            def delete(self, path, **kw): return api._do("DELETE", path, tok, **kw)

            def upload(self, path, file: Path, fields: dict):
                boundary = uuid.uuid4().hex
                parts = []
                for k, v in fields.items():
                    if v is None:
                        continue
                    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
                ct = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file.name}"\r\n'
                             f"Content-Type: {ct}\r\n\r\n".encode() + file.read_bytes() + b"\r\n")
                parts.append(f"--{boundary}--\r\n".encode())
                return api._do("POST", path, tok, raw=b"".join(parts), ctype=f"multipart/form-data; boundary={boundary}")
        return As()


def content(page):
    if isinstance(page, dict) and "content" in page:
        return page["content"]
    return page or []


def psql(sql: str) -> str:
    r = subprocess.run(["docker", "exec", "-i", PG_CONTAINER, "psql", "-U", "magales", "-d", "magales",
                        "-v", "ON_ERROR_STOP=1", "-qAt"], input=sql, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"psql failed: {r.stderr.strip()}")
    return r.stdout.strip()


def q(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


# ── steps ───────────────────────────────────────────────────────────────────────────────────
def wait_healthy(api: Api, minutes=10):
    deadline = time.time() + minutes * 60
    while time.time() < deadline:
        try:
            r = api._do("GET", "/actuator/health", slug="acme")
            if (r or {}).get("status") == "UP":
                log("api: UP")
                return
        except Exception:  # noqa: BLE001
            pass
        time.sleep(5)
    sys.exit("API did not become healthy")


def step_tenant(api: Api):
    tok = api.login(PLATFORM_ADMIN[0], PLATFORM_ADMIN[1], slug=PLATFORM_ADMIN[2])
    tenants = api._do("GET", "/admin/tenants", tok, slug=PLATFORM_ADMIN[2])
    t = next((t for t in tenants if t.get("slug") == SLUG), None)
    if not t:
        t = api._do("POST", "/admin/tenants", tok, body=D.TENANT, slug=PLATFORM_ADMIN[2])
        log(f"tenant: created {SLUG}")
    else:
        log(f"tenant: exists {SLUG}")
    IDS["tenant"] = t["id"]
    return t["id"]


def step_bootstrap_sql(tenant_id: str):
    """SQL, because a new tenant has nobody who may create users: Majed (SYSTEM_ADMIN + TENANT_ADMIN:
    user writes need TENANT_ADMIN, SecurityConfig; the seed later switches the tenant admin to ADMIN_ONLY) and the
    no-role ai-service login the AI worker uses for ingest. Both idempotent."""
    majed = next(u for u in D.USERS if u["username"] == "majed")
    psql(f"""
CREATE EXTENSION IF NOT EXISTS pgcrypto;
INSERT INTO users (id, tenant_id, username, password_hash, email, full_name_ar, full_name_en, job_title_ar,
                   organization, preferred_language, status, mfa_enabled, failed_login_attempts, is_deleted,
                   version, created_at, created_by)
SELECT gen_random_uuid(), {q(tenant_id)}, 'majed', crypt({q(D.DEMO_PASSWORD)}, gen_salt('bf', 10)), {q(majed['email'])},
       {q(majed['ar'])}, {q(majed['en'])}, {q(majed['titleAr'])}, {q(D.ORG_AR)}, 'ar', 'ACTIVE', false, 0, false,
       0, TIMESTAMP '2025-01-05 09:00:00', 'SYSTEM'
WHERE NOT EXISTS (SELECT 1 FROM users WHERE tenant_id = {q(tenant_id)} AND username = 'majed');
INSERT INTO users (id, tenant_id, username, password_hash, email, full_name_ar, full_name_en, job_title_ar,
                   organization, preferred_language, status, mfa_enabled, failed_login_attempts, is_deleted,
                   version, created_at, created_by)
SELECT gen_random_uuid(), {q(tenant_id)}, 'ai-service', {q(SERVICE_PASSWORD_HASH)}, 'ai-service@example.com',
       'حساب خدمة الذكاء الاصطناعي', 'AI service account', 'حساب خدمة', {q(D.ORG_AR)}, 'ar', 'ACTIVE', false, 0, false,
       0, TIMESTAMP '2025-01-05 09:00:00', 'SYSTEM'
WHERE NOT EXISTS (SELECT 1 FROM users WHERE tenant_id = {q(tenant_id)} AND username = 'ai-service');
INSERT INTO user_role_assignments (user_id, role_id)
SELECT u.id, r.id FROM users u JOIN roles r ON r.tenant_id = u.tenant_id AND r.code IN ('SYSTEM_ADMIN', 'TENANT_ADMIN')
WHERE u.tenant_id = {q(tenant_id)} AND u.username = 'majed'
ON CONFLICT DO NOTHING;
""")
    log("sql: majed (SYSTEM_ADMIN + TENANT_ADMIN) and ai-service present")


def user_ids(api: Api) -> dict:
    page = api.as_("majed").get("/users", params={"size": 200})
    return {u["username"]: u["id"] for u in content(page)}


def step_users(api: Api, tenant_id: str):
    m = api.as_("majed")
    have = user_ids(api)
    for u in D.USERS:
        if u["username"] in have:
            continue
        r = m.post("/users", {"username": u["username"], "password": D.DEMO_PASSWORD, "email": u["email"],
                              "fullNameAr": u["ar"], "fullNameEn": u["en"], "jobTitleAr": u["titleAr"],
                              "jobTitleEn": u["titleEn"], "organization": D.ORG_AR, "roles": [u["role"]]})
        have[u["username"]] = r["id"]
        log(f"user: created {u['username']} ({u['role']})")
    IDS.update({f"user:{k}": v for k, v in have.items()})
    # No API sets preferred_language: James reads the product in English.
    psql("UPDATE users SET preferred_language = CASE username " +
         " ".join(f"WHEN {q(u['username'])} THEN {q(u['lang'])}" for u in D.USERS) +
         f" ELSE preferred_language END WHERE tenant_id = {q(tenant_id)};")
    return have


def step_boards(api: Api, uid: dict):
    m = api.as_("majed")
    boards = {b["code"]: b for b in content(m.get("/boards", params={"size": 200}))}
    specs = [dict(D.BOARD, key="board")] + [dict(c, key=c["key"]) for c in D.COMMITTEES]
    for spec in specs:
        b = boards.get(spec["code"])
        if not b:
            body = {k: spec.get(k) for k in ("code", "nameAr", "nameEn", "description", "boardType", "quorumRequired",
                                                "majorityThresholdPercent", "termStartDate", "termEndDate",
                                                "establishedDate", "hqLocation", "meetingFrequency")}
            body["quorumType"] = "MAJORITY"
            body["majorityThresholdPercent"] = body["majorityThresholdPercent"] or 50
            body["termStartDate"] = body["termStartDate"] or "2025-01-01"
            body["termEndDate"] = body["termEndDate"] or "2027-12-31"
            if spec["key"] != "board":
                body["parentBoardId"] = IDS["board:board"]
                body["committeeNature"] = "PERMANENT"
                body["description"] = f"{spec['nameAr']} المنبثقة عن مجلس الإدارة — {spec['nameEn']} of the Board (fictional demo)"
            b = m.post("/boards", body)
            log(f"board: created {spec['code']} {spec['nameEn']}")
        IDS[f"board:{spec['key']}"] = b["id"]
        have = {x.get("userId") for x in content(m.get(f"/boards/{b['id']}/memberships", params={"size": 100}))}
        for who, role in spec["members"]:
            if uid[who] in have:
                continue
            m.post(f"/boards/{b['id']}/memberships", {"userId": uid[who], "role": role, "startDate": "2025-01-01",
                                                       "endDate": "2027-12-31",
                                                       "hasVotingRight": role not in ("SECRETARY", "OBSERVER")})
        log(f"board: {spec['code']} members ok")
        # Boards start as DRAFT; the board page's Activate button does this same call once a chair and
        # a secretary are in place (PATCH /boards/{id}/status?status=ACTIVE).
        if m.get(f"/boards/{b['id']}").get("status") == "DRAFT":
            m.patch(f"/boards/{b['id']}/status", params={"status": "ACTIVE"})
            log(f"board: {spec['code']} -> ACTIVE")


def step_branding(api: Api):
    """Settings → Branding: the organisation names, through the real settings API (PUT /settings/branding)."""
    m = api.as_("majed")
    cur = m.get("/settings/branding") or {}
    if cur.get("organizationNameAr") != D.ORG_AR or cur.get("organizationNameEn") != D.ORG_EN:
        m.put("/settings/branding", {"organizationNameAr": D.ORG_AR, "organizationNameEn": D.ORG_EN})
        log("settings: branding organisation names set")


def board_members(spec_key):
    spec = D.BOARD if spec_key == "board" else next(c for c in D.COMMITTEES if c["key"] == spec_key)
    return [(w, r) for w, r in spec["members"] if r not in ("SECRETARY",)]


AGENDA_TYPES = {"تصويت": "FOR_APPROVAL"}


def step_meetings(api: Api, uid: dict):
    L = api.as_("lamar")
    existing = {m["meetingNumber"]: m for m in content(L.get("/meetings", params={"size": 200}))}
    for spec in D.MEETINGS:
        mt = existing.get(spec["number"])
        if not mt:
            mt = L.post("/meetings", {
                "meetingNumber": spec["number"], "titleAr": spec["titleAr"], "titleEn": spec["titleEn"],
                "description": f"{spec['titleAr']}\n{spec['titleEn']}\n(بيانات وهمية — fictional demo data)",
                "startTime": spec["start"], "endTime": spec["end"],
                "location": D.LOC_MEETING if spec["type"] != "VIRTUAL" else "اجتماع مرئي / Online meeting",
                "videoLink": None, "meetingType": spec["type"],
                "quorumRequired": (D.BOARD if spec["board"] == "board" else next(c for c in D.COMMITTEES if c["key"] == spec["board"]))["quorumRequired"],
                "boardId": IDS[f"board:{spec['board']}"], "language": "AR"})
            log(f"meeting: created {spec['number']}")
        mid = mt["id"]
        IDS[f"meeting:{spec['key']}"] = mid
        # agenda
        items = L.get(f"/meetings/{mid}/agenda-items") or []
        if not items:
            for i, (ar, en) in enumerate(spec["agenda"]):
                vote = "اعتماد المرحلة الثانية" in ar
                L.post(f"/meetings/{mid}/agenda-items", {
                    "titleAr": ar, "titleEn": en, "itemType": "FOR_APPROVAL" if (vote or ar.startswith("اعتماد")) else
                    ("FOR_INFORMATION" if i == 0 else "FOR_DISCUSSION"),
                    "durationMinutes": 30 if vote else 20,
                    "confidentialityLevel": "MEMBERS_ONLY",
                    "responsibleUserId": uid["faisal" if spec["board"] in ("board", "executive") else
                                             board_members(spec["board"])[0][0]]})
            items = L.get(f"/meetings/{mid}/agenda-items")
        for it in items:
            if "اعتماد المرحلة الثانية" in (it.get("titleAr") or ""):
                IDS[f"agenda:{spec['key']}:phase2"] = it["id"]
        # attendees: voting members of that board or committee
        att = L.get(f"/meetings/{mid}/attendees") or []
        if not att:
            L.post(f"/meetings/{mid}/attendees", {"entries": [
                {"userId": uid[w], "isVotingMember": True} for w, _ in board_members(spec["board"])]})
        # status
        cur = L.get(f"/meetings/{mid}")["status"]
        target = spec["status"]
        if target == "DRAFT" or cur == target:
            continue
        if cur == "DRAFT":
            L.post(f"/meetings/{mid}/approve-and-invite")
            cur = "SCHEDULED"
        rsvp = spec.get("rsvp") or {w: "CONFIRMED" for w, _ in board_members(spec["board"])}
        if target in ("COMPLETED", "SCHEDULED"):
            for who, st in rsvp.items():
                if st == "PENDING":
                    continue
                api.as_(who).patch(f"/meetings/{mid}/attendees/me/status",
                                   {"status": st, "excuseReason": "ارتباط مسبق خارج المملكة / Prior commitment abroad" if st == "DECLINED" else None})
        if target == "COMPLETED":
            L.patch(f"/meetings/{mid}/start")
            L.patch(f"/meetings/{mid}/end")
        elif target in ("CANCELLED", "POSTPONED"):
            L.patch(f"/meetings/{mid}/status", params={"status": target})
        log(f"meeting: {spec['number']} -> {target}")


def step_decisions(api: Api, uid: dict):
    L = api.as_("lamar")
    have = {d["decisionNumber"]: d for d in content(L.get("/decisions", params={"size": 200}))}
    for d in D.DECISIONS:
        dec = have.get(d["number"])
        if not dec:
            dec = L.post("/decisions", {
                "decisionNumber": d["number"], "titleAr": d["titleAr"], "titleEn": d["titleEn"],
                "description": d["description"], "category": d["category"],
                "meetingId": IDS[f"meeting:{d['meeting']}"], "boardId": IDS["board:board"],
                "issuedDate": d["issued"], "dueDate": d["due"],
                "formula": d["titleAr"], "effectiveDate": d["issued"]})
            log(f"decision: created {d['number']}")
        IDS[f"decision:{d['key']}"] = dec["id"]
        owner = {"d1": "abdullah", "d2": "abdullah", "d3": "hind", "d4": "abdullah", "d5": "khalid"}[d["key"]]
        if not dec.get("assignmentsCount"):
            L.post(f"/decisions/{dec['id']}/assignments", {"assigneeId": uid[owner], "isPrimary": True,
                                                            "notes": "مسؤول المتابعة / Follow-up owner"})
        if dec.get("status") != d["status"]:
            if d["progress"] and d["status"] != "COMPLETED":
                # decisions.track: the assignee reports progress (record rule F119)
                api.as_(owner).patch(f"/decisions/{dec['id']}/progress", {"progressPercent": d["progress"],
                                                            "notes": "تحديث المتابعة / Follow-up update"})
            if d["status"] == "OVERDUE":
                L.patch(f"/decisions/{dec['id']}/status", params={"status": "IN_PROGRESS"})
            L.patch(f"/decisions/{dec['id']}/status", params={"status": d["status"]})
            log(f"decision: {d['number']} -> {d['status']}")
    # The pending condition is linked to the phase 2 decision as its parent chain: d2 -> d3.
    try:
        links = L.get(f"/decisions/{IDS['decision:d3']}/linked-decisions") or []
        if not links:
            L.post(f"/decisions/{IDS['decision:d3']}/linked-decisions", {"linkedDecisionId": IDS["decision:d2"]})
            L.post(f"/decisions/{IDS['decision:d2']}/linked-decisions", {"linkedDecisionId": IDS["decision:d1"]})
    except ApiError as e:
        log(f"decision links skipped: {e}")


def step_minutes(api: Api, uid: dict):
    L = api.as_("lamar")
    for spec in D.MINUTES:
        mid = IDS[f"meeting:{spec['meeting']}"]
        try:
            mn = L.get(f"/minutes/by-meeting/{mid}")
        except ApiError as e:
            if e.status != 404:
                raise
            mn = None
        if isinstance(mn, list):
            mn = mn[0] if mn else None
        if not mn:
            mn = L.post("/minutes", {"meetingId": mid, "contentAr": spec["text"][0], "contentEn": spec["text"][1],
                                     "executiveSummary": spec["summary"]})
            log(f"minutes: created for {spec['meeting']}")
        IDS[f"minutes:{spec['key']}"] = mn["id"]
        order = ["DRAFT", "UNDER_REVIEW", "APPROVED", "SIGNED"]
        if order.index(mn["status"]) < order.index("UNDER_REVIEW") <= order.index(spec["status"]):
            L.patch(f"/minutes/{mn['id']}/submit-for-review")
            mn["status"] = "UNDER_REVIEW"
        if mn["status"] == "UNDER_REVIEW" and order.index(spec["status"]) >= order.index("APPROVED"):
            api.as_("faisal").patch(f"/minutes/{mn['id']}/approve")   # the chair approves (batch 17)
            mn["status"] = "APPROVED"
        log(f"minutes: {spec['meeting']} {mn['status']}")


def step_tasks(api: Api, uid: dict):
    L = api.as_("lamar")
    have = {t["titleAr"]: t for t in content(L.get("/tasks/sent", params={"size": 200}))}
    for t in D.TASKS:
        task = have.get(t["titleAr"])
        if not task:
            task = L.post("/tasks", {"titleAr": t["titleAr"], "titleEn": t["titleEn"], "description": t["description"],
                                     "assigneeId": uid[t["assignee"]], "priority": t["priority"], "dueDate": t["due"],
                                     "boardId": IDS["board:board"],
                                     "decisionId": IDS.get(f"decision:{t['decision']}") if t["decision"] else None,
                                     "source": "DECISION" if t["decision"] else "DIRECT",
                                     "sourceId": IDS.get(f"decision:{t['decision']}") if t["decision"] else None})
            log(f"task: created {t['titleEn']}")
        IDS[f"task:{t['key']}"] = task["id"]
        if task.get("status") != t["status"] and t["status"] != "NEW":
            who = api.as_(t["assignee"])
            for st in (["IN_PROGRESS", "COMPLETED"] if t["status"] == "COMPLETED" else [t["status"]]):
                try:
                    who.patch(f"/tasks/{task['id']}/status", params={"status": st})
                except ApiError as e:
                    log(f"task status {t['key']} {st}: {e}")


DOCS = HERE / "docs"

# (key, file stem, title, uploader, sourceType, source key, confidential)
MEETING_DOCS = [
    ("inv04", "01_invitation_BOD-04-2026", "دعوة اجتماع مجلس الإدارة 04/2026 — Invitation, Board Meeting 04/2026", "lamar", "MEETING", "bod04", False),
    ("agenda04", "02_agenda_BOD-04-2026", "جدول أعمال اجتماع مجلس الإدارة 04/2026 — Agenda, Board Meeting 04/2026", "lamar", "MEETING", "bod04", False),
    ("brief04", "03_board_brief_BOD-04-2026", "ملخص المجلس 04/2026 — Board brief 04/2026", "lamar", "MEETING", "bod04", False),
    ("finq3", "04_financial_report_Q3-2026", "التقرير المالي للربع الثالث 2026 — Financial report Q3 2026", "abdullah", "MEETING", "bod04", False),
    ("risk", "06_risk_assessment_phase2_draft", "دراسة المخاطر المحدّثة للمرحلة الثانية (مسودة) — Updated Phase 2 risk assessment (draft)", "hind", "MEETING", "bod04", True),
    ("min02", "07_minutes_BOD-02-2026_approved", "محضر اجتماع مجلس الإدارة 02/2026 (معتمد) — Minutes, Board Meeting 02/2026 (approved)", "lamar", "MEETING", "bod02", False),
    ("res003", "08_resolution_AFQ-BOD-2026-003", "قرار مجلس الإدارة AFQ-BOD-2026-003 — Board resolution AFQ-BOD-2026-003", "lamar", "MEETING", "bod02", False),
    ("acdraft", "09_minutes_AC-04-2026_draft", "مسودة محضر لجنة المراجعة 04/2026 — Draft minutes, Audit Committee 04/2026", "lamar", "MEETING", "ac04", False),
    ("min01", "10_minutes_BOD-01-2026_approved", "محضر اجتماع مجلس الإدارة 01/2026 (معتمد) — Minutes, Board Meeting 01/2026 (approved)", "lamar", "MEETING", "bod01", False),
    ("fup", "11_decision_follow-up_report", "تقرير متابعة قرارات المجلس — ديسمبر 2026 — Decision follow-up report, December 2026", "lamar", "BOARD", "board", False),
    ("acrpt", "12_committee_report_audit-2026", "تقرير لجنة المراجعة 2026 — Audit Committee report 2026", "lamar", "BOARD", "audit", False),
    ("min03", "13_minutes_BOD-03-2026_for_signature", "محضر اجتماع مجلس الإدارة 03/2026 — Minutes, Board Meeting 03/2026", "lamar", "MEETING", "bod03", False),
]
PRIVATE_TITLE = "التقرير المالي المحدّث — Updated Financial Report"


def all_docs_visible_to(api: Api, who: str) -> dict:
    return {d["title"]: d for d in content(api.as_(who).get("/documents", params={"size": 500}))}


def step_documents(api: Api, uid: dict):
    # Meeting and board papers: Arabic and English files, readable by that meeting's attendees / board members.
    for key, stem, title, who, stype, skey, conf in MEETING_DOCS:
        sid = IDS[f"meeting:{skey}"] if stype == "MEETING" else IDS[f"board:{skey}"]
        have = all_docs_visible_to(api, who)
        for lang in ("ar", "en"):
            t = f"{title} [{'العربية' if lang == 'ar' else 'English'}]"
            d = have.get(t)
            if not d:
                d = api.as_(who).upload("/documents/upload", DOCS / lang / f"{stem}_{lang}.pdf", {
                    "title": t, "description": "مستند تجريبي ببيانات وهمية — Demo document with fictional data",
                    "tags": "demo,afaq", "sourceType": stype, "sourceId": sid, "isConfidential": str(conf).lower()})
                log(f"document: uploaded {stem}_{lang}")
            IDS[f"doc:{key}:{lang}"] = d["id"]

    # The private Library report: owner Abdullah, no meeting or board link, v1 by Abdullah, v2 by Lamar,
    # shared View with Dr. Faisal and Edit with Lamar. Majed (admin) gets nothing.
    A = api.as_("abdullah")
    d = all_docs_visible_to(api, "abdullah").get(PRIVATE_TITLE)
    if not d:
        d = A.upload("/documents/upload", DOCS / "ar" / "05_updated_financial_report_v1_ar.pdf", {
            "title": PRIVATE_TITLE,
            "description": "تقرير مالي سري للمشاركة الخاصة — Confidential financial report, private sharing (fictional data)",
            "tags": "finance,confidential,demo", "isConfidential": "true"})
        log("document: private report v1 uploaded by abdullah")
    pid = d["id"]
    IDS["doc:private_report"] = pid
    sharing = A.get(f"/documents/{pid}/sharing")
    entries = {e.get("principalId"): e for e in (sharing.get("entries") or [])}
    if uid["faisal"] not in entries:
        A.post(f"/documents/{pid}/sharing/invite", {"userIds": [uid["faisal"]], "level": "VIEW"})
        log("document: private report shared VIEW with faisal")
    if uid["lamar"] not in entries:
        A.post(f"/documents/{pid}/sharing/invite", {"userIds": [uid["lamar"]], "level": "EDIT"})
        log("document: private report shared EDIT with lamar")
    versions = api.as_("lamar").get(f"/documents/{pid}/versions") or []
    if len(versions) < 2:
        api.as_("lamar").upload(f"/documents/{pid}/versions", DOCS / "ar" / "05_updated_financial_report_v2_ar.pdf",
                                {"changeNotes": "الإصدار الثاني: تعديل صافي الربح بعد تسويات المراجعة وإضافة سيناريو تمويل المرحلة الثانية — v2: net profit restated, Phase 2 funding scenario added"})
        log("document: private report v2 uploaded by lamar")


def step_signatures(api: Api, uid: dict):
    L = api.as_("lamar")
    for spec in D.MINUTES:
        if not spec["signers"]:
            continue
        mid = IDS[f"minutes:{spec['key']}"]
        meeting = next(m for m in D.MEETINGS if m["key"] == spec["meeting"])
        title = f"توقيع محضر {meeting['titleAr']} — Signing: minutes of {meeting['titleEn']}"
        reqs = L.get("/signature-requests/by-document", params={"documentId": mid, "documentType": "MINUTES"}) or []
        req = next((r for r in reqs if r["title"] == title), None)
        if not req:
            req = L.post("/signature-requests", {"documentId": mid, "documentType": "MINUTES", "title": title,
                                                  "flow": "SEQUENTIAL", "expiresAt": "2027-01-31T23:59:00"})
            for i, who in enumerate(spec["signers"], start=1):
                role = {"lamar": "أمينة السر / Secretary", "faisal": "رئيس المجلس / Chairman",
                        "khalid": "نائب الرئيس / Vice Chairman"}.get(who, "عضو / Member")
                L.post(f"/signature-requests/{req['id']}/signers", {"signerId": uid[who], "signerRole": role, "sequence": i})
            L.post(f"/signature-requests/{req['id']}/send")
            log(f"signature: request sent for {spec['meeting']} ({len(spec['signers'])} signers, chair last)")
        IDS[f"sig:{spec['key']}"] = req["id"]
        signers = L.get(f"/signature-requests/{req['id']}/signers") or []
        done = sum(1 for s in signers if s.get("signed") or s.get("status") == "SIGNED" or s.get("signedAt"))
        for who in spec["signers"][done:spec["signed"]]:
            api.as_(who).post(f"/signature-requests/{req['id']}/sign",
                              {"signatureData": f"DEMO SIGNATURE — {who} (fictional)"})
            log(f"signature: {who} signed {spec['meeting']}")


VOTES = [
    # the "before voting" secret ballot on the phase 2 agenda item of meeting 04/2026: open, nobody has voted
    {"key": "v_phase2", "number": "AFQ-V-2026-07", "type": "SECRET_BALLOT", "meeting": "bod04", "circular": False,
     "titleAr": "اعتماد المرحلة الثانية من مشروع التوسع الاستراتيجي", "titleEn": "Approval of Phase 2 of the Strategic Expansion Project",
     "opens": "2026-12-18T09:00:00", "closes": "2026-12-22T12:00:00", "live": False, "ballots": {}, "close": False},
    # a closed secret ballot with a split result: 5 for, 1 against, 1 abstention (never unanimous, never one voter)
    {"key": "v_budget", "number": "AFQ-V-2026-05", "type": "SECRET_BALLOT", "meeting": None, "circular": True,
     "titleAr": "اعتماد الميزانية التقديرية لعام 2027", "titleEn": "Approval of the 2027 budget",
     "opens": "2026-12-14T09:00:00", "closes": "2026-12-21T17:00:00", "live": False, "close": True,
     "ballots": {"faisal": "APPROVE", "khalid": "APPROVE", "abdullah": "APPROVE", "james": "REJECT",
                 "sarah": "APPROVE", "hind": "ABSTAIN", "turki": "APPROVE"}},
    # an open, non-secret circular vote with live results
    {"key": "v_doa", "number": "AFQ-V-2026-06", "type": "APPROVE_REJECT_ABSTAIN", "meeting": None, "circular": True,
     "titleAr": "اعتماد تحديث مصفوفة الصلاحيات", "titleEn": "Approval of the updated delegation-of-authority matrix",
     "opens": "2026-12-17T09:00:00", "closes": "2026-12-24T17:00:00", "live": True, "close": False,
     "ballots": {"faisal": "APPROVE", "khalid": "APPROVE", "sarah": "ABSTAIN"}},
]


def step_votes(api: Api, uid: dict):
    L = api.as_("lamar")
    have = {v["voteNumber"]: v for v in content(L.get("/voting-sessions", params={"size": 200}))}
    for v in VOTES:
        s = have.get(v["number"])
        if not s:
            s = L.post("/voting-sessions", {
                "voteNumber": v["number"], "titleAr": v["titleAr"], "titleEn": v["titleEn"],
                "description": f"{v['titleAr']} — {v['titleEn']} (بيانات وهمية / fictional demo data)",
                "votingType": v["type"], "isCircularResolution": v["circular"],
                "meetingId": IDS[f"meeting:{v['meeting']}"] if v["meeting"] else None,
                "agendaItemId": IDS.get(f"agenda:{v['meeting']}:phase2") if v["meeting"] else None,
                "boardId": IDS["board:board"], "liveResults": v["live"], "opensAt": v["opens"], "closesAt": v["closes"],
                "majorityThresholdPercent": 50, "requiredVotersCount": 4})
            log(f"vote: created {v['number']} ({v['type']})")
        IDS[f"vote:{v['key']}"] = s["id"]
        if s["status"] == "DRAFT":
            if not s.get("opensAt"):
                L.patch(f"/voting-sessions/{s['id']}", {"opensAt": v["opens"], "closesAt": v["closes"]})
            L.post(f"/voting-sessions/{s['id']}/open")
            s["status"] = "OPEN"
            log(f"vote: opened {v['number']}")
        if s["status"] != "OPEN":
            continue
        for who, choice in v["ballots"].items():
            try:
                mine = api.as_(who).get(f"/voting-sessions/{s['id']}/my-ballot")
            except ApiError:
                mine = None
            if mine:
                continue
            api.as_(who).post(f"/voting-sessions/{s['id']}/vote", {"choice": choice})
        if v["ballots"]:
            log(f"vote: {len(v['ballots'])} ballots in {v['number']}")
        if v["close"]:
            L.post(f"/voting-sessions/{s['id']}/close")
            log(f"vote: closed {v['number']}")


def ai_call(ai_base: str, method: str, path: str, body=None, timeout=600):
    """A signed call to ai-services (ADR-0004 inbound HMAC: '<ts>.<METHOD>.<path>.<tenant>')."""
    ts = str(int(time.time()))
    sig = hmac.new(AI_HMAC.encode(), f"{ts}.{method}.{path}.{SLUG}".encode(), hashlib.sha256).hexdigest()
    req = urllib.request.Request(ai_base.rstrip("/") + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Tenant-Slug": SLUG, "X-AI-Timestamp": ts, "X-AI-Signature": sig,
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def step_ai_ingest(ai_base: str, minimum: int = 0):
    """Pull minutes, decisions and the documents the no-role ai-service login may read into the afaq
    knowledge base (POST /v1/rag/ingest/magales; chunk ids are deterministic, so a re-run updates)."""
    try:
        r = ai_call(ai_base, "POST", "/v1/rag/ingest/magales")
        log(f"ai: ingest documents={r.get('documents')} chunks={r.get('chunks_indexed')} errors={r.get('errors')}")
        if minimum and (r.get("documents") or 0) < minimum:
            sys.exit(f"ai: ingest indexed {r.get('documents')} sources, expected at least {minimum}")
        return r
    except Exception as e:  # noqa: BLE001
        log(f"ai: ingest FAILED: {e}")
        if minimum:
            sys.exit(1)
        return None


def step_admin_mode(api: Api):
    """Majed holds TENANT_ADMIN only so he could create users; ADMIN_ONLY mode strips the business
    permissions from that role (TenantAdminModeService), leaving him an administrator, not a reader."""
    m = api.as_("majed")
    cur = m.get("/roles/tenant-admin-mode")
    if (cur or {}).get("mode") != "ADMIN_ONLY":
        m.put("/roles/tenant-admin-mode", {"mode": "ADMIN_ONLY"})
        log("roles: tenant admin mode -> ADMIN_ONLY")


def step_minutes_signed(api: Api):
    """Fully signed minutes are marked SIGNED (PATCH /minutes/{id}/status), the last lifecycle step."""
    L = api.as_("lamar")
    for spec in D.MINUTES:
        if spec["status"] != "SIGNED":
            continue
        mid = IDS[f"minutes:{spec['key']}"]
        if L.get(f"/minutes/{mid}")["status"] != "SIGNED":
            try:
                L.patch(f"/minutes/{mid}/status", params={"status": "SIGNED"})
                log(f"minutes: {spec['meeting']} SIGNED")
            except ApiError as e:
                log(f"minutes: {spec['meeting']} SIGNED refused: {e}")


def step_backdate(tenant_id: str):
    """SQL, only timestamps: the API stamps every record "now", but these records tell a 2026 story.
    Rows touched (afaq tenant only): meetings, meeting_attendees, meeting_approvals, minutes,
    minutes_revisions, signature_requests, signature_records, decisions, tasks, documents,
    document_versions, document_events, voting_sessions, notifications. No business field changes."""
    T = q(tenant_id)
    mt = {m["number"]: m for m in D.MEETINGS}
    past = [m["number"] for m in D.MEETINGS if m["status"] == "COMPLETED"]
    created = {"BOD-04/2026": "2026-12-06 10:00", "EC-11/2026": "2026-12-10 10:00", "IC-05/2026": "2026-11-15 10:00",
               "RC-04/2026": "2026-12-01 10:00", "BOD-01/2027": "2026-12-17 11:00"}
    sql = ["BEGIN;"]
    for n in past:
        sql.append(f"UPDATE meetings SET created_at = start_time - interval '21 days', actual_start_time = start_time, "
                   f"actual_end_time = end_time WHERE tenant_id = {T} AND meeting_number = {q(n)};")
    for n, c in created.items():
        sql.append(f"UPDATE meetings SET created_at = TIMESTAMP {q(c)} WHERE tenant_id = {T} AND meeting_number = {q(n)};")
    sql.append(f"""
UPDATE meeting_attendees a SET created_at = m.created_at + interval '1 hour',
       confirmed_at = CASE WHEN a.confirmed_at IS NULL THEN NULL
                           WHEN m.status = 'COMPLETED' THEN m.start_time - interval '5 days'
                           ELSE LEAST(a.confirmed_at, TIMESTAMP '2026-12-18 16:00') END
  FROM meetings m WHERE a.meeting_id = m.id AND m.tenant_id = {T};
UPDATE meeting_approvals ap SET created_at = m.created_at + interval '1 day', approved_at = m.created_at + interval '1 day'
  FROM meetings m WHERE ap.meeting_id = m.id AND m.tenant_id = {T};
UPDATE minutes mi SET created_at = m.end_time + interval '1 day',
       approved_at = CASE WHEN mi.approved_at IS NULL THEN NULL ELSE m.end_time + interval '10 days' END
  FROM meetings m WHERE mi.meeting_id = m.id AND m.tenant_id = {T};
UPDATE minutes_revisions r SET created_at = mi.created_at FROM minutes mi WHERE r.minutes_id = mi.id AND mi.tenant_id = {T};
UPDATE signature_requests sr SET created_at = CASE WHEN m.meeting_number = 'BOD-03/2026' THEN TIMESTAMP '2026-12-14 10:00'
                                                  ELSE mi.approved_at + interval '1 day' END
  FROM minutes mi JOIN meetings m ON m.id = mi.meeting_id
 WHERE sr.document_id = mi.id AND sr.document_type = 'MINUTES' AND sr.tenant_id = {T};
UPDATE signature_records rec SET created_at = sr.created_at,
       signed_at = CASE WHEN rec.signed THEN sr.created_at + (rec.sequence || ' days')::interval END
  FROM signature_requests sr WHERE rec.signature_request_id = sr.id AND sr.tenant_id = {T};
UPDATE signature_requests sr SET completed_at = (SELECT max(signed_at) FROM signature_records r WHERE r.signature_request_id = sr.id)
 WHERE sr.tenant_id = {T} AND sr.completed_at IS NOT NULL;
UPDATE minutes mi SET signed_at = sr.completed_at FROM signature_requests sr
 WHERE sr.document_id = mi.id AND sr.completed_at IS NOT NULL AND mi.tenant_id = {T};
UPDATE decisions SET created_at = issued_date + interval '1 day 10 hours' WHERE tenant_id = {T};
UPDATE decisions SET completed_date = DATE '2026-05-31' WHERE tenant_id = {T} AND decision_number = 'AFQ-BOD-2026-001';
UPDATE decisions SET completed_date = DATE '2026-08-30' WHERE tenant_id = {T} AND decision_number = 'AFQ-BOD-2026-002';
UPDATE decisions SET completed_date = DATE '2026-10-14' WHERE tenant_id = {T} AND decision_number = 'AFQ-BOD-2026-004';
""")
    for title, c, done in [("تقديم دراسة مخاطر محدّثة قبل اعتماد المرحلة الثانية", "2026-06-16 10:00", None),
                           ("إعداد التقرير المالي المحدّث للاجتماع 04/2026", "2026-12-01 10:00", "2026-12-16"),
                           ("تجهيز حزمة اجتماع مجلس الإدارة 04/2026", "2026-12-08 10:00", None),
                           ("مراجعة ملاحظات المراجعة الداخلية للربع الثالث", "2026-12-09 12:00", None),
                           ("متابعة برنامج التحول الرقمي", "2026-09-22 10:00", None)]:
        sql.append(f"UPDATE tasks SET created_at = TIMESTAMP {q(c)}" +
                   (f", completed_date = DATE {q(done)}" if done else "") +
                   f" WHERE tenant_id = {T} AND title_ar = {q(title)};")
    doc_dates = {"01_invitation": "2026-12-08 11:00", "02_agenda": "2026-12-08 11:05", "03_board_brief": "2026-12-14 15:00",
                 "04_financial_report": "2026-12-09 09:30", "06_risk_assessment": "2026-12-14 16:00",
                 "07_minutes_BOD-02": "2026-06-24 10:00", "08_resolution": "2026-06-15 12:00",
                 "09_minutes_AC-04": "2026-12-09 13:00", "10_minutes_BOD-01": "2026-03-25 10:00",
                 "11_decision_follow-up": "2026-12-15 09:00", "12_committee_report": "2026-12-10 10:00",
                 "13_minutes_BOD-03": "2026-10-01 10:00", "05_updated_financial_report": "2026-12-10 10:00"}
    for prefix, c in doc_dates.items():
        sql.append(f"UPDATE documents SET created_at = TIMESTAMP {q(c)} WHERE tenant_id = {T} AND file_name LIKE {q(prefix + '%')};")
    sql.append(f"""
UPDATE document_versions v SET created_at = CASE WHEN v.version_number = 1 THEN d.created_at ELSE TIMESTAMP '2026-12-17 14:00' END
  FROM documents d WHERE v.document_id = d.id AND d.tenant_id = {T};
UPDATE document_events e SET created_at = CASE
         WHEN e.action ILIKE '%VERSION%' AND coalesce(e.version_number, 1) > 1 THEN TIMESTAMP '2026-12-17 14:00'
         WHEN e.action ILIKE '%SHAR%' OR e.action ILIKE '%PERMISSION%' OR e.action ILIKE '%INVITE%' THEN TIMESTAMP '2026-12-17 09:30'
         ELSE d.created_at END
  FROM documents d WHERE e.document_id = d.id AND d.tenant_id = {T};
UPDATE voting_sessions SET created_at = TIMESTAMP '2026-12-13 10:00', opens_at = TIMESTAMP '2026-12-14 09:00',
       closes_at = TIMESTAMP '2026-12-18 17:00', closed_at = TIMESTAMP '2026-12-18 17:00'
 WHERE tenant_id = {T} AND vote_number = 'AFQ-V-2026-05';
UPDATE voting_sessions SET created_at = TIMESTAMP '2026-12-16 15:00' WHERE tenant_id = {T} AND vote_number = 'AFQ-V-2026-06';
UPDATE voting_sessions SET created_at = TIMESTAMP '2026-12-17 16:00' WHERE tenant_id = {T} AND vote_number = 'AFQ-V-2026-07';
-- Notifications about 2026 history: dated with their record and already read.
UPDATE notifications n SET created_at = m.created_at + interval '1 day', read_at = m.created_at + interval '1 day 2 hours'
  FROM meetings m WHERE n.reference_id = m.id AND m.tenant_id = {T}
   AND m.meeting_number NOT IN ('BOD-04/2026', 'EC-11/2026');
UPDATE notifications n SET created_at = sr.created_at, read_at = sr.created_at + interval '2 hours'
  FROM signature_requests sr WHERE n.reference_id = sr.id AND sr.tenant_id = {T} AND sr.completed_at IS NOT NULL;
UPDATE notifications n SET created_at = vs.opens_at, read_at = vs.opens_at + interval '3 hours'
  FROM voting_sessions vs WHERE n.reference_id = vs.id AND vs.tenant_id = {T} AND vs.vote_number = 'AFQ-V-2026-05';
UPDATE notifications n SET created_at = TIMESTAMP '2026-12-17 09:30'
  FROM documents d WHERE n.reference_id = d.id AND d.tenant_id = {T};
COMMIT;""")
    psql("\n".join(sql))
    log("sql: timestamps back-dated to the 2026 chronology")


def write_ids(path: Path):
    path.write_text(json.dumps(IDS, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:18080/api")
    ap.add_argument("--ai", default="http://127.0.0.1:18081")
    ap.add_argument("--skip-ai", action="store_true")
    ap.add_argument("--ingest-only", action="store_true",
                    help="only pull the records into the AI knowledge base, and fail unless at least --min-sources are indexed")
    ap.add_argument("--min-sources", type=int, default=30)
    ap.add_argument("--ids", default=str(HERE.parent / ".state" / "ids.json"))
    a = ap.parse_args()
    api = Api(a.api)
    if a.ingest_only:
        step_ai_ingest(a.ai, a.min_sources)
        return
    wait_healthy(api)
    tid = step_tenant(api)
    step_bootstrap_sql(tid)
    uid = step_users(api, tid)
    step_boards(api, uid)
    step_branding(api)
    step_meetings(api, uid)
    step_decisions(api, uid)
    step_minutes(api, uid)
    step_tasks(api, uid)
    step_documents(api, uid)
    step_signatures(api, uid)
    step_minutes_signed(api)
    step_votes(api, uid)
    step_admin_mode(api)
    step_backdate(tid)
    if not a.skip_ai:
        step_ai_ingest(a.ai)
    Path(a.ids).parent.mkdir(parents=True, exist_ok=True)
    write_ids(Path(a.ids))
    log(f"done: ids in {a.ids}")


if __name__ == "__main__":
    main()
