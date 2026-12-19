"""Fixture data for the BoardHub marketing demo tenant (afaq).

Everything here is fictional: the organisation, the people, the figures and the documents.
Every e-mail address is @example.com (RFC 2606). Shared by seed.py (API seeding) and
make_docs.py (demo PDFs), so the documents and the records always say the same thing.
"""

TENANT = {
    "slug": "afaq",
    "displayName": "مجموعة آفاق التنمية",
    "legalName": "Afaq Development Group (fictional demo organisation)",
    "locale": "ar",
    "timezone": "Asia/Riyadh",
    "defaultDirection": "rtl",
    "plan": "BUSINESS",
    "aiProvider": "OPENROUTER",
    "allowedEmailDomains": ["example.com"],
}
ORG_AR = "مجموعة آفاق التنمية"
ORG_EN = "Afaq Development Group"

# One known password for every demo user (demo stack only, written in the demo guide).
DEMO_PASSWORD = "AfaqDemo@2026"

# key: username. role = system role code (SystemRoleCatalog). lang = preferred UI language.
USERS = [
    {"username": "lamar", "ar": "لامار السالم", "en": "Lamar Al-Salem", "role": "BOARD_SECRETARY",
     "titleAr": "أمينة مجلس الإدارة", "titleEn": "Board Secretary", "lang": "ar"},
    {"username": "faisal", "ar": "د. فيصل الراشد", "en": "Dr. Faisal Al-Rashid", "role": "BOARD_MEMBER",
     "titleAr": "رئيس مجلس الإدارة", "titleEn": "Chairman of the Board", "lang": "ar"},
    {"username": "abdullah", "ar": "عبدالله المنصور", "en": "Abdullah Al-Mansour", "role": "BOARD_MEMBER",
     "titleAr": "عضو مجلس الإدارة — المالية والاستثمار", "titleEn": "Board Member, Finance and Investment", "lang": "ar"},
    {"username": "james", "ar": "جيمس ويتفيلد", "en": "James Whitfield", "role": "BOARD_MEMBER",
     "titleAr": "عضو مجلس إدارة مستقل", "titleEn": "Independent Board Member", "lang": "en"},
    {"username": "khalid", "ar": "خالد الزهراني", "en": "Khalid Al-Zahrani", "role": "BOARD_MEMBER",
     "titleAr": "نائب رئيس مجلس الإدارة", "titleEn": "Vice Chairman", "lang": "ar"},
    {"username": "sarah", "ar": "سارة الحربي", "en": "Sarah Al-Harbi", "role": "BOARD_MEMBER",
     "titleAr": "عضو مجلس إدارة مستقل", "titleEn": "Independent Board Member", "lang": "ar"},
    {"username": "hind", "ar": "هند المطلق", "en": "Hind Al-Mutlaq", "role": "BOARD_MEMBER",
     "titleAr": "عضو مجلس الإدارة — المخاطر", "titleEn": "Board Member, Risk", "lang": "ar"},
    {"username": "turki", "ar": "تركي السبهان", "en": "Turki Al-Sabhan", "role": "BOARD_MEMBER",
     "titleAr": "عضو مجلس الإدارة", "titleEn": "Board Member", "lang": "ar"},
    {"username": "majed", "ar": "ماجد الشهري", "en": "Majed Al-Shehri", "role": "SYSTEM_ADMIN",
     "titleAr": "مشرف النظام", "titleEn": "System Administrator", "lang": "ar"},
    {"username": "reem", "ar": "ريم الدوسري", "en": "Reem Al-Dosari", "role": "AUDITOR",
     "titleAr": "المراجعة الداخلية", "titleEn": "Internal Auditor", "lang": "ar"},
]
for _u in USERS:
    _u["email"] = f"{_u['username']}@example.com"

BOARD_VOTERS = ["faisal", "khalid", "abdullah", "james", "sarah", "hind", "turki"]

BOARD = {
    "code": "AFQ-BOD", "nameAr": "مجلس الإدارة", "nameEn": "Board of Directors",
    "boardType": "BOARD_OF_DIRECTORS", "quorumType": "MAJORITY", "quorumRequired": 4,
    "majorityThresholdPercent": 50, "termStartDate": "2025-01-01", "termEndDate": "2027-12-31",
    "establishedDate": "2019-04-01", "hqLocation": "الرياض", "meetingFrequency": "QUARTERLY",
    "description": "مجلس إدارة مجموعة آفاق التنمية (منشأة وهمية لأغراض العرض) — Board of Directors of Afaq Development Group (fictional demo organisation)",
    "members": [("faisal", "CHAIRMAN"), ("khalid", "VICE_CHAIRMAN"), ("abdullah", "MEMBER"),
                ("james", "MEMBER"), ("sarah", "MEMBER"), ("hind", "MEMBER"), ("turki", "MEMBER"),
                ("lamar", "SECRETARY")],
}

