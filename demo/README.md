# BoardHub marketing demo environment (`bhdemo`)

An isolated, resettable BoardHub stack seeded with a **fictional** organisation, for screenshots and
recordings. Everything in it is invented: the organisation, the people, the figures, the documents.

> **نسخة تجريبية — بيانات وهمية / DEMO — fictional data.** Do not enter real data.

## What it is

| | |
|---|---|
| Compose project | `bhdemo` (`demo/compose.demo.yml`), containers `bhdemo-*`, volumes `bhdemo_*`, own network |
| Code | `origin/develop` of boardhub, boardhub-ui, boardhub-ai-services, built into `bhdemo-api`, `bhdemo-ui`, `bhdemo-ai-services` |
| Tenant | `afaq`: مجموعة آفاق التنمية / Afaq Development Group (Arabic default, right to left, Asia/Riyadh) |
| Isolation | Nothing is shared with the developer stack (project `boardhub`, ports 4200/8080/…). `reset.sh` never touches it |

### URLs (all bound to 127.0.0.1)

| Service | URL |
|---|---|
| Web app | http://localhost:14200 (lands in `afaq`; no tenant field needed) |
| API | http://localhost:18080/api (Swagger: http://localhost:18080/api/swagger-ui.html) |
| AI services | http://localhost:18081 (signed requests only; health `/v1/health`) |
| MailHog (every e-mail the demo sends) | http://localhost:18025 |
| MinIO console | http://localhost:19001 (S3 API 19000) |
| Postgres | localhost:15432, db/user `magales` (dev password from the compose file) |

Redis and OpenSearch are internal only.

## The demo users

One password for every demo user: **`AfaqDemo@2026`** (demo stack only, not a real credential).
Sign in with the username. E-mails are `<username>@example.com`.

| Username | Character | Product role (system role) | Board / committee roles | UI language |
|---|---|---|---|---|
| `lamar` | لامار السالم / Lamar Al-Salem (main character) | `BOARD_SECRETARY` | Secretary of the Board and of all five committees | Arabic |
| `faisal` | د. فيصل الراشد / Dr. Faisal Al-Rashid | `BOARD_MEMBER` | Board **CHAIRMAN**; chairs the Executive Committee | Arabic |
| `abdullah` | عبدالله المنصور / Abdullah Al-Mansour (finance) | `BOARD_MEMBER` | Board member; chairs the Investment Committee; owner of the private report | Arabic |
| `james` | James Whitfield (independent) | `BOARD_MEMBER` | Board member; chairs the Audit Committee | **English** |
| `majed` | ماجد الشهري / Majed Al-Shehri | `SYSTEM_ADMIN` + `TENANT_ADMIN` (tenant admin mode `ADMIN_ONLY`) | none | Arabic |
| `reem` | ريم الدوسري / Reem Al-Dosari | `AUDITOR` | none | Arabic |
| `khalid` | خالد الزهراني / Khalid Al-Zahrani | `BOARD_MEMBER` | **VICE_CHAIRMAN**; chairs Governance | Arabic |
| `sarah` | سارة الحربي / Sarah Al-Harbi | `BOARD_MEMBER` | Board member (independent) | Arabic |
| `hind` | هند المطلق / Hind Al-Mutlaq | `BOARD_MEMBER` | Board member; chairs the Risk Committee; owns the overdue risk task | Arabic |
| `turki` | تركي السبهان / Turki Al-Sabhan | `BOARD_MEMBER` | Board member | Arabic |

The Board has **7 voting members** (faisal, khalid, abdullah, james, sarah, hind, turki), quorum 4.
Majed needs `TENANT_ADMIN` only because creating users requires it (`SecurityConfig`); the seed then
switches the tenant admin to `ADMIN_ONLY`, which strips the business permissions from that role.
Library documents ignore roles entirely, so Majed gets `403 DOCUMENT_ACCESS_DENIED` on the private report.

## What is seeded

Record IDs change on every reset; after a seed they are in `demo/.state/ids.json`. Routes:
`/meetings/<id>`, `/minutes/<id>`, `/decisions/<id>`, `/voting/<id>`, `/library` (`/library/<id>`), `/tasks`.

