#!/usr/bin/env python3
"""Live permission soak for the local BoardHub stack (authorisation step 5).

Standard library only. Run it from boardhub-infra against a running docker-compose.dev.yml stack:

    python3 scripts/authz-soak.py --bodyless          # review the handlers the sweep would run bodyless
    python3 scripts/authz-soak.py                     # full soak, report on stdout
    python3 scripts/authz-soak.py --users test6,test11 --modules USERS,SETTINGS

What it does:
  1. Scans the API source (../boardhub/src/main/java) for every @RequiresPermission handler:
     verb, full path pattern, module, anyOf, record rule, body / multipart / path variables.
  2. Logs in as admin/P@ssw0rd and test1..test11/test@123 in tenant acme and reads GET /api/me.
     Each user's permissions must equal the union of the role catalog
     (SystemRoleCatalog.java / PermissionCatalog.java) over the roles /me reports; a platform admin
     must hold every code. A difference means the live role_permissions drifted (FAIL).
  3. Sweeps every gated handler as every user with a deliberately malformed body (`{"__soak":`,
     or one multipart part named __soak) and a fresh random UUID per path variable, so the gate runs
     and the request then fails with 400/404. Handlers with neither a body nor a path variable are
     skipped (they would act on the caller's own data), and so is AiSettingsController#test, a known
     no-op that calls ai-services. A 2xx on a non-GET row is SIDE_EFFECT (FAIL). Use --bodyless to
     review the handlers that run with a random id and no body before the first run.
  4. Reads `docker logs --since <start> boardhub-api` and parses AUTHZ_DENY / AUTHZ_SHADOW_DENY /
     AUTHZ_SHADOW_ERROR lines.
  5. Checks, per request that reached the gate: a line exists exactly when the user is neither a
     platform admin nor holds any anyOf code (record rules cannot match a random id). ENFORCE modules
     must answer 403 code PERMISSION_DENIED for such a request; URL-rule refusals (403 without a
     `code`) must log nothing. Any 5xx fails the run: a malformed request is owed a 4xx.
  6. Classifies each deny of a single-role user against the reviewed baseline
     (../boardhub/src/test/resources/authz/divergence-baseline.tsv): INTENDED, PER_RECORD,
     OPEN_QUESTION, or UNCLASSIFIED. Handlers with a record rule (minutes approve, sign-delegation
     revoke/delete) are decided per record and are not in the baseline; their denies on a random id are
     counted as rrule, not classified. Multi-role users (admin, test8) are only checked by rule 5; their
     denies are informational.
  7. Prints a per-module table and a verdict: QUIET (every would-be refusal is INTENDED, no mismatch,
     no side effect, no shadow error, no 5xx) or BLOCKED (with the reason).

Exit code: 0 when nothing FAILs (BLOCKED modules alone do not fail the run; they are the answer),
1 on any drift, mismatch, SIDE_EFFECT, UNCLASSIFIED deny, AUTHZ_SHADOW_ERROR or 5xx, 2 on a
setup error (stack down, login refused, source not found).

It never changes the tenant admin mode and runs no happy-path flows: the only requests it sends are
logins, GET /me and the sweep. Since F46 (batch 19) the assistant calls the API as the person who
asked (a delegated token), so its writes meet the gate as that person and their AUTHZ_ lines end
via=assistant; the sweep's own requests are direct (via=-). The verdict therefore covers assistant
traffic too. AUTHZ_ lines from other traffic in the window are counted per module: a module with
via=assistant lines, or with service-account lines (serviceAccount=true, refused in every mode since
batch 19), gets a note after its verdict so it can be read before calling the module quiet.
"""

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BOARDHUB = os.path.normpath(os.path.join(HERE, "..", "..", "boardhub"))