COMMITTEES = [
    {"key": "audit", "code": "AFQ-AC", "nameAr": "لجنة المراجعة", "nameEn": "Audit Committee",
     "boardType": "AUDIT_COMMITTEE", "quorumRequired": 2,
     "members": [("james", "CHAIRMAN"), ("sarah", "MEMBER"), ("turki", "MEMBER"), ("lamar", "SECRETARY")]},
    {"key": "investment", "code": "AFQ-IC", "nameAr": "لجنة الاستثمار", "nameEn": "Investment Committee",
     "boardType": "INVESTMENT_COMMITTEE", "quorumRequired": 2,
     "members": [("abdullah", "CHAIRMAN"), ("khalid", "MEMBER"), ("hind", "MEMBER"), ("lamar", "SECRETARY")]},
    {"key": "executive", "code": "AFQ-EC", "nameAr": "اللجنة التنفيذية", "nameEn": "Executive Committee",
     "boardType": "EXECUTIVE_COMMITTEE", "quorumRequired": 2,
     "members": [("faisal", "CHAIRMAN"), ("khalid", "VICE_CHAIRMAN"), ("abdullah", "MEMBER"), ("lamar", "SECRETARY")]},
    {"key": "risk", "code": "AFQ-RC", "nameAr": "لجنة المخاطر", "nameEn": "Risk Committee",
     "boardType": "RISK_COMMITTEE", "quorumRequired": 2,
     "members": [("hind", "CHAIRMAN"), ("james", "MEMBER"), ("turki", "MEMBER"), ("lamar", "SECRETARY")]},
    {"key": "governance", "code": "AFQ-GC", "nameAr": "لجنة الحوكمة", "nameEn": "Governance Committee",
     "boardType": "GOVERNANCE_COMMITTEE", "quorumRequired": 2,
     "members": [("khalid", "CHAIRMAN"), ("sarah", "MEMBER"), ("james", "MEMBER"), ("lamar", "SECRETARY")]},
]

PROJECT_AR = "مشروع التوسع الاستراتيجي"
PROJECT_EN = "Strategic Expansion Project"
CONDITION_AR = "تقديم دراسة مخاطر محدّثة قبل اعتماد المرحلة الثانية"
CONDITION_EN = "Submit an updated risk assessment before approving the second phase"

LOC_AR = "المقر الرئيسي — الرياض، قاعة مجلس الإدارة"
# Meetings have one location field, read by Arabic and English users alike.
LOC_MEETING = "المقر الرئيسي، الرياض — قاعة مجلس الإدارة / Head office, Riyadh, Board Room"

