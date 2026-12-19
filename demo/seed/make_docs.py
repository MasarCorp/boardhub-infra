#!/usr/bin/env python3
"""Generate the fictional demo PDFs for the afaq tenant (Arabic and English).

Python stdlib only. Each document is written as HTML and printed to PDF by headless Chrome,
which shapes Arabic and lays out right-to-left text correctly. The Arabic font is Noto Kufi
Arabic from the boardhub repo (SIL OFL); pass --font-dir if it lives elsewhere.

Every page carries «نسخة تجريبية — بيانات وهمية» / "DEMO — fictional data". Signatures are
plain "demo signature" stamps that resemble no one's handwriting.

    python3 make_docs.py --out docs [--copy-to ~/Documents/.../11_Demo_Documents] [--png]

Output: docs/ar/<name>.pdf and docs/en/<name>.pdf (seed.py uploads them).
"""
from __future__ import annotations

import argparse
import html
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import demo_data as D  # noqa: E402

CHROME_CANDIDATES = [
    os.environ.get("CHROME", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "chromium", "chromium-browser",
]

DEMO_AR = "نسخة تجريبية — بيانات وهمية"
DEMO_EN = "DEMO — fictional data"

U = {u["username"]: u for u in D.USERS}


def name(key: str, lang: str) -> str:
    return U[key]["ar" if lang == "ar" else "en"]


def title(key: str, lang: str) -> str:
    return U[key]["titleAr" if lang == "ar" else "titleEn"]


# ── document content ────────────────────────────────────────────────────────────────────────
# Blocks: ("meta", [(k, v)]), ("h", s), ("p", s), ("ul", [s]), ("table", [hdr], [[row]]),
#         ("sig", [(user_key, status)])  status: signed | pending | none
def B(ar, en):
    return {"ar": ar, "en": en}


BOARD_MEMBERS = ["faisal", "khalid", "abdullah", "james", "sarah", "hind", "turki"]


def attendees_table(lang, absent=()):
    hdr = ["العضو", "الصفة", "الحضور"] if lang == "ar" else ["Member", "Capacity", "Attendance"]
    rows = []
    for k in BOARD_MEMBERS:
        present = k not in absent
        rows.append([name(k, lang), title(k, lang),
                     ("حاضر" if present else "معتذر") if lang == "ar" else ("Present" if present else "Apologies")])
    rows.append([name("lamar", lang), title("lamar", lang), "حاضرة (أمينة السر)" if lang == "ar" else "Present (secretary)"])
    return ("table", hdr, rows)


def docs():
    out = []

    # 1. Invitation to Board Meeting 04/2026
    out.append(("01_invitation_BOD-04-2026", {
        "ar": {"title": "دعوة لحضور اجتماع مجلس الإدارة الرابع لعام 2026", "ref": "AFQ/BOD/INV/2026/04",
               "blocks": [
                   ("meta", [("التاريخ", "8 ديسمبر 2026"), ("موعد الاجتماع", "الثلاثاء 22 ديسمبر 2026، الساعة 09:00 صباحاً"),
                             ("المكان", D.LOC_AR + " (حضوري ومرئي)"), ("رقم الاجتماع", "BOD-04/2026")]),
                   ("p", "أصحاب السعادة أعضاء مجلس إدارة مجموعة آفاق التنمية المحترمين،"),
                   ("p", "السلام عليكم ورحمة الله وبركاته، وبعد: بتوجيه من رئيس مجلس الإدارة د. فيصل الراشد، يسرّنا دعوتكم لحضور اجتماع مجلس الإدارة الرابع لعام 2026، وذلك لمناقشة جدول الأعمال المرفق، وفي مقدمته اعتماد المرحلة الثانية من مشروع التوسع الاستراتيجي."),
                   ("p", "نأمل تأكيد الحضور عبر منصة BoardHub قبل يوم الأحد 20 ديسمبر 2026، علماً بأن مواد الاجتماع متاحة في صفحة الاجتماع."),
                   ("ul", ["جدول الأعمال", "ملخص المجلس", "التقرير المالي المحدّث (مشاركة خاصة)", "مسودة دراسة المخاطر للمرحلة الثانية"]),
                   ("p", "وتقبلوا خالص التحية والتقدير،"),
                   ("sig", [("lamar", "none")]),
               ]},
        "en": {"title": "Invitation to Board Meeting 04/2026", "ref": "AFQ/BOD/INV/2026/04",
               "blocks": [
                   ("meta", [("Date", "8 December 2026"), ("Meeting time", "Tuesday 22 December 2026, 09:00"),
                             ("Venue", "Head office, Riyadh, Board Room (in person and online)"), ("Meeting number", "BOD-04/2026")]),
                   ("p", "Dear Members of the Board of Directors of Afaq Development Group,"),
                   ("p", "On behalf of the Chairman, Dr. Faisal Al-Rashid, you are invited to Board Meeting 04/2026 to consider the attached agenda, led by the approval of Phase 2 of the Strategic Expansion Project."),
                   ("p", "Please confirm your attendance in BoardHub by Sunday 20 December 2026. The meeting papers are available on the meeting page."),
                   ("ul", ["Agenda", "Board brief", "Updated Financial Report (shared privately)", "Draft Phase 2 risk assessment"]),
                   ("p", "Kind regards,"),
                   ("sig", [("lamar", "none")]),
               ]}}))

    # 2. Agenda
    m4 = next(m for m in D.MEETINGS if m["key"] == "bod04")
    out.append(("02_agenda_BOD-04-2026", {
        "ar": {"title": "جدول أعمال اجتماع مجلس الإدارة الرابع لعام 2026", "ref": "AFQ/BOD/AGD/2026/04",
               "blocks": [("meta", [("الموعد", "الثلاثاء 22 ديسمبر 2026، 09:00 – 12:00"), ("المكان", D.LOC_AR), ("النصاب", "4 من 7 أعضاء")]),
                          ("table", ["#", "البند", "المقدّم", "الإجراء"],
                           [[str(i + 1), a[0], p, act] for i, (a, p, act) in enumerate(zip(m4["agenda"],
                             [name("faisal", "ar"), name("lamar", "ar"), name("lamar", "ar"), name("abdullah", "ar"), name("faisal", "ar"), name("faisal", "ar")],
                             ["إجرائي", "اعتماد", "للاطلاع", "للمناقشة", "تصويت سري", "—"]))]),
                          ("p", "ملاحظة: يتطلب البند الخامس استيفاء الشرط الوارد في القرار AFQ-BOD-2026-003: «" + D.CONDITION_AR + "».")]},
        "en": {"title": "Agenda: Board Meeting 04/2026", "ref": "AFQ/BOD/AGD/2026/04",
               "blocks": [("meta", [("Time", "Tuesday 22 December 2026, 09:00 to 12:00"), ("Venue", "Head office, Riyadh, Board Room"), ("Quorum", "4 of 7 members")]),
                          ("table", ["#", "Item", "Presenter", "Action"],
                           [[str(i + 1), a[1], p, act] for i, (a, p, act) in enumerate(zip(m4["agenda"],
                             [name("faisal", "en"), name("lamar", "en"), name("lamar", "en"), name("abdullah", "en"), name("faisal", "en"), name("faisal", "en")],
                             ["Procedural", "Approval", "For information", "For discussion", "Secret ballot", "-"]))]),
                          ("p", "Note: item 5 depends on the condition in resolution AFQ-BOD-2026-003: \"" + D.CONDITION_EN + "\".")]}}))

    # 3. Board brief
    out.append(("03_board_brief_BOD-04-2026", {
        "ar": {"title": "ملخص المجلس — اجتماع 04/2026", "ref": "AFQ/BOD/BRF/2026/04",
               "blocks": [("h", "أبرز الموضوعات"),
                          ("ul", ["اعتماد المرحلة الثانية من مشروع التوسع الاستراتيجي (تكلفة تقديرية 180 مليون ريال على ثلاث سنوات).",
                                  "نتائج الربع الثالث: الإيرادات حتى نهاية نوفمبر 446.9 مليون ريال، وصافي الربح 62.4 مليون ريال.",
                                  "متابعة القرارات: 3 قرارات منفّذة، وقرار واحد قيد التنفيذ، وقرار واحد متأخر."]),
                          ("h", "حالة قرارات مشروع التوسع الاستراتيجي"),
                          ("table", ["القرار", "الاجتماع", "الحالة"],
                           [["AFQ-BOD-2026-001 إطلاق المرحلة الأولى", "01/2026", "منفّذ"],
                            ["AFQ-BOD-2026-002 اعتماد دراسة الجدوى", "02/2026", "منفّذ"],
                            ["AFQ-BOD-2026-003 الموافقة المبدئية على المرحلة الثانية", "02/2026", "متأخر — " + D.CONDITION_AR]]),
                          ("h", "توصية الأمانة"),
                          ("p", "تُعرض مسودة دراسة المخاطر المحدّثة على المجلس للاطلاع، ويُقترح أن يكون اعتماد المرحلة الثانية مشروطاً باستكمال الدراسة واعتمادها من لجنة المخاطر.")]},
        "en": {"title": "Board brief: Meeting 04/2026", "ref": "AFQ/BOD/BRF/2026/04",
               "blocks": [("h", "Key topics"),
                          ("ul", ["Approval of Phase 2 of the Strategic Expansion Project (estimated SAR 180 million over three years).",
                                  "Results to the end of November: revenue SAR 446.9 million, net profit SAR 62.4 million.",
                                  "Decision follow-up: 3 completed, 1 in progress, 1 overdue."]),
                          ("h", "Strategic Expansion Project decisions"),
                          ("table", ["Decision", "Meeting", "Status"],
                           [["AFQ-BOD-2026-001 Launch of Phase 1", "01/2026", "Completed"],
                            ["AFQ-BOD-2026-002 Feasibility study approved", "02/2026", "Completed"],
                            ["AFQ-BOD-2026-003 Phase 2 approval in principle", "02/2026", "Overdue: " + D.CONDITION_EN]]),
                          ("h", "Secretariat recommendation"),
                          ("p", "The draft updated risk assessment is tabled for information. Final approval of Phase 2 should be conditional on the assessment being completed and endorsed by the Risk Committee.")]}}))

    fin_rows_ar = [["الإيرادات", "398.4", "446.9"], ["إجمالي الربح", "121.7", "136.2"], ["صافي الربح", "58.3", "62.4"],
                   ["النقد وما في حكمه", "318.0", "304.5"], ["إجمالي الأصول", "2,940", "2,962"], ["إنفاق المرحلة الأولى (من 120)", "37.2", "41.8"]]
    fin_rows_en = [["Revenue", "398.4", "446.9"], ["Gross profit", "121.7", "136.2"], ["Net profit", "58.3", "62.4"],
                   ["Cash and equivalents", "318.0", "304.5"], ["Total assets", "2,940", "2,962"], ["Phase 1 spend (of 120)", "37.2", "41.8"]]

    # 4. Financial report Q3 (the original, shared with the meeting)
    out.append(("04_financial_report_Q3-2026", {
        "ar": {"title": "التقرير المالي للربع الثالث 2026", "ref": "AFQ/FIN/Q3/2026",
               "blocks": [("meta", [("الفترة", "1 يناير – 30 سبتمبر 2026"), ("العملة", "مليون ريال سعودي"), ("أعدّه", name("abdullah", "ar"))]),
                          ("table", ["البند", "الربع الثالث 2025", "الربع الثالث 2026"],
                           [["الإيرادات", "361.2", "398.4"], ["إجمالي الربح", "110.5", "121.7"], ["صافي الربح", "51.0", "58.3"]]),
                          ("p", "نمت الإيرادات 10.3% مقارنة بالفترة نفسها من العام الماضي، مدفوعة بقطاع الخدمات اللوجستية.")]},
        "en": {"title": "Financial report, Q3 2026", "ref": "AFQ/FIN/Q3/2026",
               "blocks": [("meta", [("Period", "1 January to 30 September 2026"), ("Currency", "SAR million"), ("Prepared by", name("abdullah", "en"))]),
                          ("table", ["Line", "Q3 2025", "Q3 2026"],
                           [["Revenue", "361.2", "398.4"], ["Gross profit", "110.5", "121.7"], ["Net profit", "51.0", "58.3"]]),
                          ("p", "Revenue grew 10.3% year on year, driven by the logistics services segment.")]}}))

    # 5. Updated financial report, v1 and v2 (the private Library document)
    for ver, date_ar, date_en, note_ar, note_en in [
        ("v1", "10 ديسمبر 2026", "10 December 2026", "مسودة أولى للمراجعة.", "First draft for review."),
        ("v2", "17 ديسمبر 2026", "17 December 2026", "الإصدار الثاني: تعديل صافي الربح بعد تسويات المراجعة وإضافة سيناريو تمويل المرحلة الثانية.",
         "Version 2: net profit restated after audit adjustments; Phase 2 funding scenario added."),
    ]:
        rows_ar = [r[:] for r in fin_rows_ar]
        rows_en = [r[:] for r in fin_rows_en]
        if ver == "v1":
            for r in rows_ar + rows_en:
                if r[0] in ("صافي الربح", "Net profit"):
                    r[2] = "63.1"
        extra_ar = [("h", "سيناريو تمويل المرحلة الثانية"),
                    ("table", ["المصدر", "المبلغ"], [["تمويل ذاتي", "72"], ["تسهيلات مصرفية مقترحة", "108"], ["الإجمالي", "180"]])] if ver == "v2" else []
        extra_en = [("h", "Phase 2 funding scenario"),
                    ("table", ["Source", "Amount"], [["Internal cash", "72"], ["Proposed bank facility", "108"], ["Total", "180"]])] if ver == "v2" else []
        out.append((f"05_updated_financial_report_{ver}", {
            "ar": {"title": "التقرير المالي المحدّث", "ref": f"AFQ/FIN/UPD/2026 — {ver}", "confidential": True,
                   "blocks": [("meta", [("الإصدار", ver), ("التاريخ", date_ar), ("المالك", name("abdullah", "ar")), ("التصنيف", "سري — للمشاركة الخاصة فقط")]),
                              ("p", note_ar),
                              ("table", ["البند (مليون ريال)", "الربع الثالث", "حتى نهاية نوفمبر"], rows_ar)] + extra_ar},
            "en": {"title": "Updated Financial Report", "ref": f"AFQ/FIN/UPD/2026 — {ver}", "confidential": True,
                   "blocks": [("meta", [("Version", ver), ("Date", date_en), ("Owner", name("abdullah", "en")), ("Classification", "Confidential: private sharing only")]),
                              ("p", note_en),
                              ("table", ["Line (SAR million)", "Q3", "To end of November"], rows_en)] + extra_en}}))

    # 6. Risk assessment (draft: the condition is still open)
    out.append(("06_risk_assessment_phase2_draft", {
        "ar": {"title": "دراسة المخاطر المحدّثة — المرحلة الثانية من مشروع التوسع الاستراتيجي (مسودة)", "ref": "AFQ/RSK/EXP2/2026 — مسودة 0.9",
               "blocks": [("meta", [("الحالة", "مسودة — لم تُعتمد من لجنة المخاطر"), ("أعدّتها", name("hind", "ar")), ("التاريخ", "14 ديسمبر 2026")]),
                          ("p", "أُعدّت هذه المسودة تنفيذاً للقرار AFQ-BOD-2026-003، الذي اشترط «" + D.CONDITION_AR + "». ولم تكتمل مراجعتها بعد بسبب تأجيل اجتماع لجنة المخاطر RC-04/2026."),
                          ("table", ["الخطر", "الاحتمال", "الأثر", "المعالجة"],
                           [["تجاوز تكاليف الإنشاء", "متوسط", "مرتفع", "عقود بسعر ثابت واحتياطي 8%"],
                            ["تأخر التراخيص", "مرتفع", "متوسط", "مسار تراخيص موازٍ"],
                            ["تقلب أسعار التمويل", "متوسط", "متوسط", "تحوط لأسعار الفائدة"],
                            ["نقص الكفاءات التشغيلية", "منخفض", "متوسط", "خطة استقطاب مبكرة"]])]},
        "en": {"title": "Updated risk assessment: Strategic Expansion Project, Phase 2 (draft)", "ref": "AFQ/RSK/EXP2/2026 — draft 0.9",
               "blocks": [("meta", [("Status", "Draft, not yet endorsed by the Risk Committee"), ("Prepared by", name("hind", "en")), ("Date", "14 December 2026")]),
                          ("p", "This draft responds to resolution AFQ-BOD-2026-003, which requires management to \"" + D.CONDITION_EN + "\". Its review is not complete because Risk Committee meeting RC-04/2026 was postponed."),
                          ("table", ["Risk", "Likelihood", "Impact", "Treatment"],
                           [["Construction cost overrun", "Medium", "High", "Fixed-price contracts, 8% contingency"],
                            ["Permit delays", "High", "Medium", "Parallel permitting track"],
                            ["Financing rate volatility", "Medium", "Medium", "Interest-rate hedge"],
                            ["Operational skills gap", "Low", "Medium", "Early hiring plan"]])]}}))

    # 7/10. Historical approved minutes: 01/2026 and 02/2026 (the ones that record the 3 decisions)
    for key, num_ar, num_en, date_ar, date_en, decs, absent in [
        ("bod01", "الأول", "01/2026", "الأحد 15 مارس 2026", "Sunday 15 March 2026", ["d1"], ("turki",)),
        ("bod02", "الثاني", "02/2026", "الأحد 14 يونيو 2026", "Sunday 14 June 2026", ["d2", "d3"], ()),
    ]:
        dd = [d for d in D.DECISIONS if d["key"] in decs]
        fname = "07_minutes_BOD-02-2026_approved" if key == "bod02" else "10_minutes_BOD-01-2026_approved"
        out.append((fname, {
            "ar": {"title": f"محضر اجتماع مجلس الإدارة {num_ar} لعام 2026 (معتمد)", "ref": f"AFQ/BOD/MIN/{num_en}",
                   "blocks": [("meta", [("التاريخ", date_ar + "، الساعة 09:00"), ("المكان", D.LOC_AR), ("رئيس الاجتماع", name("faisal", "ar")), ("أمينة السر", name("lamar", "ar"))]),
                              ("h", "الحضور"), attendees_table("ar", absent),
                              ("p", "افتتح رئيس المجلس الاجتماع بعد التحقق من اكتمال النصاب، ثم ناقش المجلس البنود المدرجة في جدول الأعمال."),
                              ("h", "القرارات")] +
                             [("p", f"القرار {d['number']}: {d['titleAr']}.") for d in dd] +
                             ([("p", "واشترط المجلس في القرار AFQ-BOD-2026-003: «" + D.CONDITION_AR + "»، على أن يُعرض ذلك على المجلس قبل 30 نوفمبر 2026.")] if key == "bod02" else []) +
                             [("h", "التوقيعات"), ("sig", [("lamar", "signed"), ("khalid", "signed"), ("faisal", "signed")])]},
            "en": {"title": f"Minutes of Board Meeting {num_en} (approved)", "ref": f"AFQ/BOD/MIN/{num_en}",
                   "blocks": [("meta", [("Date", date_en + ", 09:00"), ("Venue", "Head office, Riyadh, Board Room"), ("Chair", name("faisal", "en")), ("Secretary", name("lamar", "en"))]),
                              ("h", "Attendance"), attendees_table("en", absent),
                              ("p", "The Chairman opened the meeting once the quorum was confirmed, and the Board considered the items on the agenda."),
                              ("h", "Resolutions")] +
                             [("p", f"Resolution {d['number']}: {d['titleEn']}.") for d in dd] +
                             ([("p", "In resolution AFQ-BOD-2026-003 the Board required management to \"" + D.CONDITION_EN + "\", to be presented to the Board before 30 November 2026.")] if key == "bod02" else []) +
                             [("h", "Signatures"), ("sig", [("lamar", "signed"), ("khalid", "signed"), ("faisal", "signed")])]}}))

    # 8. Resolution AFQ-BOD-2026-003
    d3 = next(d for d in D.DECISIONS if d["key"] == "d3")
    out.append(("08_resolution_AFQ-BOD-2026-003", {
        "ar": {"title": "قرار مجلس الإدارة رقم AFQ-BOD-2026-003", "ref": "AFQ-BOD-2026-003",
               "blocks": [("meta", [("تاريخ القرار", "14 يونيو 2026"), ("الاجتماع", "BOD-02/2026"), ("موعد التنفيذ", "30 نوفمبر 2026")]),
                          ("p", "إن مجلس إدارة مجموعة آفاق التنمية، بعد الاطلاع على نتائج دراسة الجدوى لمشروع التوسع الاستراتيجي، قرر ما يلي:"),
                          ("ul", ["الموافقة المبدئية على المرحلة الثانية من مشروع التوسع الاستراتيجي.",
                                  "يُشترط قبل الاعتماد النهائي: «" + D.CONDITION_AR + "».",
                                  "تكليف الإدارة التنفيذية بالتنفيذ ورفع تقرير متابعة إلى المجلس."]),
                          ("sig", [("faisal", "signed")])]},
        "en": {"title": "Board resolution AFQ-BOD-2026-003", "ref": "AFQ-BOD-2026-003",
               "blocks": [("meta", [("Date", "14 June 2026"), ("Meeting", "BOD-02/2026"), ("Due", "30 November 2026")]),
                          ("p", "The Board of Directors of Afaq Development Group, having reviewed the feasibility study for the Strategic Expansion Project, resolves:"),
                          ("ul", ["To approve Phase 2 of the Strategic Expansion Project in principle.",
                                  "Before final approval: \"" + D.CONDITION_EN + "\".",
                                  "To instruct management to implement and report back to the Board."]),
                          ("sig", [("faisal", "signed")])]}}))

    # 9. Draft minutes (Audit Committee 04/2026, awaiting review)
    out.append(("09_minutes_AC-04-2026_draft", {
        "ar": {"title": "مسودة محضر اجتماع لجنة المراجعة الرابع لعام 2026", "ref": "AFQ/AC/MIN/04-2026 — مسودة",
               "blocks": [("meta", [("التاريخ", "الثلاثاء 8 ديسمبر 2026، 10:00 (اجتماع مرئي)"), ("رئيس اللجنة", name("james", "ar")), ("الحالة", "مسودة بانتظار المراجعة")]),
                          ("p", "ناقشت اللجنة تقرير المراجعة الداخلية للربع الثالث، وأوصت بمتابعة ثلاث ملاحظات متوسطة الأهمية، واطّلعت على مسودة خطة المراجعة الداخلية لعام 2027."),
                          ("ul", ["التوصية برفع خطة المراجعة 2027 إلى المجلس.", "متابعة إغلاق الملاحظات قبل 31 مارس 2027."])]},
        "en": {"title": "Draft minutes: Audit Committee Meeting 04/2026", "ref": "AFQ/AC/MIN/04-2026 — draft",
               "blocks": [("meta", [("Date", "Tuesday 8 December 2026, 10:00 (online)"), ("Committee chair", name("james", "en")), ("Status", "Draft awaiting review")]),
                          ("p", "The Committee discussed the Q3 internal audit report, asked for follow-up on three medium-rated findings, and reviewed the draft 2027 internal audit plan."),
                          ("ul", ["Recommend the 2027 audit plan to the Board.", "Close the findings before 31 March 2027."])]}}))

    # 11. Decision follow-up report
    out.append(("11_decision_follow-up_report", {
        "ar": {"title": "تقرير متابعة قرارات مجلس الإدارة — ديسمبر 2026", "ref": "AFQ/BOD/FUP/2026/12",
               "blocks": [("table", ["القرار", "موعد التنفيذ", "الحالة", "نسبة الإنجاز"],
                           [[d["number"], d["due"], {"COMPLETED": "منفّذ", "OVERDUE": "متأخر", "IN_PROGRESS": "قيد التنفيذ"}[d["status"]], f"{d['progress']}%"] for d in D.DECISIONS]),
                          ("p", "القرار AFQ-BOD-2026-003 متأخر: لم يُستكمل شرط «" + D.CONDITION_AR + "». أُعدّت مسودة الدراسة، وأُجّل اجتماع لجنة المخاطر المخصص لمراجعتها.")]},
        "en": {"title": "Board decision follow-up report, December 2026", "ref": "AFQ/BOD/FUP/2026/12",
               "blocks": [("table", ["Decision", "Due", "Status", "Progress"],
                           [[d["number"], d["due"], d["status"].replace("_", " ").title(), f"{d['progress']}%"] for d in D.DECISIONS]),
                          ("p", "AFQ-BOD-2026-003 is overdue: the condition \"" + D.CONDITION_EN + "\" has not been met. A draft assessment exists; the Risk Committee meeting set to review it was postponed.")]}}))

    # 12. Committee report
    out.append(("12_committee_report_audit-2026", {
        "ar": {"title": "تقرير لجنة المراجعة إلى مجلس الإدارة — 2026", "ref": "AFQ/AC/RPT/2026",
               "blocks": [("meta", [("رئيس اللجنة", name("james", "ar")), ("عدد الاجتماعات", "4"), ("نسبة الحضور", "92%")]),
                          ("p", "راجعت اللجنة خلال العام القوائم المالية الأولية، وتقارير المراجعة الداخلية، وفاعلية نظام الرقابة الداخلية، ولم يتبيّن لها ما يستدعي الإفصاح."),
                          ("ul", ["اعتماد خطة المراجعة الداخلية 2027.", "متابعة ثلاث ملاحظات متوسطة الأهمية.", "دعم استكمال دراسة المخاطر للمرحلة الثانية."])]},
        "en": {"title": "Audit Committee report to the Board, 2026", "ref": "AFQ/AC/RPT/2026",
               "blocks": [("meta", [("Committee chair", name("james", "en")), ("Meetings held", "4"), ("Attendance", "92%")]),
                          ("p", "During the year the Committee reviewed the interim financial statements, the internal audit reports and the effectiveness of internal control, and found nothing requiring disclosure."),
                          ("ul", ["Approve the 2027 internal audit plan.", "Follow up three medium-rated findings.", "Support completion of the Phase 2 risk assessment."])]}}))

    # 13. Minutes 03/2026 (approved, out for signature: the chair signs last)
    out.append(("13_minutes_BOD-03-2026_for_signature", {
        "ar": {"title": "محضر اجتماع مجلس الإدارة الثالث لعام 2026 (معتمد — قيد التوقيع)", "ref": "AFQ/BOD/MIN/03-2026",
               "blocks": [("meta", [("التاريخ", "الأحد 20 سبتمبر 2026، 09:00"), ("المكان", D.LOC_AR)]),
                          ("h", "الحضور"), attendees_table("ar", ("hind",)),
                          ("h", "القرارات"),
                          ("p", "القرار AFQ-BOD-2026-004: اعتماد القوائم المالية الأولية للنصف الأول من عام 2026."),
                          ("p", "القرار AFQ-BOD-2026-005: إطلاق برنامج التحول الرقمي للمجموعة."),
                          ("h", "التوقيعات (بالترتيب، ويوقّع الرئيس أخيراً)"),
                          ("sig", [("lamar", "signed"), ("khalid", "signed"), ("abdullah", "pending"), ("faisal", "pending")])]},
        "en": {"title": "Minutes of Board Meeting 03/2026 (approved, out for signature)", "ref": "AFQ/BOD/MIN/03-2026",
               "blocks": [("meta", [("Date", "Sunday 20 September 2026, 09:00"), ("Venue", "Head office, Riyadh, Board Room")]),
                          ("h", "Attendance"), attendees_table("en", ("hind",)),
                          ("h", "Resolutions"),
                          ("p", "Resolution AFQ-BOD-2026-004: approval of the H1 2026 interim financial statements."),
                          ("p", "Resolution AFQ-BOD-2026-005: launch of the group digital transformation programme."),
                          ("h", "Signatures (in order, the Chairman signs last)"),
                          ("sig", [("lamar", "signed"), ("khalid", "signed"), ("abdullah", "pending"), ("faisal", "pending")])]}}))
    return out


# ── rendering ───────────────────────────────────────────────────────────────────────────────
CSS = """
@font-face { font-family: 'Kufi'; src: url('FONT_REG') format('truetype'); font-weight: 400; }
@font-face { font-family: 'Kufi'; src: url('FONT_BOLD') format('truetype'); font-weight: 700; }
@page { size: A4; margin: 22mm 18mm 22mm 18mm; }
* { box-sizing: border-box; }
body { font-family: 'Kufi', 'Helvetica Neue', Arial, sans-serif; color: #1d2733; font-size: 10.5pt; line-height: 1.75; margin: 0; }
.head { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #0B2D5B; padding-bottom: 8px; margin-bottom: 14px; }
.org { font-weight: 700; color: #0B2D5B; font-size: 13pt; }
.org small { display: block; font-weight: 400; color: #5b6878; font-size: 8.5pt; }
.ref { font-size: 8.5pt; color: #5b6878; text-align: end; }
.demo { display: inline-block; background: #fdecea; color: #a1261b; border: 1px solid #e9b4ae; border-radius: 4px; padding: 1px 8px; font-size: 8.5pt; font-weight: 700; margin-bottom: 4px; }
.conf { display: inline-block; background: #fff4dc; color: #7a5200; border-radius: 4px; padding: 1px 8px; font-size: 8.5pt; font-weight: 700; margin-inline-start: 6px; }
h1 { font-size: 15pt; color: #0B2D5B; margin: 6px 0 12px; line-height: 1.5; }
h2 { font-size: 11.5pt; color: #0B2D5B; margin: 16px 0 6px; }
table { width: 100%; border-collapse: collapse; margin: 6px 0 10px; font-size: 9.5pt; }
th { background: #eef2f7; color: #0B2D5B; text-align: start; padding: 5px 8px; font-weight: 700; }
td { border-bottom: 1px solid #e3e8ef; padding: 5px 8px; vertical-align: top; }
table.meta td:first-child { width: 30%; color: #5b6878; }
ul { margin: 4px 0 10px; padding-inline-start: 22px; }
.sigs { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 8px; }
.sig { border: 1px dashed #9aa7b6; border-radius: 6px; padding: 8px 10px; width: 46%; font-size: 9pt; }
.sig .n { font-weight: 700; }
.stamp { margin-top: 6px; display: inline-block; border: 1.5px solid #2e7d32; color: #2e7d32; border-radius: 4px; padding: 0 8px; font-weight: 700; font-size: 8.5pt; }
.stamp.pending { border-color: #9aa7b6; color: #5b6878; }
.wm { position: fixed; top: 42%; left: 0; right: 0; text-align: center; font-size: 46pt; font-weight: 700; color: rgba(161,38,27,0.07); transform: rotate(-28deg); z-index: -1; }
.foot { position: fixed; bottom: 0; left: 0; right: 0; font-size: 7.5pt; color: #8693a3; text-align: center; }
"""


def esc(s):
    return html.escape(str(s))


def render(doc: dict, lang: str, font_reg: str, font_bold: str) -> str:
    rtl = lang == "ar"
    demo = DEMO_AR if rtl else DEMO_EN
    parts = []
    for b in doc["blocks"]:
        kind = b[0]
        if kind == "meta":
            parts.append('<table class="meta">' + "".join(f"<tr><td>{esc(k)}</td><td>{esc(v)}</td></tr>" for k, v in b[1]) + "</table>")
        elif kind == "h":
            parts.append(f"<h2>{esc(b[1])}</h2>")
        elif kind == "p":
            parts.append(f"<p>{esc(b[1])}</p>")
        elif kind == "ul":
            parts.append("<ul>" + "".join(f"<li>{esc(i)}</li>" for i in b[1]) + "</ul>")
        elif kind == "table":
            parts.append("<table><tr>" + "".join(f"<th>{esc(h)}</th>" for h in b[1]) + "</tr>" +
                         "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in b[2]) + "</table>")
        elif kind == "sig":
            cells = []
            for who, status in b[1]:
                stamp = ""
                if status == "signed":
                    stamp = f'<div class="stamp">{"توقيع تجريبي — معتمد" if rtl else "DEMO SIGNATURE — signed"}</div>'
                elif status == "pending":
                    stamp = f'<div class="stamp pending">{"بانتظار التوقيع" if rtl else "Awaiting signature"}</div>'
                cells.append(f'<div class="sig"><div class="n">{esc(name(who, lang))}</div><div>{esc(title(who, lang))}</div>{stamp}</div>')
            parts.append('<div class="sigs">' + "".join(cells) + "</div>")
    conf = f'<span class="conf">{"سري" if rtl else "Confidential"}</span>' if doc.get("confidential") else ""
    return f"""<!doctype html><html lang="{lang}" dir="{'rtl' if rtl else 'ltr'}"><head><meta charset="utf-8">
<style>{CSS.replace('FONT_REG', font_reg).replace('FONT_BOLD', font_bold)}</style></head><body>
<div class="wm">{esc(demo)}</div>
<div class="head"><div class="org">{esc(D.ORG_AR if rtl else D.ORG_EN)}<small>{esc(D.ORG_EN if rtl else D.ORG_AR)}</small></div>
<div class="ref"><div class="demo">{esc(demo)}</div>{conf}<div>{esc(doc['ref'])}</div></div></div>
<h1>{esc(doc['title'])}</h1>
{''.join(parts)}
<div class="foot">{esc(demo)} · {esc('مستند توضيحي لأغراض العرض فقط، لا يمثل جهة أو أشخاصاً حقيقيين' if rtl else 'Illustrative document for demonstration only; it represents no real organisation or person')}</div>
</body></html>"""


def find_chrome() -> str:
    for c in CHROME_CANDIDATES:
        if not c:
            continue
        p = shutil.which(c) or (c if Path(c).exists() else None)
        if p:
            return p
    sys.exit("Chrome or Chromium not found; set CHROME=/path/to/chrome")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "docs"))
    ap.add_argument("--font-dir", default=os.environ.get("BHDEMO_FONT_DIR", ""))
    ap.add_argument("--copy-to", default="")
    ap.add_argument("--png", action="store_true", help="also render page 1 of each PDF to PNG (needs pdftoppm)")
    a = ap.parse_args()

    font_dir = Path(a.font_dir) if a.font_dir else None
    if not font_dir:
        for cand in [HERE.parents[2] / "boardhub" / "src/main/resources/fonts",
                     Path(os.environ.get("BHDEMO_API_SRC", "/nonexistent")) / "src/main/resources/fonts"]:
            if (cand / "NotoKufiArabic-Regular.ttf").exists():
                font_dir = cand
                break
    if not font_dir or not (font_dir / "NotoKufiArabic-Regular.ttf").exists():
        sys.exit("NotoKufiArabic-Regular.ttf not found: pass --font-dir (boardhub/src/main/resources/fonts)")
    reg = (font_dir / "NotoKufiArabic-Regular.ttf").resolve().as_uri()
    bold = (font_dir / "NotoKufiArabic-Bold.ttf").resolve().as_uri()

    chrome = find_chrome()
    out = Path(a.out)
    made = []
    with tempfile.TemporaryDirectory() as tmp:
        for fname, langs in docs():
            for lang in ("ar", "en"):
                d = out / lang
                d.mkdir(parents=True, exist_ok=True)
                src = Path(tmp) / f"{fname}_{lang}.html"
                src.write_text(render(langs[lang], lang, reg, bold), encoding="utf-8")
                pdf = d / f"{fname}_{lang}.pdf"
                pdf.unlink(missing_ok=True)
                # Chrome may exit non-zero on its teardown watchdog after writing the file; the file decides.
                subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                                "--allow-file-access-from-files", f"--user-data-dir={tmp}/profile",
                                f"--print-to-pdf={pdf}", src.as_uri()],
                               check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                if not pdf.exists() or pdf.stat().st_size < 2000:
                    sys.exit(f"Chrome did not write {pdf}")
                made.append(pdf)
                if a.png and shutil.which("pdftoppm"):
                    subprocess.run(["pdftoppm", "-png", "-r", "60", "-f", "1", "-l", "1", str(pdf),
                                    str(Path(tmp) / "x")], check=True)
                    pngdir = out / "_preview"
                    pngdir.mkdir(exist_ok=True)
                    for p in Path(tmp).glob("x*.png"):
                        shutil.move(str(p), pngdir / f"{fname}_{lang}.png")
    if a.copy_to:
        for pdf in made:
            dest = Path(a.copy_to).expanduser() / ("Arabic" if pdf.parent.name == "ar" else "English")
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pdf, dest / pdf.name)
    print(f"{len(made)} PDFs in {out}")


if __name__ == "__main__":
    main()