# Seeded users in acme (boardhub/src/main/resources/data-postgres.sql, USER ROLE ASSIGNMENTS).
# Only used to warn when a tester has changed a seeded user's roles; /me is what the checks use.
SEED_USERS = [("admin", "P@ssw0rd")] + [("test%d" % i, "test@123") for i in range(1, 12)]
SEED_ROLES = {
    "admin": {"TENANT_ADMIN", "BOARD_MEMBER"},  # plus users.platform_admin = true
    "test1": {"BOARD_MEMBER"}, "test2": {"BOARD_MEMBER"}, "test3": {"BOARD_MEMBER"},
    "test4": {"BOARD_MEMBER"}, "test5": {"BOARD_MEMBER"}, "test6": {"BOARD_SECRETARY"},
    "test7": {"GUEST"}, "test8": {"TENANT_ADMIN", "SYSTEM_ADMIN"}, "test9": {"BOARD_SECRETARY"},
    "test10": {"BOARD_MEMBER"}, "test11": {"AUDITOR"},
}
FIRST_ROLE_PERSONAS = {"BOARD_MEMBER", "BOARD_SECRETARY", "AUDITOR", "GUEST", "SYSTEM_ADMIN"}
MODULES = ["MEETINGS", "AGENDA", "MINUTES", "DECISIONS", "TASKS", "DOCUMENTS", "VOTING", "COMMITTEES",
           "BOARDS", "USERS", "ROLES", "SETTINGS", "REPORTS", "AUDIT"]
# Known no-ops: they run with any input, write nothing, and may answer 2xx or 5xx.
KNOWN_NOOPS = {"AiSettingsController#test"}
MALFORMED_JSON = b'{"__soak":'


# ── 1. Inventory from the API source ──────────────────────────────────────────────────────────

def _balanced(text, start):
    """text[start] is '('; return the index just past its matching ')'."""
    depth, i, in_str = 0, start, None
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == in_str:
                in_str = None
        elif c in "\"'":
            in_str = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced parentheses at %d" % start)


def _mapping_path(args):
    """First string literal of a mapping annotation's arguments, '' when there is none."""
    if args is None:
        return ""
    m = re.search(r'(?:\b(?:value|path)\s*=\s*)?\{?\s*"([^"]*)"', args)
    return m.group(1) if m else ""


def _join(base, sub):
    path = "/" + "/".join(p for p in (base.strip("/"), sub.strip("/")) if p)
    return path if path != "" else "/"


def scan_gated_handlers(src_root):
    rows = []
    for dirpath, _, files in os.walk(src_root):
        for name in files:
            if not name.endswith(".java") or " " in name:  # skip Finder " 2.java" copies
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            if "@RequiresPermission(" not in text:
                continue
            cls = re.search(r"\bclass\s+(\w+)", text)
            if not cls:
                continue
            head = text[:cls.start()]
            base = ""
            cm = re.search(r"@RequestMapping\s*(\()?", head)
            if cm and cm.group(1):
                base = _mapping_path(head[cm.end(1) - 1:_balanced(head, cm.end(1) - 1)])
            for am in re.finditer(r"@RequiresPermission\s*\(", text):
                a_end = _balanced(text, am.end() - 1)
                ann = text[am.end():a_end - 1]
                decl = re.compile(r"\b(?:public|protected|private)\s+[\w<>\[\],.?\s]+?\s(\w+)\s*\(").search(text, a_end)
                if not decl:
                    continue
                block = text[a_end:decl.start()]
                params = text[decl.end() - 1:_balanced(text, decl.end() - 1)]
                mm = re.search(r"@(Get|Post|Put|Patch|Delete)Mapping\b\s*(\()?", block)
                if not mm:
                    raise SystemExit("no mapping annotation for %s#%s in %s" % (cls.group(1), decl.group(1), path))
                margs = None
                if mm.group(2):
                    margs = block[mm.end(2) - 1:_balanced(block, mm.end(2) - 1)]
                module = re.search(r"AuthzModule\.(\w+)", ann).group(1)
                any_of_m = re.search(r"anyOf\s*=\s*(\{[^}]*\}|\"[^\"]*\")", ann)
                any_of = re.findall(r'"([^"]+)"', any_of_m.group(1))
                rr = re.search(r"recordRule\s*=\s*([\w.\"]+)", ann)
                pattern = _join(base, _mapping_path(margs))
                multipart = bool(margs and "MULTIPART" in margs) or "MultipartFile" in params \
                    or re.search(r"@(?:[\w.]+\.)?RequestPart\b", params) is not None
                rows.append({
                    "verb": mm.group(1).upper(),
                    "pattern": pattern,
                    "module": module,
                    "anyOf": any_of,
                    "handler": "%s#%s" % (cls.group(1), decl.group(1)),
                    "recordRule": rr.group(1) if rr else "",
                    "body": re.search(r"@(?:[\w.]+\.)?RequestBody\b", params) is not None or multipart,
                    "multipart": multipart,
                    "pathVars": re.findall(r"\{(\w+)[^}]*\}", pattern),
                })
    rows.sort(key=lambda r: (r["module"], r["pattern"], r["verb"]))
    return rows