# Meetings. status = final status the seed drives the meeting to.
# rsvp: username -> CONFIRMED / DECLINED / PENDING (PENDING = left as invited).
MEETINGS = [
    {"key": "bod01", "board": "board", "number": "BOD-01/2026",
     "titleAr": "اجتماع مجلس الإدارة الأول لعام 2026", "titleEn": "Board Meeting 01/2026",
     "start": "2026-03-15T09:00:00", "end": "2026-03-15T11:30:00", "status": "COMPLETED", "type": "PHYSICAL",
     "agenda": [("افتتاح الاجتماع والتحقق من اكتمال النصاب", "Opening and quorum check"),
                ("إطلاق مشروع التوسع الاستراتيجي — المرحلة الأولى", "Launch of the Strategic Expansion Project, Phase 1"),
                ("ميزانية دراسة الجدوى", "Feasibility study budget")]},
    {"key": "bod02", "board": "board", "number": "BOD-02/2026",
     "titleAr": "اجتماع مجلس الإدارة الثاني لعام 2026", "titleEn": "Board Meeting 02/2026",
     "start": "2026-06-14T09:00:00", "end": "2026-06-14T12:00:00", "status": "COMPLETED", "type": "HYBRID",
     "agenda": [("افتتاح الاجتماع والتحقق من اكتمال النصاب", "Opening and quorum check"),
                ("نتائج دراسة الجدوى لمشروع التوسع الاستراتيجي", "Feasibility study results, Strategic Expansion Project"),
                ("المرحلة الثانية من مشروع التوسع الاستراتيجي", "Phase 2 of the Strategic Expansion Project")]},
    {"key": "bod03", "board": "board", "number": "BOD-03/2026",
     "titleAr": "اجتماع مجلس الإدارة الثالث لعام 2026", "titleEn": "Board Meeting 03/2026",
     "start": "2026-09-20T09:00:00", "end": "2026-09-20T11:00:00", "status": "COMPLETED", "type": "PHYSICAL",
     "agenda": [("افتتاح الاجتماع والتحقق من اكتمال النصاب", "Opening and quorum check"),
                ("القوائم المالية الأولية للنصف الأول 2026", "Interim financial statements, H1 2026"),
                ("برنامج التحول الرقمي", "Digital transformation programme")]},
    {"key": "bod04", "board": "board", "number": "BOD-04/2026",
     "titleAr": "اجتماع مجلس الإدارة الرابع لعام 2026", "titleEn": "Board Meeting 04/2026",
     "start": "2026-12-22T09:00:00", "end": "2026-12-22T12:00:00", "status": "SCHEDULED", "type": "HYBRID",
     "rsvp": {"faisal": "CONFIRMED", "khalid": "CONFIRMED", "abdullah": "CONFIRMED", "james": "CONFIRMED",
              "sarah": "CONFIRMED", "hind": "PENDING", "turki": "DECLINED"},
     "agenda": [("افتتاح الاجتماع والتحقق من اكتمال النصاب", "Opening and quorum check"),
                ("اعتماد محضر الاجتماع الثالث لعام 2026", "Approval of the minutes of Board Meeting 03/2026"),
                ("متابعة قرارات المجلس السابقة", "Follow-up on previous board decisions"),
                ("التقرير المالي المحدّث", "Updated Financial Report"),
                ("اعتماد المرحلة الثانية من مشروع التوسع الاستراتيجي", "Approval of Phase 2 of the Strategic Expansion Project"),
                ("ما يستجد من أعمال", "Any other business")]},
    {"key": "bod01_27", "board": "board", "number": "BOD-01/2027",
     "titleAr": "اجتماع مجلس الإدارة الأول لعام 2027", "titleEn": "Board Meeting 01/2027",
     "start": "2027-02-16T09:00:00", "end": "2027-02-16T11:30:00", "status": "DRAFT", "type": "PHYSICAL",
     "agenda": [("اعتماد الخطة السنوية للمجلس 2027", "Approval of the board's 2027 annual plan")]},
    {"key": "ac04", "board": "audit", "number": "AC-04/2026",
     "titleAr": "اجتماع لجنة المراجعة الرابع لعام 2026", "titleEn": "Audit Committee Meeting 04/2026",
     "start": "2026-12-08T10:00:00", "end": "2026-12-08T11:30:00", "status": "COMPLETED", "type": "VIRTUAL",
     "agenda": [("تقرير المراجعة الداخلية للربع الثالث", "Internal audit report, Q3"),
                ("خطة المراجعة الداخلية 2027", "Internal audit plan 2027")]},
    {"key": "ic04", "board": "investment", "number": "IC-04/2026",
     "titleAr": "اجتماع لجنة الاستثمار الرابع لعام 2026", "titleEn": "Investment Committee Meeting 04/2026",
     "start": "2026-11-24T10:00:00", "end": "2026-11-24T12:00:00", "status": "COMPLETED", "type": "PHYSICAL",
     "agenda": [("تقييم الفرص الاستثمارية للمرحلة الثانية", "Assessment of Phase 2 investment opportunities")]},
    {"key": "ic05", "board": "investment", "number": "IC-05/2026",
     "titleAr": "اجتماع لجنة الاستثمار الخامس لعام 2026", "titleEn": "Investment Committee Meeting 05/2026",
     "start": "2026-12-01T10:00:00", "end": "2026-12-01T11:00:00", "status": "CANCELLED", "type": "VIRTUAL",
     "agenda": [("مراجعة محفظة الاستثمارات", "Investment portfolio review")]},
    {"key": "rc04", "board": "risk", "number": "RC-04/2026",
     "titleAr": "اجتماع لجنة المخاطر الرابع لعام 2026", "titleEn": "Risk Committee Meeting 04/2026",
     "start": "2026-12-16T13:00:00", "end": "2026-12-16T14:30:00", "status": "POSTPONED", "type": "HYBRID",
     "agenda": [("مراجعة دراسة المخاطر المحدّثة للمرحلة الثانية", "Review of the updated Phase 2 risk assessment")]},
    {"key": "gc03", "board": "governance", "number": "GC-03/2026",
     "titleAr": "اجتماع لجنة الحوكمة الثالث لعام 2026", "titleEn": "Governance Committee Meeting 03/2026",
     "start": "2026-10-12T11:00:00", "end": "2026-10-12T12:30:00", "status": "COMPLETED", "type": "PHYSICAL",
     "agenda": [("تحديث مصفوفة الصلاحيات", "Update of the delegation-of-authority matrix")]},
    {"key": "ec11", "board": "executive", "number": "EC-11/2026",
     "titleAr": "اجتماع اللجنة التنفيذية الحادي عشر لعام 2026", "titleEn": "Executive Committee Meeting 11/2026",
     "start": "2026-12-29T10:00:00", "end": "2026-12-29T11:30:00", "status": "SCHEDULED", "type": "PHYSICAL",
     "agenda": [("خطة تنفيذ المرحلة الثانية", "Phase 2 execution plan")]},
]