**Board and committees.** مجلس الإدارة / Board of Directors (`AFQ-BOD`) and five committees: لجنة المراجعة
Audit (`AFQ-AC`), لجنة الاستثمار Investment (`AFQ-IC`), اللجنة التنفيذية Executive (`AFQ-EC`), لجنة المخاطر Risk
(`AFQ-RC`), لجنة الحوكمة Governance (`AFQ-GC`), each with a chair, members and Lamar as secretary. All six
are **ACTIVE** (activated the way the board page's Activate button does it, once chair and secretary exist).
Settings → Branding carries the organisation names «مجموعة آفاق التنمية» / "Afaq Development Group"
(`PUT /settings/branding`); colours and logo stay the BoardHub defaults.

**Meetings.**

| Number | Title | When | Status |
|---|---|---|---|
| BOD-01/2026 | اجتماع مجلس الإدارة الأول لعام 2026 | 15 Mar 2026 | COMPLETED (minutes approved, fully signed) |
| BOD-02/2026 | اجتماع مجلس الإدارة الثاني لعام 2026 | 14 Jun 2026 | COMPLETED (minutes approved, fully signed) |
| BOD-03/2026 | اجتماع مجلس الإدارة الثالث لعام 2026 | 20 Sep 2026 | COMPLETED (minutes approved, signing in progress 2 of 4, chair last) |
| **BOD-04/2026** | **اجتماع مجلس الإدارة الرابع لعام 2026 / Board Meeting 04/2026** | **Tue 22 Dec 2026, 09:00** | **SCHEDULED**: 6 agenda items incl. the Phase 2 approval, invitations sent, RSVPs 5 confirmed, 1 declined (Turki, with reason), 1 pending (Hind): quorum 4 met |
| BOD-01/2027 | اجتماع مجلس الإدارة الأول لعام 2027 | 16 Feb 2027 | DRAFT |
| AC-04/2026 | Audit Committee 04/2026 | 8 Dec 2026 | COMPLETED (draft minutes UNDER_REVIEW) |
| IC-04/2026 | Investment Committee 04/2026 | 24 Nov 2026 | COMPLETED (minutes DRAFT) |
| IC-05/2026 | Investment Committee 05/2026 | 1 Dec 2026 | CANCELLED |
| RC-04/2026 | Risk Committee 04/2026 | 16 Dec 2026 | POSTPONED |
| GC-03/2026 | Governance Committee 03/2026 | 12 Oct 2026 | COMPLETED |
| EC-11/2026 | Executive Committee 11/2026 | 29 Dec 2026 | SCHEDULED |

**Strategic Expansion Project / مشروع التوسع الاستراتيجي decisions** (plus two unrelated ones from BOD-03):

| Number | From | Status |
|---|---|---|
| AFQ-BOD-2026-001 Launch of Phase 1, SAR 4.5m feasibility budget | BOD-01/2026 | COMPLETED |
| AFQ-BOD-2026-002 Feasibility study approved, PMO appointed | BOD-02/2026 | COMPLETED |
| AFQ-BOD-2026-003 Phase 2 approved in principle, condition «تقديم دراسة مخاطر محدّثة قبل اعتماد المرحلة الثانية» | BOD-02/2026 | **OVERDUE** (60%, due 30 Nov 2026), assigned to Hind |
| AFQ-BOD-2026-004 H1 interim financial statements | BOD-03/2026 | COMPLETED |
| AFQ-BOD-2026-005 Digital transformation programme | BOD-03/2026 | IN_PROGRESS |

The condition is written in the decision text, the BOD-02 minutes and an overdue task (the product has
no structured "condition" field).

**Votes.** `AFQ-V-2026-07` secret ballot on the Phase 2 agenda item of BOD-04/2026: **OPEN, no ballots**
(for "before voting" shots; results sealed). `AFQ-V-2026-05` secret ballot "2027 budget": **closed,
PASSED 5 for, 1 against, 1 abstain** (7 voters). `AFQ-V-2026-06` open, non-secret circular vote
"delegation-of-authority matrix", live results 2 for, 1 abstain.

**Documents.** Library: «التقرير المالي المحدّث — Updated Financial Report», owner Abdullah, not linked to
any meeting or board, confidential, v1 (Abdullah) and v2 (Lamar), shared **View** with Dr. Faisal and
**Edit** with Lamar; Majed, Reem and everyone else get 403. Meeting/board papers (Arabic and English PDFs):
invitation, agenda, board brief, Q3 financial report, draft risk assessment (BOD-04); approved minutes
(BOD-01, BOD-02, BOD-03); resolution AFQ-BOD-2026-003; Audit Committee draft minutes; decision follow-up
report; Audit Committee report. The PDFs are in `seed/docs/` (generated by `seed/make_docs.py`); each page
says «نسخة تجريبية — بيانات وهمية» / "DEMO — fictional data" and signatures are "demo signature" stamps.

**Tasks.** Hind: submit the updated risk assessment, due 30 Nov 2026 (**overdue**). Abdullah: updated
financial report (completed). Lamar: board pack (due 20 Dec). James: Q3 audit findings. Khalid: digital
programme. Majed: user access review (accounts only). Reem: compliance review of decision follow-up.

**Notifications and audit** come from the real actions (invitations, votes opened, signature requests,
document shared, task assigned) and land in each character's bell; the sharing changes on the private
report are in the audit log (`PERMISSION_CHANGE`) and in the document's History.

**AI Agent.** The seed pulls minutes, decisions and library documents into the afaq knowledge base
(`POST /v1/rag/ingest/magales`, signed; about 35 sources, 56 chunks). The index holds every document, and
each answer keeps only the passages the asking person may open (`GET /documents/readable`): asked about the
Updated Financial Report, Majed got no figures from it. Ask as Lamar: «وش آخر قرارات المجلس عن المشروع؟»
(`python3 seed/ask_ai.py lamar "وش آخر قرارات المجلس عن المشروع؟" ar`).

### Capturing screenshots
* Set the browser time zone to **Asia/Riyadh** (Playwright `timezoneId: 'Asia/Riyadh'`, or the OS clock).
  The app shows times in the viewer's zone: from a UTC+1 machine Board Meeting 04/2026 reads 07:00, from
  Riyadh 09:00.
* The UI language is the `EN`/`ع` toggle in the top bar, kept per browser in `localStorage['boardhub.lang']`.
  The web app does not read the user's `preferredLanguage` (it is set to `en` for James for the API and
  mobile), so in James's browser click `EN` once (or preset `boardhub.lang = en`).