# ── 2. Role catalog from the API source ────────────────────────────────────────────────────────

def load_catalog(src_root):
    svc = os.path.join(src_root, "tech", "platform", "identity", "service")
    with open(os.path.join(svc, "PermissionCatalog.java"), encoding="utf-8") as f:
        pc = f.read()
    m = re.search(r"ALL\s*=.*?List\.of\((.*?)\)\)\);", pc, re.S)
    all_codes = re.findall(r'"([a-z_]+\.[a-z_]+)"', m.group(1))
    with open(os.path.join(svc, "SystemRoleCatalog.java"), encoding="utf-8") as f:
        src = f.read()
    roles = {}
    m = re.search(r"TENANT_ADMIN_ADMIN_ONLY\s*=\s*set\((.*?)\);", src, re.S)
    admin_only = set(re.findall(r'"([a-z_]+\.[a-z_]+)"', m.group(1)))
    for rm in re.finditer(r"new SystemRole\(\s*(TENANT_ADMIN|\"(\w+)\")", src):
        code = "TENANT_ADMIN" if rm.group(1) == "TENANT_ADMIN" else rm.group(2)
        start = rm.end()
        nxt = src.find("new SystemRole(", start)
        chunk = src[start:nxt if nxt != -1 else len(src)]
        if "PermissionCatalog.ALL" in chunk.split("set(")[0]:
            roles[code] = set(all_codes)
        else:
            roles[code] = set(re.findall(r'"([a-z_]+\.[a-z_]+)"', chunk))
    if len(all_codes) < 50 or "BOARD_MEMBER" not in roles or not admin_only:
        raise SystemExit("could not parse the role catalog under %s" % svc)
    return set(all_codes), roles, admin_only


def load_baseline(path):
    base = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            persona, direction, verb, pattern, handler, clazz = line.rstrip("\n").split("\t")[:6]
            if direction == "TIGHTEN":
                base[(persona, verb, pattern)] = clazz
    return base


# ── HTTP ──────────────────────────────────────────────────────────────────────────────────────

def http(method, url, tenant, token=None, body=None, content_type=None, timeout=30):
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("X-Tenant-Slug", tenant)
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def json_or_none(raw):
    try:
        return json.loads(raw.decode("utf-8") or "null")
    except (ValueError, UnicodeDecodeError):
        return None


def login(base, tenant, user, password):
    status, raw = http("POST", base + "/auth/login", tenant,
                       body=json.dumps({"identifier": user, "password": password}).encode(),
                       content_type="application/json")
    data = json_or_none(raw) or {}
    if status != 200 or not data.get("accessToken"):
        raise RuntimeError("login %s -> %s %s" % (user, status, raw[:200]))
    return data["accessToken"]


def multipart_body():
    boundary = "soak" + uuid.uuid4().hex
    body = ("--%s\r\nContent-Disposition: form-data; name=\"__soak\"\r\n\r\nx\r\n--%s--\r\n"
            % (boundary, boundary)).encode()
    return body, "multipart/form-data; boundary=" + boundary


# Since batch 21 a URL-rule 403 carries a code like every other error (SecurityConfig's
# accessDeniedHandler: FORBIDDEN, "Access denied"); before that it had no code at all.
URL_DENY_MESSAGE = "Access denied"
# An integration this stack has not configured (the external transactions system) answers 503
# UPSTREAM_UNAVAILABLE whatever the caller sends; that is the environment, not the gate.
UPSTREAM_CODES = {"UPSTREAM_UNAVAILABLE"}


def classify_response(status, raw):
    """URL_DENY: Spring Security's URL-rule 403 (no `code`, or FORBIDDEN "Access denied" since batch 21).
    GATE_DENY: 403 PERMISSION_DENIED. SERVICE_DENY: any other 403 with a code (it passed the gate).
    UPSTREAM: 503 from an integration this stack does not configure. Otherwise the status class."""
    data = json_or_none(raw)
    code = data.get("code") if isinstance(data, dict) else None
    if status == 403:
        if code == "PERMISSION_DENIED":
            return "GATE_DENY"
        if code is None or (code == "FORBIDDEN" and data.get("message") == URL_DENY_MESSAGE):
            return "URL_DENY"
        return "SERVICE_DENY"
    if status == 503 and code in UPSTREAM_CODES:
        return "UPSTREAM"
    if status == 401:
        return "UNAUTHENTICATED"
    if 200 <= status < 300:
        return "2XX"
    if status >= 500:
        return "5XX"
    return "4XX"