# Decisions. status is driven through the API (PATCH /decisions/{id}/status).
DECISIONS = [
    {"key": "d1", "number": "AFQ-BOD-2026-001", "meeting": "bod01", "issued": "2026-03-15", "due": "2026-05-31",
     "category": "STRATEGIC", "status": "COMPLETED", "progress": 100,
     "titleAr": "إطلاق مشروع التوسع الاستراتيجي (المرحلة الأولى) واعتماد ميزانية دراسة الجدوى بمبلغ 4.5 مليون ريال",
     "titleEn": "Launch of the Strategic Expansion Project (Phase 1) and approval of a SAR 4.5 million feasibility study budget",
     "description": "قرر المجلس في اجتماعه الأول لعام 2026 إطلاق المرحلة الأولى من مشروع التوسع الاستراتيجي، واعتماد ميزانية دراسة الجدوى بمبلغ 4.5 مليون ريال، وتكليف الإدارة التنفيذية بإعداد الدراسة وعرضها على المجلس. (منفّذ: سُلّمت الدراسة في 31 مايو 2026)\n\nThe Board, at Board Meeting 01/2026, launched Phase 1 of the Strategic Expansion Project and approved a SAR 4.5 million feasibility study budget. Status: completed (study delivered on 31 May 2026)."},
    {"key": "d2", "number": "AFQ-BOD-2026-002", "meeting": "bod02", "issued": "2026-06-14", "due": "2026-08-31",
     "category": "STRATEGIC", "status": "COMPLETED", "progress": 100,
     "titleAr": "اعتماد نتائج دراسة الجدوى لمشروع التوسع الاستراتيجي وتعيين مكتب إدارة المشروع",
     "titleEn": "Approval of the Strategic Expansion Project feasibility study and appointment of a project management office",
     "description": "اعتمد المجلس في اجتماعه الثاني لعام 2026 نتائج دراسة الجدوى، ووافق على تعيين مكتب مستقل لإدارة المرحلة الأولى من المشروع. (منفّذ: عُيّن المكتب في 30 أغسطس 2026)\n\nAt Board Meeting 02/2026 the Board approved the feasibility study results and the appointment of an independent project management office for Phase 1. Status: completed (office appointed on 30 August 2026)."},
    {"key": "d3", "number": "AFQ-BOD-2026-003", "meeting": "bod02", "issued": "2026-06-14", "due": "2026-11-30",
     "category": "STRATEGIC", "status": "OVERDUE", "progress": 60,
     "titleAr": "الموافقة المبدئية على المرحلة الثانية من مشروع التوسع الاستراتيجي بشرط تقديم دراسة مخاطر محدّثة قبل اعتمادها",
     "titleEn": "Approval in principle of Phase 2 of the Strategic Expansion Project, subject to an updated risk assessment before final approval",
     "description": "وافق المجلس في اجتماعه الثاني لعام 2026 مبدئياً على المرحلة الثانية من مشروع التوسع الاستراتيجي، على أن تلتزم الإدارة التنفيذية بما يلي قبل الاعتماد النهائي: «تقديم دراسة مخاطر محدّثة قبل اعتماد المرحلة الثانية». موعد التنفيذ 30 نوفمبر 2026. الحالة: لم يُستكمل الشرط بعد (متأخر).\n\nAt Board Meeting 02/2026 the Board approved Phase 2 of the Strategic Expansion Project in principle, on condition that management will \"Submit an updated risk assessment before approving the second phase\". Due 30 November 2026. Status: condition not yet met (overdue)."},
    {"key": "d4", "number": "AFQ-BOD-2026-004", "meeting": "bod03", "issued": "2026-09-20", "due": "2026-10-15",
     "category": "FINANCIAL", "status": "COMPLETED", "progress": 100,
     "titleAr": "اعتماد القوائم المالية الأولية للنصف الأول من عام 2026",
     "titleEn": "Approval of the interim financial statements for H1 2026",
     "description": "اعتمد المجلس القوائم المالية الأولية للنصف الأول من 2026 بعد توصية لجنة المراجعة.\n\nThe Board approved the H1 2026 interim financial statements on the Audit Committee's recommendation."},
    {"key": "d5", "number": "AFQ-BOD-2026-005", "meeting": "bod03", "issued": "2026-09-20", "due": "2027-03-31",
     "category": "IT", "status": "IN_PROGRESS", "progress": 35,
     "titleAr": "إطلاق برنامج التحول الرقمي للمجموعة",
     "titleEn": "Launch of the group digital transformation programme",
     "description": "وافق المجلس على إطلاق برنامج التحول الرقمي وتكليف اللجنة التنفيذية بمتابعته.\n\nThe Board launched the digital transformation programme and asked the Executive Committee to oversee it."},
]

