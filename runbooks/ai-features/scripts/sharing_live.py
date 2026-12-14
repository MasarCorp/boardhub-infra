"""Live API checks for G36 (DC45 document sharing, DC46 draft meetings) against localhost:8080.

Users (tenant acme, test@123; admin P@ssw0rd): test6 secretary of NRC and BOD, test5 chair of NRC, test1 chair of BOD
and member of NRC, test3 member of BOD and NRC, test11 observer of BOD, admin tenant admin (chair of BOD, not on NRC).
test9 is on neither BOD nor that meeting (the outsider of G36-8). Prints one PASS/FAIL line per check id and exits 1 on any failure.
"""
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta

API = "http://localhost:8080/api"
NRC = "02135df1-f5ff-4dfd-bbac-6078b796cbdc"
results = []


def check(cid, ok, detail=""):
    results.append((cid, ok))
    print(("PASS " if ok else "FAIL ") + cid + ("  " + detail if detail else ""), flush=True)


def req(token, method, path, body=None, raw=None, ctype=None):
    data = None
    headers = {"X-Tenant-Slug": "acme"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if raw is not None:
        data, headers["Content-Type"] = raw, ctype
    elif body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    r = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def js(b):
    try:
        return json.loads(b)
    except Exception:
        return None


def code(b):
    d = js(b)
    return d.get("code") if isinstance(d, dict) else None


def login(user, pw="test@123"):
    s, b = req(None, "POST", "/auth/login", {"identifier": user, "password": pw})
    d = js(b)
    assert s == 200, (user, s, b[:200])
    tok = d.get("accessToken")
    import base64
    part = tok.split(".")[1]
    sub = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["sub"]
    return tok, sub


def upload(tok, content, fields):
    boundary = "b" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n")
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{fields.get('_name', 'paper.txt')}\"\r\n"
                 f"Content-Type: text/plain\r\n\r\n{content}\r\n--{boundary}--\r\n")
    raw = "".join(p for p in parts if "name=\"_name\"" not in p).encode()
    return req(tok, fields.get("_method", "POST"), fields.get("_path", "/documents/upload"), raw=raw,
               ctype="multipart/form-data; boundary=" + boundary)


def listed(tok):
    return [d["id"] for d in js(req(tok, "GET", "/documents?size=500")[1])["content"]]


def sql(q):
    return subprocess.run(["docker", "exec", "boardhub-postgres", "psql", "-U", "magales", "-d", "magales", "-At", "-c", q],
                          capture_output=True, text=True).stdout.strip()


T = {u: login(u) for u in ("test1", "test3", "test5", "test6", "test9", "test11")}
T["admin"] = login("admin", "P@ssw0rd")
tok = {k: v[0] for k, v in T.items()}
uid = {k: v[1] for k, v in T.items()}
email3 = sql(f"select email from users where id = '{uid['test3']}'")

# ── G36-1: an upload is private to its owner ──
s, b = upload(tok["test6"], "G36 v1 content", {"title": "G36 private paper " + uuid.uuid4().hex[:6]})
doc = js(b)["id"]
d6 = js(req(tok["test6"], "GET", f"/documents/{doc}")[1])
ok = s == 201 and d6["myAccess"] == "FULL" and d6["shared"] is False and doc in listed(tok["test6"])
for u in ("test3", "test1", "admin"):
    ok &= doc not in listed(tok[u])
    for p in ("", "/content", "/history", "/versions", "/sharing"):
        st, bb = req(tok[u], "GET", f"/documents/{doc}{p}")
        ok &= st == 403 and code(bb) == "DOCUMENT_ACCESS_DENIED"
st, bb = req(tok["admin"], "DELETE", f"/documents/{doc}")
ok &= code(bb) == "DOCUMENT_ACCESS_DENIED"
check("G36-1", ok, f"doc={doc}")

# ── G36-2: invite by email at Can view ──
s, b = req(tok["test6"], "POST", f"/documents/{doc}/sharing/invite",
           {"emails": [email3.upper(), "nobody@nowhere.test"], "level": "VIEW"})
inv = js(b)
entry = inv["sharing"]["entries"][0]["id"] if s == 200 else None
st, content = req(tok["test3"], "GET", f"/documents/{doc}/content")
ok = (s == 200 and inv["unresolved"] == ["nobody@nowhere.test"] and doc in listed(tok["test3"])
      and js(req(tok["test3"], "GET", f"/documents/{doc}")[1])["myAccess"] == "VIEW" and content == b"G36 v1 content"
      and code(req(tok["test3"], "PATCH", f"/documents/{doc}", {"title": "x"})[1]) == "DOCUMENT_EDIT_DENIED"
      and code(req(tok["test3"], "POST", f"/documents/{doc}/sharing/invite", {"userIds": [uid["test1"]], "level": "VIEW"})[1]) == "DOCUMENT_SHARE_DENIED"
      and doc not in listed(tok["test1"]))
ok &= sql(f"select count(*) from notifications where recipient_id='{uid['test3']}' and reference_id='{doc}'") == "1"
check("G36-2", ok)