# ── Logs ──────────────────────────────────────────────────────────────────────────────────────

LINE_RE = re.compile(r"\b(AUTHZ_DENY|AUTHZ_SHADOW_DENY|AUTHZ_SHADOW_ERROR)\b(.*)")
KV_RE = re.compile(r"(\w+)=(\[[^\]]*\]|\S+)")


def docker_logs(container, since):
    out = subprocess.run(["docker", "logs", "--since", since, container],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if out.returncode != 0:
        raise RuntimeError("docker logs %s failed: %s" % (container, out.stdout[:300]))
    return out.stdout.decode("utf-8", "replace").splitlines()


def parse_authz_lines(lines):
    found = []
    for line in lines:
        m = LINE_RE.search(line)
        if m:
            kv = dict(KV_RE.findall(m.group(2)))
            kv["kind"] = m.group(1)
            found.append(kv)
    return found


def last_modes_line(container):
    try:
        lines = docker_logs(container, "87600h")
    except RuntimeError:
        return None
    modes = [l for l in lines if "AUTHZ_MODES" in l]
    return modes[-1].strip() if modes else None


# ── Main ──────────────────────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(
        description="Live permission soak: /me vs the role catalog, a write-free sweep of every gated "
                    "handler per seeded user, AUTHZ_ log lines, and a QUIET/BLOCKED verdict per module.",
        epilog="Review --bodyless before the first run. Exit 0 = no failure, 1 = failure, 2 = setup error.")
    ap.add_argument("--base", default="http://localhost:8080/api",
                    help="API base URL incl. the /api context path (default: %(default)s, the dev compose port)")
    ap.add_argument("--tenant", default="acme", help="X-Tenant-Slug (default: %(default)s)")
    ap.add_argument("--boardhub", default=DEFAULT_BOARDHUB,
                    help="path to the boardhub (API) repo, for the source scan and the baseline "
                         "(default: %(default)s)")
    ap.add_argument("--container", default="boardhub-api", help="API container name (default: %(default)s)")
    ap.add_argument("--users", help="comma list of seeded usernames to use (default: admin,test1..test11)")
    ap.add_argument("--modules", help="comma list of modules to sweep (default: all 14)")
    ap.add_argument("--list", action="store_true", help="print the gated-handler inventory and exit")
    ap.add_argument("--bodyless", action="store_true",
                    help="print the handlers the sweep sends without a body (random path ids only), "
                         "and the ones it skips, then exit")
    ap.add_argument("--no-sweep", action="store_true", help="only log in and check /me against the catalog")
    ap.add_argument("--out", help="also write the report (JSON) to this file")
    args = ap.parse_args()

    src = os.path.join(args.boardhub, "src", "main", "java")
    baseline_path = os.path.join(args.boardhub, "src", "test", "resources", "authz", "divergence-baseline.tsv")
    if not os.path.isdir(src):
        print("API source not found at %s (use --boardhub)" % src, file=sys.stderr)
        return 2
    rows = scan_gated_handlers(src)
    unscoped = [r for r in rows if not r["body"] and not r["pathVars"] and r["verb"] != "GET"]
    skip = {r["handler"] for r in unscoped} | KNOWN_NOOPS

    if args.list:
        print("verb\tpattern\tmodule\tanyOf\thandler\trecordRule\tbody\tmultipart")
        for r in rows:
            print("\t".join([r["verb"], r["pattern"], r["module"], "|".join(r["anyOf"]), r["handler"],
                             r["recordRule"] or "-", str(r["body"]).lower(), str(r["multipart"]).lower()]))
        print("# %d gated handlers" % len(rows), file=sys.stderr)
        return 0
    if args.bodyless:
        print("# Sent WITHOUT a body, only random path ids. Each must answer 404 for an unknown id;")
        print("# check the service code of any you are unsure of before the first live run.")
        for r in rows:
            if not r["body"] and r["pathVars"] and r["verb"] != "GET" and r["handler"] not in skip:
                print("%-6s %-70s %-10s %s" % (r["verb"], r["pattern"], r["module"], r["handler"]))
        print("# SKIPPED by the sweep (no body and no path variable, or a known no-op):")
        for r in rows:
            if r["handler"] in skip:
                print("%-6s %-70s %-10s %s" % (r["verb"], r["pattern"], r["module"], r["handler"]))
        return 0

    all_codes, catalog, admin_only = load_catalog(src)
    baseline = load_baseline(baseline_path) if os.path.exists(baseline_path) else {}
    if not baseline:
        print("WARN: no baseline at %s; every deny will be UNCLASSIFIED" % baseline_path)
    modules = set(MODULES) if not args.modules else {m.strip().upper() for m in args.modules.split(",")}
    unknown = modules - set(MODULES)
    if unknown:
        print("unknown module(s): %s" % ", ".join(sorted(unknown)), file=sys.stderr)
        return 2
    wanted = None if not args.users else {u.strip() for u in args.users.split(",")}
    users = [(u, p) for u, p in SEED_USERS if wanted is None or u in wanted]

    failures, warnings = [], []
    start = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    print("authz soak  base=%s tenant=%s start=%s handlers=%d" % (args.base, args.tenant, start, len(rows)))
    print("boot line: %s" % (last_modes_line(args.container) or "(no AUTHZ_MODES line found)"))

    # ── /me vs catalog ──
    sessions = {}
    for user, password in users:
        try:
            token = login(args.base, args.tenant, user, password)
        except (RuntimeError, urllib.error.URLError) as e:
            print("setup error: %s" % e, file=sys.stderr)
            return 2
        status, raw = http("GET", args.base + "/me", args.tenant, token)
        me = json_or_none(raw)
        if status != 200 or not isinstance(me, dict):
            print("setup error: GET /me as %s -> %s" % (user, status), file=sys.stderr)
            return 2
        roles = set(me.get("roles") or [])
        perms = set(me.get("permissions") or [])
        platform = bool(me.get("platformAdmin"))
        mode = me.get("tenantAdminMode") or "FULL"
        if roles != SEED_ROLES.get(user, roles):
            warnings.append("%s holds %s, the seed gives %s" % (user, sorted(roles), sorted(SEED_ROLES[user])))
        if platform:
            expected = set(all_codes)
        else:
            expected, unknown_roles = set(), []
            for r in roles:
                if r == "TENANT_ADMIN":
                    expected |= admin_only if mode == "ADMIN_ONLY" else set(all_codes)
                elif r in catalog:
                    expected |= catalog[r]
                else:
                    unknown_roles.append(r)
            if unknown_roles:
                warnings.append("%s holds non-catalog role(s) %s; /me not compared" % (user, unknown_roles))
                expected = None
        if expected is not None and expected != perms:
            failures.append("DRIFT %s roles=%s: missing %s, extra %s" % (
                user, sorted(roles), sorted(expected - perms) or "-", sorted(perms - expected) or "-"))
        if platform or len(roles) > 1:
            persona = None
        elif not roles:
            persona = "NO_ROLE"
        else:
            (only,) = roles
            persona = only if only in FIRST_ROLE_PERSONAS else (
                "TENANT_ADMIN_" + mode if only == "TENANT_ADMIN" else None)
        sessions[user] = {"token": token, "id": (me.get("user") or {}).get("id"), "roles": roles,
                          "perms": perms, "platform": platform, "persona": persona,
                          "modes": me.get("authzModes") or {}}
        print("  %-7s roles=%-36s persona=%-24s perms=%d%s" % (
            user, ",".join(sorted(roles)) or "-", persona or "(multi-role, info only)", len(perms),
            " platformAdmin" if platform else ""))

    modes = next(iter(sessions.values()))["modes"] if sessions else {}
    print("modes (GET /me authzModes): %s" % (
        " ".join("%s=%s" % (m, modes.get(m, "?")) for m in MODULES) or "(none: API older than batch 17?)"))
    if args.no_sweep:
        return report_and_exit(failures, warnings, None, args)

    # ── Sweep ──
    requests = []
    swept_rows = [r for r in rows if r["module"] in modules and r["handler"] not in skip]
    print("sweeping %d handlers x %d users ..." % (len(swept_rows), len(sessions)))
    for user, s in sessions.items():
        for r in swept_rows:
            url = args.base + re.sub(r"\{\w+[^}]*\}", lambda _: str(uuid.uuid4()), r["pattern"])
            body, ctype = None, None
            if r["verb"] != "GET" and r["body"]:
                body, ctype = multipart_body() if r["multipart"] else (MALFORMED_JSON, "application/json")
            status, raw = http(r["verb"], url, args.tenant, s["token"], body, ctype)
            requests.append({"user": user, "row": r, "status": status, "kind": classify_response(status, raw)})
    time.sleep(2)

    try:
        lines = parse_authz_lines(docker_logs(args.container, start))
    except (RuntimeError, FileNotFoundError) as e:
        print("setup error: %s (the log checks need docker)" % e, file=sys.stderr)
        return 2
    by_key = {}
    for ln in lines:
        by_key.setdefault((ln.get("userId"), ln.get("method"), ln.get("path")), []).append(ln)
    for ln in lines:
        if ln["kind"] == "AUTHZ_SHADOW_ERROR":
            failures.append("AUTHZ_SHADOW_ERROR module=%s path=%s error=%s" % (
                ln.get("module"), ln.get("path"), ln.get("error")))

    stats = {m: {"requests": 0, "url_deny": 0, "gate_deny": 0, "intended": 0, "per_record": 0,
                 "open_question": 0, "unclassified": 0, "info": 0, "record_rule": 0, "mismatch": 0, "side_effect": 0,
                 "err5xx": 0} for m in MODULES}
    used = set()
    for q in requests:
        r, s, user = q["row"], sessions[q["user"]], q["user"]
        st = stats[r["module"]]
        st["requests"] += 1
        enforce = modes.get(r["module"]) == "ENFORCE"
        key = (s["id"], r["verb"], r["pattern"])
        got = by_key.get(key, [])
        if got:
            used.add(key)
        missing = not s["platform"] and not (s["perms"] & set(r["anyOf"]))
        where = "%s %s %s as %s" % (r["verb"], r["pattern"], r["handler"], user)
        if q["kind"] == "UNAUTHENTICATED":
            failures.append("401 %s (token expired or tenant mismatch?)" % where)
            continue
        if q["kind"] == "URL_DENY":
            st["url_deny"] += 1
            if got:
                st["mismatch"] += 1
                failures.append("MISMATCH URL-denied but logged: %s" % where)
            continue
        if q["kind"] == "2XX" and r["verb"] != "GET" and r["handler"] not in KNOWN_NOOPS:
            st["side_effect"] += 1
            failures.append("SIDE_EFFECT %d %s" % (q["status"], where))
        if q["kind"] == "UPSTREAM":
            warnings.append("UPSTREAM 503 (integration not configured here): %s" % where)
        if q["kind"] == "5XX":
            # Every sweep request is malformed or names an unknown id, so the API owes a 4xx. Uploads with
            # no file part answered 500 until batch 17 (now 400 MISSING_PART / BAD_MULTIPART).
            st["err5xx"] += 1
            failures.append("5XX %d %s%s" % (q["status"], where,
                                             " (ENFORCE module: the gate fails closed?)" if enforce else ""))
        if q["kind"] == "GATE_DENY":
            st["gate_deny"] += 1
        if missing != bool(got):
            st["mismatch"] += 1
            failures.append("MISMATCH expected %s line, found %d: %s" % ("a" if missing else "no", len(got), where))
        if missing and enforce and q["kind"] != "GATE_DENY":
            st["mismatch"] += 1
            failures.append("MISMATCH ENFORCE module answered %d, not 403 PERMISSION_DENIED: %s" % (q["status"], where))
        if not missing and q["kind"] == "GATE_DENY":
            st["mismatch"] += 1
            failures.append("MISMATCH refused although the user holds %s: %s" % ("|".join(r["anyOf"]), where))
        if got and not enforce and any(ln["kind"] == "AUTHZ_DENY" for ln in got):
            failures.append("MISMATCH AUTHZ_DENY on a %s module: %s" % (modes.get(r["module"]), where))
        if missing:
            if s["persona"] is None:
                st["info"] += 1
                continue
            if r["recordRule"]:
                # Decided per record (PermissionDivergenceMatrixTest leaves these out of the baseline);
                # a random id is never the caller's record, so a line here is expected.
                st["record_rule"] += 1
                continue
            clazz = baseline.get((s["persona"], r["verb"], r["pattern"]))
            if clazz == "INTENDED":
                st["intended"] += 1
            elif clazz == "PER_RECORD":
                st["per_record"] += 1
            elif clazz == "OPEN_QUESTION":
                st["open_question"] += 1
            else:
                st["unclassified"] += 1
                failures.append("UNCLASSIFIED %s persona=%s needs %s" % (where, s["persona"], "|".join(r["anyOf"])))

    other = [ln for ln in lines if (ln.get("userId"), ln.get("method"), ln.get("path")) not in used
             and ln["kind"] != "AUTHZ_SHADOW_ERROR"]
    return report_and_exit(failures, warnings, (stats, modes, other, len(requests)), args)