PASSWORD_NOTE = "Demo stack only. Not a real credential."


# Minutes text per meeting (contentAr / contentEn). Status is driven through the API.
def _minutes(num_ar, num_en, date_ar, date_en, decs, absent_ar="", absent_en=""):
    dd = [d for d in DECISIONS if d["key"] in decs]
    ar = (f"محضر اجتماع مجلس الإدارة {num_ar} لعام 2026\n{date_ar}، الساعة 09:00، {LOC_AR}.\n"
          f"رأس الاجتماع د. فيصل الراشد، وتولّت أمانة السر لامار السالم. {absent_ar}\n"
          "افتتح الرئيس الاجتماع بعد التحقق من اكتمال النصاب، وناقش المجلس البنود المدرجة، وانتهى إلى القرارات التالية:\n" +
          "\n".join(f"- القرار {d['number']}: {d['titleAr']}." for d in dd))
    en = (f"Minutes of Board Meeting {num_en}\n{date_en}, 09:00, Head office, Riyadh, Board Room.\n"
          f"Chaired by Dr. Faisal Al-Rashid; secretary Lamar Al-Salem. {absent_en}\n"
          "The Chairman opened the meeting once the quorum was confirmed. The Board resolved:\n" +
          "\n".join(f"- Resolution {d['number']}: {d['titleEn']}." for d in dd))
    if "d3" in decs:
        ar += f"\nواشترط المجلس في القرار AFQ-BOD-2026-003: «{CONDITION_AR}»، على أن يُعرض ذلك على المجلس قبل 30 نوفمبر 2026. هذا الشرط مرتبط بمشروع التوسع الاستراتيجي."
        en += f"\nIn resolution AFQ-BOD-2026-003 the Board required management to \"{CONDITION_EN}\", to be presented before 30 November 2026. This condition belongs to the Strategic Expansion Project."
    return ar, en