* Sign in at http://localhost:14200/login with the username and the demo password.

## Real vs simulated

* Real product behaviour (through the API, business rules applied): users, boards, memberships,
  meetings and their state machine (quorum checks), agenda, invitations, RSVPs, minutes review and chair
  approval, sequential signature requests (default SIMPLE provider: a recorded click, not a cryptographic
  personal signature), secret and open ballots (cast by each member's own login), decisions, assignments,
  tasks, uploads, versions, sharing, notifications, audit entries, AI ingest.
* SQL (seed.py says which rows): the tenant's first user Majed and the `ai-service` login (a new tenant has
  no one who may create users); James's `preferred_language = en` (no API sets it); and **timestamps only**
  to put the 2026 history in a real chronology (created/approved/signed/opened/closed dates of meetings,
  attendees, approvals, minutes, signature requests and records, decisions, tasks, documents, versions,
  document events, votes and notifications about past records, which are also marked read).
* Simulated outside the product: all PDFs (generated), all figures and names.
* External sends: e-mail goes only to the demo MailHog; SMS uses the product's mock sender (logged only);
  no Teams/Zoom/Webex/Nafath/LDAP credentials exist in the afaq tenant. The AI calls the LLM and embedding
  provider configured in boardhub-infra/.env (OpenRouter) with this fictional data.

### Known limits for filming (product, not seed)
* Reem (AUDITOR) holds `audit.view`, but `GET /api/audit-logs` answers her **403** (SecurityConfig limits
  `/audit-logs/**` to TENANT_ADMIN/SUPER_ADMIN, checked on this stack) and the web audit screen under Settings
  redirects her (F197). She is not on the private report's share list, so she cannot open its History either.
  The sharing changes are visible to Majed (tenant admin) in Settings → Audit, and to Abdullah in the report's
  History. Opening and refused document reads are not audited (F196).
* A vote does not create a decision; decisions have no structured conditions (F195).
* The chair signs last only because the seed set the order (F202).
* Marking actual attendance is frontend only (HRDF P3).

## Prepare, run, reset

Prerequisites: Docker Desktop, Python 3, Maven + JDK 21 and Node 22+ on the host (image builds),
Google Chrome (only to regenerate PDFs), worktrees of origin/develop:

```bash
R=/Users/mohamedramadan/Documents/masarcorprepos   # adjust
for r in boardhub boardhub-ui boardhub-ai-services; do
  git -C $R/$r fetch origin && git -C $R/$r worktree add --detach ~/development/wt/mkt-demo-$r origin/develop
done
demo/build-images.sh          # bhdemo-api, bhdemo-ui, bhdemo-ai-services, one at a time
demo/reset.sh                 # wipe bhdemo volumes, start, seed (about 5–10 minutes)
```

* `demo/reset.sh` — tear down `bhdemo` containers **and volumes**, start everything but ai-services, seed,
  then start ai-services (it logs in as the `ai-service` account the seed creates, and backs off for an
  hour if that user is missing) and run the AI ingest, failing unless at least 30 sources are indexed.
* `demo/reset.sh --build` — rebuild the images first.
* `demo/reset.sh --seed` — keep the data and re-run the seed (idempotent: nothing is duplicated).
* Stop without wiping: `docker compose -p bhdemo -f demo/compose.demo.yml stop`.
* Regenerate PDFs: `python3 demo/seed/make_docs.py --out demo/seed/docs --font-dir <boardhub>/src/main/resources/fonts --png`.

Secrets: provider keys come by reference from `boardhub-infra/.env` (`--env-file`; override with
`BHDEMO_PROVIDER_ENV`). The demo JWT secret is generated into `demo/.state/demo.env` (git-ignored).
Nothing secret is committed.
