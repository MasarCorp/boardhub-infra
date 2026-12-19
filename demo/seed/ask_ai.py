#!/usr/bin/env python3
"""Ask the AI Agent one question as a demo user, the way the web UI does (POST /ai/assist/agent/stream),
and print the streamed answer plus any citations. Usage: python3 ask_ai.py lamar "وش آخر قرارات المجلس عن المشروع؟" ar"""
import json
import sys
import urllib.request

sys.path.insert(0, __import__("os").path.dirname(__file__))
import seed as S  # noqa: E402

who, question, lang = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "ar")
api = S.Api("http://127.0.0.1:18080/api")
tok = api.login(who)
me = api._do("GET", "/me", tok)
uid = (me.get("user") or me).get("id")
body = json.dumps({"query": question, "history": [], "current_user_id": uid, "lang": lang}).encode()
req = urllib.request.Request("http://127.0.0.1:18080/api/ai/assist/agent/stream", data=body, method="POST",
                             headers={"Authorization": f"Bearer {tok}", "X-Tenant-Slug": S.SLUG,
                                      "Content-Type": "application/json", "Accept": "text/event-stream"})
text, events = [], []
with urllib.request.urlopen(req, timeout=300) as r:
    for raw in r:
        line = raw.decode("utf-8", "replace").rstrip("\n")
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        try:
            ev = json.loads(data)
        except ValueError:
            text.append(data)
            continue
        events.append(ev)
        if isinstance(ev, dict):
            if ev.get("type") not in (None, "delta", "TEXT_MESSAGE_CONTENT"):
                continue
            for k in ("delta", "token", "text", "content"):
                if isinstance(ev.get(k), str):
                    text.append(ev[k])
                    break
print("ANSWER:\n" + "".join(text))
def find_refs(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("citations", "sources", "references", "refs") and v:
                out.append(v)
            else:
                find_refs(v, out)
    elif isinstance(o, list):
        for v in o:
            find_refs(v, out)
    return out
refs = find_refs(events, []) + [e for e in events if isinstance(e, list) and e and isinstance(e[0], dict) and "n" in e[0]]
open(__import__("os").path.join(__import__("os").path.dirname(__file__), "..", ".state", "ai-events.json"), "w").write(json.dumps(events, ensure_ascii=False, indent=1))
print("\nREFERENCES:", json.dumps(refs[-1] if refs else [], ensure_ascii=False)[:3000])
print("\nEVENT TYPES:", sorted({str(e.get("type") or e.get("event")) for e in events if isinstance(e, dict)}))