# ── G36-3: Can edit renames; the history names the actor ──
s1, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/entries/{entry}", {"level": "EDIT"})
s2, _ = req(tok["test3"], "PATCH", f"/documents/{doc}", {"title": "G36 renamed by test3"})
h = js(req(tok["test6"], "GET", f"/documents/{doc}/history")[1])
ok = s1 == 200 and s2 == 200 and h[0]["action"] == "RENAMED" and h[0]["actorId"] == uid["test3"]
ok &= [e["action"] for e in h][:4] == ["RENAMED", "ACCESS_CHANGED", "SHARED", "CREATED"]
check("G36-3", ok, ", ".join(e["action"] for e in h))

# ── G36-4: versions and restore ──
s, b = upload(tok["test3"], "G36 v2 content", {"changeNotes": "Figures updated", "_path": f"/documents/{doc}/versions", "_name": "paper-v2.txt"})
vers = js(req(tok["test6"], "GET", f"/documents/{doc}/versions")[1])
c1 = req(tok["test6"], "GET", f"/documents/{doc}/content?version=1")[1]
c2 = req(tok["test6"], "GET", f"/documents/{doc}/content")[1]
sr, br = req(tok["test3"], "POST", f"/documents/{doc}/versions/1/restore")
c3 = req(tok["test6"], "GET", f"/documents/{doc}/content")[1]
ok = (s == 200 and len(vers) == 2 and vers[0]["versionNumber"] == 2 and vers[0]["createdById"] == uid["test3"]
      and c1 == b"G36 v1 content" and c2 == b"G36 v2 content" and sr == 200 and js(br)["currentVersion"] == 3
      and c3 == b"G36 v1 content")
check("G36-4", ok, f"versions={[v['versionNumber'] for v in vers]} restore={sr}")

# ── G36-5: general access and confidentiality ──
s1, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/general", {"generalAccess": "ORGANISATION", "level": "VIEW"})
ok = s1 == 200 and doc in listed(tok["test11"]) and doc in listed(tok["admin"])
ok &= code(req(tok["test6"], "PATCH", f"/documents/{doc}", {"isConfidential": True})[1]) == "DOCUMENT_CONFIDENTIAL_ORG_WIDE"
s2, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/general", {"generalAccess": "BOARD", "level": "VIEW", "boardId": NRC})
ok &= s2 == 200 and doc in listed(tok["test1"]) and doc not in listed(tok["test11"]) and doc not in listed(tok["admin"])
s3, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/general", {"generalAccess": "RESTRICTED", "level": "VIEW"})
ok &= s3 == 200 and doc not in listed(tok["test1"])
check("G36-5", ok)

# ── G36-6: AI access switch and who may grant it ──
ok = code(req(tok["test3"], "PUT", f"/documents/{doc}/sharing/ai", {"aiGrantPolicy": "ANYONE_WITH_ACCESS"})[1]) == "DOCUMENT_SHARE_DENIED"
s1, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/entries/{entry}", {"level": "VIEW"})
ok &= code(req(tok["test3"], "PUT", f"/documents/{doc}/sharing/ai", {"aiAccess": False})[1]) == "DOCUMENT_AI_GRANT_DENIED"
s2, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/ai", {"aiAccess": False})
ok &= s2 == 200 and sql(f"select ai_access from documents where id='{doc}'") == "f"
ok &= js(req(tok["test3"], "GET", f"/documents/readable?ids={doc}")[1])["ids"] == [doc]   # the person still reads it
s3, _ = req(tok["test6"], "PUT", f"/documents/{doc}/sharing/ai", {"aiAccess": True})
check("G36-6", ok and s3 == 200)

# ── G36-7: remove, audit ──
s, _ = req(tok["test6"], "DELETE", f"/documents/{doc}/sharing/entries/{entry}")
ok = s == 200 and doc not in listed(tok["test3"]) and code(req(tok["test3"], "GET", f"/documents/{doc}")[1]) == "DOCUMENT_ACCESS_DENIED"
n = sql(f"select count(*) from audit_logs where entity_type='Document' and entity_id='{doc}' and action='PERMISSION_CHANGE'")
ok &= int(n) >= 8
check("G36-7", ok, f"audit rows={n}")

# ── G36-8: a meeting's paper reaches its participants ──
mt = sql("select id from meetings where status='SCHEDULED' and board_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa' and is_deleted=false limit 1")
s, b = upload(tok["test6"], "G36 agenda paper", {"title": "G36 agenda paper", "sourceType": "MEETING", "sourceId": mt})
mdoc = js(b)["id"]
ok = s == 201 and mdoc in listed(tok["test3"]) and mdoc in listed(tok["test11"]) and mdoc not in listed(tok["test9"])
inh = js(req(tok["test3"], "GET", f"/documents/{mdoc}/sharing")[1])["inherited"]
ok &= inh and inh[0]["kind"] == "MEETING"
check("G36-8", ok, f"meeting={mt} doc={mdoc}")