MINUTES = [
    # key, meeting, target status, signers (in order; chair last) and how many have signed
    {"key": "min_bod01", "meeting": "bod01", "status": "SIGNED", "text": _minutes("الأول", "01/2026", "الأحد 15 مارس 2026", "Sunday 15 March 2026", ["d1"], "واعتذر عن الحضور تركي السبهان.", "Apologies: Turki Al-Sabhan."),
     "summary": "إطلاق المرحلة الأولى من مشروع التوسع الاستراتيجي — Launch of Phase 1 of the Strategic Expansion Project",
     "signers": ["lamar", "khalid", "faisal"], "signed": 3},
    {"key": "min_bod02", "meeting": "bod02", "status": "SIGNED", "text": _minutes("الثاني", "02/2026", "الأحد 14 يونيو 2026", "Sunday 14 June 2026", ["d2", "d3"]),
     "summary": "اعتماد دراسة الجدوى والموافقة المبدئية على المرحلة الثانية بشرط دراسة مخاطر محدّثة — Feasibility study approved; Phase 2 approved in principle subject to an updated risk assessment",
     "signers": ["lamar", "khalid", "faisal"], "signed": 3},
    {"key": "min_bod03", "meeting": "bod03", "status": "APPROVED", "text": _minutes("الثالث", "03/2026", "الأحد 20 سبتمبر 2026", "Sunday 20 September 2026", ["d4", "d5"], "واعتذرت عن الحضور هند المطلق.", "Apologies: Hind Al-Mutlaq."),
     "summary": "القوائم المالية الأولية للنصف الأول وبرنامج التحول الرقمي — H1 interim financial statements; digital transformation programme",
     "signers": ["lamar", "khalid", "abdullah", "faisal"], "signed": 2},
    {"key": "min_ac04", "meeting": "ac04", "status": "UNDER_REVIEW",
     "text": ("مسودة محضر اجتماع لجنة المراجعة الرابع لعام 2026 (8 ديسمبر 2026، اجتماع مرئي). ناقشت اللجنة تقرير المراجعة الداخلية للربع الثالث، وأوصت بمتابعة ثلاث ملاحظات متوسطة الأهمية، واطّلعت على مسودة خطة المراجعة الداخلية لعام 2027.",
              "Draft minutes of Audit Committee Meeting 04/2026 (8 December 2026, online). The Committee discussed the Q3 internal audit report, asked for follow-up on three medium-rated findings, and reviewed the draft 2027 internal audit plan."),
     "summary": "مسودة بانتظار المراجعة — Draft awaiting review", "signers": [], "signed": 0},
    {"key": "min_ic04", "meeting": "ic04", "status": "DRAFT",
     "text": ("مسودة محضر اجتماع لجنة الاستثمار الرابع لعام 2026: قيّمت اللجنة فرص الاستثمار للمرحلة الثانية ورأت انتظار دراسة المخاطر المحدّثة قبل التوصية.",
              "Draft minutes, Investment Committee Meeting 04/2026: the Committee assessed Phase 2 investment opportunities and will wait for the updated risk assessment before recommending."),
     "summary": "مسودة — Draft", "signers": [], "signed": 0},
]

TASKS = [
    # who is assigned, due, final status, decision key
    {"key": "t_risk", "assignee": "hind", "due": "2026-11-30", "status": "IN_PROGRESS", "decision": "d3", "priority": "URGENT",
     "titleAr": "تقديم دراسة مخاطر محدّثة قبل اعتماد المرحلة الثانية", "titleEn": "Submit an updated risk assessment before approving Phase 2",
     "description": "متابعة لشرط القرار AFQ-BOD-2026-003 (مشروع التوسع الاستراتيجي). Follow-up of the condition in resolution AFQ-BOD-2026-003."},
    {"key": "t_fin", "assignee": "abdullah", "due": "2026-12-17", "status": "COMPLETED", "decision": None, "priority": "NORMAL",
     "titleAr": "إعداد التقرير المالي المحدّث للاجتماع 04/2026", "titleEn": "Prepare the Updated Financial Report for meeting 04/2026", "description": ""},
    {"key": "t_pack", "assignee": "lamar", "due": "2026-12-20", "status": "IN_PROGRESS", "decision": None, "priority": "NORMAL",
     "titleAr": "تجهيز حزمة اجتماع مجلس الإدارة 04/2026", "titleEn": "Prepare the board pack for Board Meeting 04/2026", "description": ""},
    {"key": "t_audit", "assignee": "james", "due": "2027-01-05", "status": "NEW", "decision": None, "priority": "NORMAL",
     "titleAr": "مراجعة ملاحظات المراجعة الداخلية للربع الثالث", "titleEn": "Review the Q3 internal audit findings", "description": ""},
    {"key": "t_digital", "assignee": "khalid", "due": "2027-03-31", "status": "IN_PROGRESS", "decision": "d5", "priority": "NORMAL",
     "titleAr": "متابعة برنامج التحول الرقمي", "titleEn": "Oversee the digital transformation programme", "description": ""},
    {"key": "t_access", "assignee": "majed", "due": "2026-12-28", "status": "NEW", "decision": None, "priority": "NORMAL",
     "titleAr": "مراجعة صلاحيات المستخدمين قبل دورة 2027", "titleEn": "Review user access before the 2027 term",
     "description": "مراجعة الحسابات والأدوار فقط، دون الاطلاع على مستندات المجلس. Accounts and roles only, no board papers."},
    {"key": "t_compliance", "assignee": "reem", "due": "2027-01-15", "status": "NEW", "decision": None, "priority": "NORMAL",
     "titleAr": "مراجعة الامتثال لمتابعة قرارات المجلس 2026", "titleEn": "Compliance review of 2026 board decision follow-up",
     "description": "مراجعة داخلية لسجل متابعة القرارات. Internal audit of the decision follow-up record."},
]