def assistant_note(module, other):
    """The note after a module's verdict: AUTHZ_ lines from traffic outside the sweep that came through
    the assistant (via=assistant) or from a service account (serviceAccount=true). Since F46 the
    assistant acts as the person, so its lines are ordinary would-be refusals of that person; they are
    shown so a module is not called quiet while the assistant is being refused in it. Empty when none."""
    via = sum(1 for ln in other if ln.get("module") == module and ln.get("via") == "assistant")
    svc = sum(1 for ln in other if ln.get("module") == module and ln.get("serviceAccount") == "true")
    parts = []
    if via:
        parts.append("%d via=assistant line%s" % (via, "" if via == 1 else "s"))
    if svc:
        parts.append("%d service-account line%s" % (svc, "" if svc == 1 else "s"))
    return "  [%s in the window]" % ", ".join(parts) if parts else ""


def report_and_exit(failures, warnings, sweep, args):
    report = {"failures": failures, "warnings": warnings}
    if sweep:
        stats, modes, other, total = sweep
        print()
        print("%-10s %-7s %5s %5s %5s %5s %5s %5s %5s %5s %5s %5s %5s  %s" % (
            "module", "mode", "reqs", "url", "gate", "int", "perR", "openQ", "rrule", "uncl", "info", "mism",
            "side", "verdict"))
        verdicts = {}
        for m in MODULES:
            st = stats[m]
            if not st["requests"]:
                continue
            why = []
            for k, label in (("unclassified", "UNCLASSIFIED"), ("per_record", "PER_RECORD"),
                             ("open_question", "OPEN_QUESTION"), ("mismatch", "MISMATCH"),
                             ("side_effect", "SIDE_EFFECT"), ("err5xx", "5XX")):
                if st[k]:
                    why.append(label)
            verdict = "BLOCKED (%s)" % ",".join(why) if why else "QUIET"
            verdict += assistant_note(m, other)
            verdicts[m] = verdict
            print("%-10s %-7s %5d %5d %5d %5d %5d %5d %5d %5d %5d %5d %5d  %s" % (
                m, modes.get(m, "?"), st["requests"], st["url_deny"], st["gate_deny"], st["intended"],
                st["per_record"], st["open_question"], st["record_rule"], st["unclassified"], st["info"],
                st["mismatch"], st["side_effect"], verdict))
        print("columns: url = URL-rule 403 (no gate), gate = 403 PERMISSION_DENIED, int/perR/openQ = "
              "single-role denies by baseline class, rrule = denies on a record-rule handler (random id), "
              "info = denies of multi-role users, mism = mismatches, side = 2xx writes")
        print("requests: %d   AUTHZ_ lines from other traffic in the window: %d" % (total, len(other)))
        for ln in other[:20]:
            print("  other: %s module=%s %s %s userId=%s serviceAccount=%s via=%s" % (
                ln["kind"], ln.get("module"), ln.get("method"), ln.get("path"), ln.get("userId"),
                ln.get("serviceAccount"), ln.get("via", "-")))
        report.update({"stats": stats, "modes": modes, "verdicts": verdicts, "requests": total})
    if warnings:
        print("\nwarnings (%d):" % len(warnings))
        for w in warnings[:50]:
            print("  " + w)
    print("\nfailures (%d):" % len(failures))
    for f in failures[:200]:
        print("  " + f)
    print("\nRESULT: %s" % ("FAIL" if failures else "PASS"))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=1, default=sorted)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