# ── G36-9: existing documents after V38 ──
seeded = sql("select count(*) from documents where owner_id is null and general_access='ORGANISATION' and is_deleted=false")
own = sql("select count(*) from documents d where d.created_by ~* '^[0-9a-f-]{36}$' and d.owner_id::text = d.created_by")
noversion = sql("select count(*) from documents d where not exists (select 1 from document_versions v where v.document_id=d.id)")
nohistory = sql("select count(*) from documents d where not exists (select 1 from document_events e where e.document_id=d.id)")
conf = sql("select general_access from documents where id='aa00000b-0001-0000-0000-000000000002'")
ok = int(seeded) > 0 and noversion == "0" and nohistory == "0" and conf in ("RESTRICTED", "BOARD")
ok &= "aa00000b-0001-0000-0000-000000000001" in listed(tok["test3"])
check("G36-9", ok, f"seeded-org={seeded} owned={own} conf={conf}")

# ── G36-10: tenant admin transfers only a gone owner's document ──
ok = code(req(tok["admin"], "POST", f"/documents/{doc}/transfer-ownership", {"newOwnerId": uid["admin"]})[1]) == "OWNERSHIP_TRANSFER_DENIED"
ownerless = js(req(tok["admin"], "GET", "/documents/ownerless")[1])
ok &= any(o["id"] == "aa00000b-0001-0000-0000-000000000002" for o in ownerless)
ok &= code(req(tok["test3"], "GET", "/documents/ownerless")[1]) == "OWNERSHIP_TRANSFER_DENIED"
check("G36-10", ok, f"ownerless={len(ownerless)}")

# ── Draft meetings ──
start = (datetime.now() + timedelta(days=20)).replace(microsecond=0).isoformat()
num = "G36-" + uuid.uuid4().hex[:5]
s, b = req(tok["test6"], "POST", "/meetings", {"titleAr": "مسودة G36", "titleEn": "G36 draft", "meetingNumber": num,
                                              "startTime": start, "meetingType": "PHYSICAL", "quorumRequired": 1, "boardId": NRC})
mid = js(b)["id"]


def sees(u):
    lists = mid in req(tok[u], "GET", "/meetings?size=500")[1].decode()
    detail = req(tok[u], "GET", f"/meetings/{mid}")[0] == 200
    sub = req(tok[u], "GET", f"/meetings/{mid}/agenda-items")[0] != 404
    search = mid in req(tok[u], "GET", f"/meetings/search?number={num}")[1].decode()
    cal = mid in req(tok[u], "GET", f"/meetings/calendar?from={start[:10]}&to={start[:10]}")[1].decode()
    vals = {lists, detail, sub, search, cal}
    return vals.pop() if len(vals) == 1 else None


ok = s == 201 and sees("test6") is True and sees("test5") is True
ok &= sees("test1") is False and sees("test3") is False and sees("admin") is False
check("G36-11", ok, f"draft={mid}")


def drafts(u):
    return js(req(tok[u], "GET", "/meetings/stats")[1])["byStatus"]["DRAFT"], js(req(tok[u], "GET", "/dashboard")[1])["meetings"]["draft"]


d6, d3 = drafts("test6"), drafts("test3")
check("G36-12", d6[0] >= d3[0] + 1 and d6[1] >= d3[1] + 1, f"test6 stats/dash={d6} test3={d3}")

ok = code(req(tok["test5"], "POST", f"/meetings/{mid}/shares", {"userIds": [uid["test3"]]})[1]) == "MEETING_SHARE_DENIED"
ok &= req(tok["test3"], "POST", f"/meetings/{mid}/shares", {"userIds": [uid["test3"]]})[0] == 404
s, b = req(tok["test6"], "POST", f"/meetings/{mid}/shares", {"userIds": [uid["test3"]]})
ok &= s == 200 and js(b)[0]["userId"] == uid["test3"] and sees("test3") is True and sees("test1") is False
ok &= sql(f"select count(*) from notifications where recipient_id='{uid['test3']}' and reference_id='{mid}'") == "1"
s, b = req(tok["test6"], "DELETE", f"/meetings/{mid}/shares/{uid['test3']}")
ok &= s == 200 and js(b) == [] and sees("test3") is False
ok &= int(sql(f"select count(*) from audit_logs where entity_type='Meeting' and entity_id='{mid}' and action='PERMISSION_CHANGE'")) == 2
check("G36-13", ok)

st, b = req(tok["test6"], "POST", f"/meetings/{mid}/invitations/send", {"sendEmail": False, "sendSms": False, "sendInPlatform": True})
check("G36-14", st == 409 and code(b) == "MEETING_IS_DRAFT", f"{st} {code(b)}")

sql(f"update meetings set status='SCHEDULED' where id='{mid}'")
ok = sees("test3") is True and sees("admin") is True
ok &= code(req(tok["test6"], "POST", f"/meetings/{mid}/shares", {"userIds": [uid["test3"]]})[1]) == "MEETING_NOT_DRAFT"
check("G36-15", ok)
sql(f"update meetings set is_deleted=true where id='{mid}'")

failed = [c for c, o in results if not o]
print("SUMMARY", len(results) - len(failed), "passed,", len(failed), "failed", failed)
sys.exit(1 if failed else 0)
