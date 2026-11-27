import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
import logging
from datetime import datetime
from html import escape
import json

from backend.database import Database
from backend.orchestrator import Orchestrator

# إعداد سجل تشخيص ORBITX
LOG_FILE = PROJECT_ROOT / "research_debug.log"
LOG_FILE = PROJECT_ROOT / "research_debug.log"

orbitx_logger = logging.getLogger("ORBITX")
orbitx_logger.setLevel(logging.INFO)

if not any(
    isinstance(handler, logging.FileHandler)
    and Path(handler.baseFilename).resolve() == LOG_FILE.resolve()
    for handler in orbitx_logger.handlers
):
    file_handler = logging.FileHandler(
        LOG_FILE,
        encoding="utf-8"
    )
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )
    )
    orbitx_logger.addHandler(file_handler)

orbitx_logger.propagate = False


st.set_page_config(
    page_title="Orbitx Dashboard",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)


def navigate_to(page_name):
    if page_name == "مهمة جديدة":
        st.session_state["research_input"] = ""
        st.session_state["new_task_notice"] = True
    st.session_state.page_navigation = page_name


def build_report_pdf(run):
    from fpdf import FPDF
    import unicodedata

    font_path = Path(__file__).resolve().parent / "fonts" / "Arabic.ttf"

    if not font_path.is_file():
        raise FileNotFoundError(
            "الخط غير موجود. ضعي Arabic.ttf داخل frontend/fonts."
        )

    result = run.get("result") or {}
    report = result.get("final_report")

    if not isinstance(report, dict):
        raise ValueError("لا يوجد تقرير محفوظ صالح للتصدير.")

    generated_at = datetime.now().astimezone()

    class OrbitxPDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 24)
            self.set_text_color(15, 42, 70)
            self.cell(
                0, 12, "ORBITX",
                new_x="LMARGIN", new_y="NEXT",
            )
            self.set_draw_color(40, 150, 190)
            self.line(18, self.get_y(), 192, self.get_y())
            self.ln(7)

        def footer(self):
            self.set_y(-14)
            self.set_font("Helvetica", size=9)
            self.set_text_color(100, 110, 125)
            self.cell(
                0, 8,
                f"ORBITX | Page {self.page_no()}",
                align="C",
            )

    pdf = OrbitxPDF()
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_font("Arabic", fname=str(font_path))
    pdf.set_text_shaping(True)
    pdf.set_title(f"ORBITX - Report {run.get('id', '')}")
    pdf.set_author("ORBITX")
    pdf.add_page()

    def write_text(value):
        if isinstance(value, (dict, list)):
            text = json.dumps(value, ensure_ascii=False, indent=2)
        else:
            text = str(value) if value is not None else ""

        if not text.strip():
            text = "غير متوفر"

        # كل فقرة تأخذ اتجاهها المناسب، عربيًا أو إنجليزيًا.
        for paragraph in text.splitlines():
            direction = next(
                (
                    unicodedata.bidirectional(char)
                    for char in paragraph
                    if unicodedata.bidirectional(char) in ("L", "R", "AL")
                ),
                "R",
            )
            align = "L" if direction == "L" else "R"

            pdf.set_font("Arabic", size=12)
            pdf.set_text_color(30, 42, 55)
            pdf.multi_cell(
                0, 8, paragraph or " ",
                align=align,
                new_x="LMARGIN",
                new_y="NEXT",
                wrapmode="CHAR",
            )
        pdf.ln(2)

    def section(title, content):
        # يمنع بقاء العنوان وحده عند نهاية الصفحة.
        if pdf.get_y() > pdf.h - 48:
            pdf.add_page()

        pdf.ln(3)
        pdf.set_font("Arabic", size=15)
        pdf.set_text_color(15, 65, 100)
        pdf.set_fill_color(233, 242, 249)
        pdf.multi_cell(
            0, 11, title,
            align="R",
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)

        if isinstance(content, list):
            if content:
                for index, entry in enumerate(content, 1):
                    if title in ("بيانات المهمة", "تقييم التقرير"):
                        write_text(entry)
                    else:
                        if isinstance(entry, (dict, list)):
                            entry_text = json.dumps(
                                entry,
                                ensure_ascii=False,
                                indent=2,
                            )
                        else:
                            entry_text = str(entry)

                        write_text(f"{index}. {entry_text}")
            else:
                write_text("لا توجد بيانات لهذا القسم.")
        else:
            write_text(content)

    status = run.get("status")
    status_text = {
        "completed": "مكتملة",
        "incomplete": "غير مكتملة",
        "error": "فشلت",
        "running": "قيد التنفيذ",
        "pending": "قيد الانتظار",
    }.get(status, status or "غير محددة")

    section("بيانات المهمة", [
        f"رقم المهمة: {run.get('id', 'غير متوفر')}",
        f"عنوان المهمة: {run.get('task', 'غير متوفر')}",
        f"الحالة: {status_text}",
        f"تاريخ تسجيل المهمة: {run.get('created_at', 'غير متوفر')}",
        "تاريخ إنشاء التقرير: "
        + generated_at.isoformat(sep=" ", timespec="seconds"),
    ])

    if status != "completed":
        section(
            "تنبيه",
            "هذه المهمة غير مكتملة؛ المخرجات لا تمثل تقريرًا مكتملًا "
            "ويجب مراجعتها قبل الاعتماد.",
        )

    section("الملخص", report.get("summary"))
    section("النتائج الرئيسية", report.get("key_findings") or [])
    section("التوصيات", report.get("recommendations") or [])

    if report.get("sources"):
        section("المصادر الواردة في التقرير", report["sources"])

    section("حالة مراجعة الأدلة", report.get("evidence_review_status"))
    section("تقييمات الأدلة", report.get("evidence_assessments") or [])
    section(
        "حدود مراجعة الأدلة",
        "الدعم النصي المحتمل لا يُعد تحققًا مستقلًا من صحة المعلومة أو موثوقية المصدر.",
    )
    research = result.get("research") or {}
    if isinstance(research, dict) and research.get("sources") and not report.get("sources"):
        section("المصادر المسجلة للبحث", research["sources"])
    section("فجوات الأدلة", report.get("evidence_gaps") or [])

    confidence = report.get("confidence")
    confidence_text = {
        "low": "منخفض",
        "medium": "متوسط",
        "high": "مرتفع",
    }.get(str(confidence).lower(), confidence or "غير محدد")

    approved = report.get("approved")
    approval_text = (
        "معتمد" if approved is True
        else "غير معتمد" if approved is False
        else "غير محدد"
    )

    score = report.get("review_score")
    section("تقييم التقرير", [
        f"مستوى الثقة: {confidence_text}",
        f"نتيجة المراجعة: {score if score is not None else 'غير متوفر'}",
        f"اعتماد المراجع: {approval_text}",
    ])

    return bytes(pdf.output())


def render_evidence_review(report):
    with st.container(border=True):
        st.markdown("#### مراجعة الأدلة")
        evidence_status = report.get(
            "evidence_review_status",
            "not_available"
        )

        if evidence_status == "no_detected_gaps":
            st.success(
                "لم تُكتشف فجوات في المطابقة النصية للنتائج مع المصادر."
            )
        elif evidence_status == "needs_evidence_review":
            st.warning(
                "بعض النتائج تحتاج إلى أدلة إضافية أو مراجعة."
            )
        else:
            st.info("مراجعة الأدلة غير متاحة.")

        assessments = report.get("evidence_assessments", [])

        supported = [
            item for item in assessments
            if isinstance(item, dict)
            and item.get("status") == "potentially_supported"
        ]

        needs_review = [
            item for item in assessments
            if isinstance(item, dict)
            and item.get("status") in [
                "weak_or_unmatched",
                "insufficient_evidence",
            ]
        ]

        not_assessed = [
            item for item in assessments
            if isinstance(item, dict)
            and item.get("status") == "not_assessed"
        ]

        st.markdown("#### النتائج ذات الدعم النصي المحتمل")
        if supported:
            for item in supported:
                st.write(f"✓ {item.get('finding', 'نتيجة غير محددة')}")
        else:
            st.caption("لا توجد نتائج في هذه الفئة.")

        st.markdown("#### نتائج تحتاج إلى أدلة إضافية")
        if needs_review:
            for item in needs_review:
                st.warning(
                    item.get("finding", "نتيجة غير محددة")
                )
                st.caption(
                    f"حالة التقييم: {item.get('status')}"
                )
        else:
            st.caption("لا توجد نتائج في هذه الفئة.")

        st.markdown("#### نتائج لم تُقيّم")
        if not_assessed:
            for item in not_assessed:
                st.write(
                    f"• {item.get('finding', 'نتيجة غير محددة')}"
                )
        else:
            st.caption("لا توجد نتائج غير مُقيّمة.")

        st.caption(
            "الدعم النصي المحتمل يعتمد على تشابه النص مع المصادر، "
            "ولا يُعد تحققًا مستقلًا من صحة المعلومة أو موثوقية المصدر."
        )
        if assessments:
            with st.expander("تفاصيل تقييمات الأدلة والمصادر المطابقة"):
                st.json(assessments)


def render_report(report, run_status):
    if run_status != "completed":
        st.warning(
            "المهمة تحتاج مراجعة؛ المخرجات لا تمثل تقريرًا مكتملًا معتمدًا.")

    with st.container(border=True):
        st.markdown("#### 📝 الملخص")
        st.write(report.get("summary") or "لا يوجد ملخص متوفر.")

    for title, field in [
        ("📊 النتائج الرئيسية", "key_findings"),
        ("💡 التوصيات", "recommendations"),
        ("🔍 فجوات الأدلة", "evidence_gaps"),
    ]:
        with st.container(border=True):
            st.markdown(f"#### {title}")
            entries = report.get(field)
            if isinstance(entries, list) and entries:
                for index, entry in enumerate(entries, 1):
                    st.markdown(
                        f'<div dir="auto" style="text-align:start; margin-bottom:12px; '
                        f'line-height:1.9; overflow-wrap:anywhere;">'
                        f'{index}. {escape(str(entry))}</div>',
                        unsafe_allow_html=True,
                    )
            elif entries:
                st.write(entries)
            else:
                st.caption("لا توجد بيانات لهذا القسم.")

    render_evidence_review(report)

    with st.container(border=True):
        st.markdown("#### ✅ تقييم التقرير")
        confidence = report.get("confidence")
        confidence_text = {
            "low": "منخفض", "medium": "متوسط", "high": "مرتفع",
        }.get(str(confidence).lower(), confidence or "غير محدد")
        approved = report.get("approved")
        approval_text = (
            "معتمد" if approved is True
            else "غير معتمد" if approved is False else "غير محدد"
        )
        score = report.get("review_score")
        st.write("**مستوى الثقة:**", confidence_text)
        st.write("**نتيجة المراجعة:**",
                 score if score is not None else "غير متوفر")
        st.write("**اعتماد المراجع:**", approval_text)


@st.cache_resource
def get_backend_services():
    database = Database()
    orchestrator = Orchestrator()
    return database, orchestrator


database, orchestrator = get_backend_services()

# نقرأ سمة Streamlit نفسها (وليس تفضيل نظام التشغيل) حتى يتغير التطبيق
# عندما يختار المستخدم Light أو Dark من قائمة Streamlit.
try:
    is_light_theme = st.context.theme.type == "light"
except Exception:
    is_light_theme = False

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
:root { --bg:#08111f; --panel:#101d30; --panel2:#14253b; --line:#223751; --text:#f2f6ff; --muted:#91a4bf; --cyan:#61d9ff; --purple:#9b8cff; --green:#59df9a; --sidebar:#0b1728; --input:#122238; --input-border:#2b4664; }
* { font-family:'Cairo', sans-serif; }
.stApp { background: radial-gradient(circle at 80% 0%, #132b4b 0, var(--bg) 38%); color:var(--text); }
[data-testid="stSidebar"] { background:#0b1728; border-right:1px solid var(--line); }
[data-testid="stSidebar"] * { direction:rtl; text-align:right; }
.block-container { padding:2rem 3rem 3rem; max-width:1500px; }
/* تصغير المسافات في القائمة الجانبية فقط */
/* ترتيب القائمة الجانبية */
[data-testid="stSidebarUserContent"] {
    padding: 1.5rem 1.25rem !important;
}

[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    gap: 0.75rem !important;
}

[data-testid="stSidebar"] h2 {
    margin: 0 !important;
    padding: 0.25rem 0 !important;
}

[data-testid="stSidebar"] h3 {
    margin: 0 !important;
    padding: 0.5rem 0 !important;
    line-height: 1.6 !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] {
    margin-top: 0.4rem;
}

[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 0.4rem !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    width: 100% !important;
    box-sizing: border-box;
    margin: 0 !important;
    padding: 8px 14px !important;
    min-height: 44px;
    border-radius: 12px;
}

[data-testid="stSidebar"] hr {
    margin: 0.75rem 0 !important;
}

[data-testid="stSidebar"] [data-testid="stAlert"] {
    padding: 12px !important;
    border-radius: 12px;
}

[data-testid="stSidebar"] [data-testid="stAlert"] p {
    font-size: 14px !important;
    line-height: 1.7 !important;
    margin: 0 !important;
}
.hero { background:linear-gradient(135deg,#162b47,#0e1b2d); border:1px solid #294766; border-radius:24px; padding:28px 32px; margin-bottom:22px; box-shadow:0 18px 50px #0003; }
.eyebrow { color:var(--cyan); font-size:14px; font-weight:700; letter-spacing:.5px; }
h1 { font-size:38px !important; margin:4px 0 !important; }
.sub { color:var(--muted); font-size:16px; }
.metric { background:var(--panel); border:1px solid var(--line); border-radius:18px; padding:20px; min-height:118px; }
.metric .label { color:var(--muted); font-size:14px; }
.metric .value { font-size:32px; font-weight:800; margin:4px 0; }
.metric .delta { color:var(--green); font-size:13px; }
.card { background:var(--panel); border:1px solid var(--line); border-radius:18px; padding:20px; height:100%; }
.card-title { display:flex; justify-content:space-between; align-items:center; font-size:18px; font-weight:700; margin-bottom:14px; }
.badge { background:#173a42; color:var(--green); border-radius:99px; padding:4px 10px; font-size:12px; }
.agent { background:var(--panel2); border-radius:14px; padding:13px; margin:9px 0; border:1px solid #26415e; }
.agent-row { display:flex; gap:12px; align-items:center; }
.avatar { width:38px; height:38px; border-radius:12px; display:grid; place-items:center; background:#263b67; font-size:20px; }
.agent-name { font-weight:700; } .agent-role { color:var(--muted); font-size:12px; }
.status { color:var(--green); font-size:12px; margin-right:auto; }
.progress { height:7px; background:#25384f; border-radius:10px; margin-top:11px; overflow:hidden; }
.fill { height:100%; border-radius:10px; background:linear-gradient(90deg,var(--purple),var(--cyan)); }
.activity { border-bottom:1px solid var(--line); padding:12px 0; } .activity:last-child { border:0; }
.activity small { color:var(--muted); }
.rtl { direction:rtl; text-align:right; }
/* اتجاه العربية داخل محتوى الصفحات */
[data-testid="stMain"] [data-testid="stMarkdownContainer"],
[data-testid="stMain"] [data-testid="stWidgetLabel"] {
    direction: rtl;
    text-align: right;
}

/* تحديد اتجاه الفقرات تلقائيًا لدعم النتائج الإنجليزية */
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li {
    unicode-bidi: plaintext;
    text-align: start;
}

div[data-testid="stButton"] button { border-radius:10px; border:1px solid #31577b; background:#173250; color:white; font-weight:700; }
div[data-testid="stButton"] button:hover { border-color:var(--cyan); color:var(--cyan); }
/* تصميم زجاجي وألوان مختلفة لعناصر التنقل الجانبية فقط */
[data-testid="stSidebar"] [data-testid="stRadio"] label { margin:7px 0; padding:9px 12px; border:1px solid rgba(151,203,255,.22); border-radius:14px; background:linear-gradient(135deg,rgba(76,155,210,.18),rgba(124,93,205,.12)); backdrop-filter:blur(12px); transition:all .2s ease; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { border-color:#8ce7ff; transform:translateX(-3px); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(1) { border-color:rgba(97,217,255,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(2) { border-color:rgba(89,223,154,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(3) { border-color:rgba(255,190,92,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(4) { border-color:rgba(235,112,145,.55); }
.stTextInput input, .stSelectbox div[data-baseweb="select"] { background:var(--input) !important; color:var(--text) !important; border-color:var(--input-border) !important; }

/* دعم الوضع الفاتح: نعيد تعريف كل الألوان المستخدمة بدل ترك Streamlit يخلط بينها */
@media (prefers-color-scheme: light) {
  :root { --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8; }
  .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:var(--text) !important; }
  [data-testid="stSidebar"] { background:var(--sidebar) !important; border-color:var(--line) !important; }
  .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; box-shadow:0 12px 35px rgba(39,73,105,.12) !important; }
  .metric, .card { background:var(--panel) !important; border-color:var(--line) !important; box-shadow:0 8px 24px rgba(39,73,105,.06); }
  .agent { background:var(--panel2) !important; border-color:var(--line) !important; }
  .avatar { background:#dce9f5 !important; }
  .progress { background:#d8e2ed !important; }
  .badge { background:#dff4ec !important; color:#14734f !important; }
  .sub, .metric .label, .agent-role, .activity small { color:var(--muted) !important; }
  .stTextInput input, .stSelectbox div[data-baseweb="select"] { background:#fff !important; color:#172235 !important; }
  [data-testid="stSidebar"] [data-testid="stRadio"] label { background:rgba(255,255,255,.72) !important; color:#172235 !important; }
}

/* Streamlit يضع سمة الوضع على عناصر مختلفة حسب الإصدار */
[data-theme="light"], body[data-theme="light"], .stApp[data-theme="light"] {
  --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8;
}
[data-theme="light"] .stApp, body[data-theme="light"] .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:var(--text) !important; }
[data-theme="light"] [data-testid="stSidebar"], body[data-theme="light"] [data-testid="stSidebar"] { background:var(--sidebar) !important; }
[data-theme="light"] .hero, body[data-theme="light"] .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; }
[data-theme="light"] .metric, [data-theme="light"] .card, body[data-theme="light"] .metric, body[data-theme="light"] .card { background:#fff !important; border-color:var(--line) !important; }
[data-theme="light"] .agent, body[data-theme="light"] .agent { background:var(--panel2) !important; border-color:var(--line) !important; }
[data-theme="light"] .progress, body[data-theme="light"] .progress { background:#d8e2ed !important; }
[data-theme="light"] .stTextInput input, [data-theme="light"] .stSelectbox div[data-baseweb="select"], body[data-theme="light"] .stTextInput input { background:#fff !important; color:#172235 !important; }
</style>
""", unsafe_allow_html=True)

if is_light_theme:
    st.markdown("""
    <style>
    :root { --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8; }
    .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:#172235 !important; }
    [data-testid="stSidebar"] { background:#eef3f8 !important; border-color:#d5dfeb !important; }
    [data-testid="stSidebar"] *, .stApp, .stApp p, .stApp label { color:#172235; }
    .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; box-shadow:0 12px 35px rgba(39,73,105,.12) !important; }
    .metric, .card { background:#ffffff !important; border-color:#d5dfeb !important; box-shadow:0 8px 24px rgba(39,73,105,.06); }
    .agent { background:#f1f5fa !important; border-color:#d5dfeb !important; }
    .avatar { background:#dce9f5 !important; }
    .progress { background:#d8e2ed !important; }
    .badge { background:#dff4ec !important; color:#14734f !important; }
    .sub, .metric .label, .agent-role, .activity small { color:#5d6d83 !important; }
    .stTextInput input, .stSelectbox div[data-baseweb="select"] { background:#fff !important; color:#172235 !important; border-color:#b7c6d8 !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label { background:rgba(255,255,255,.72) !important; color:#172235 !important; }
    /* أزرار الصفحة الرئيسية: نص أبيض واضح فوق الخلفية الداكنة */
    div[data-testid="stButton"] button,
    div[data-testid="stButton"] button p,
    div[data-testid="stButton"] button span { color:#ffffff !important; }
    div[data-testid="stButton"] button { background:#173250 !important; border-color:#31577b !important; }
    div[data-testid="stButton"] button:hover { background:#244d76 !important; border-color:#61d9ff !important; color:#ffffff !important; transform:translateY(-2px); box-shadow:0 8px 20px rgba(23,50,80,.24); }
    div[data-testid="stButton"] button:active { background:#10263e !important; transform:translateY(0); box-shadow:inset 0 2px 5px rgba(0,0,0,.25); }
    </style>
    """, unsafe_allow_html=True)
with st.sidebar:
    st.markdown("<h2 style='direction:ltr;text-align:left;color:#61d9ff'>✦ ORBITX</h2>",
                unsafe_allow_html=True)
    st.caption("مجتمع وكلاء الذكاء الاصطناعي")
    st.markdown("### لوحة التحكم")
    page = st.radio(
        "التنقل",
        ["نظرة عامة", "مهمة جديدة", "الوكلاء", "المهام", "التقارير"],
        label_visibility="collapsed",
        key="page_navigation"
    )

    st.divider()
    st.markdown("**حالة النظام**")

llm_ready = orchestrator.llm_client.is_configured()

with st.sidebar:
    if llm_ready:
        st.info("إعدادات النموذج مكتملة · الاتصال يحتاج تجربة تنفيذ")
    else:
        st.warning("النموذج غير مُهيّأ · يلزم استكمال الإعدادات مع مسؤول النظام")

today_label = datetime.now().strftime("%d / %m / %Y")
st.markdown(
    f"<div class='hero rtl'><div class='eyebrow'>لوحة قيادة المشروع · {today_label}</div>"
    "<h1>مرحبًا بك في ORBITX</h1><div class='sub'>"
    "تابع أداء الوكلاء، أدر المهام، وحوّل المعرفة إلى نتائج قابلة للتطبيق."
    "</div></div>",
    unsafe_allow_html=True,
)
if "active_task" not in st.session_state:
    st.session_state.active_task = ""
if "confirm_delete_run_id" not in st.session_state:
    st.session_state.confirm_delete_run_id = None

runs = database.get_recent_runs(100)

if page == "مهمة جديدة":

    st.markdown(
        "<div class='hero rtl'>"
        "<div class='eyebrow'>ORBITX · NEW RESEARCH TASK</div>"
        "<h1>إنشاء مهمة بحثية جديدة</h1>"
        "<div class='sub'>اكتبي هدف البحث ودعي الوكلاء يتولون تنفيذه.</div>"
        "</div>",
        unsafe_allow_html=True
    )

    st.markdown(
        "<div class='card rtl'>"
        "<div class='card-title'>تفاصيل المهمة "
        f"<span class='badge'>{'إعدادات النموذج مكتملة' if llm_ready else 'النموذج غير مُهيّأ'}</span></div>",
        unsafe_allow_html=True
    )

    if st.session_state.pop("new_task_notice", False):
        st.info("النموذج جاهز لإدخال مهمة جديدة.")

    with st.form("research_task_form"):
        research_task = st.text_area(
            "اكتبي المهمة البحثية",
            placeholder="مثال: حلّل أحدث اتجاهات الذكاء الاصطناعي...",
            height=130,
            key="research_input",
        )

        submitted = st.form_submit_button(
            "🚀 بدء تنفيذ المهمة",
            use_container_width=True
        )

    if submitted:
        if not research_task.strip():
            st.warning("اكتبي المهمة البحثية أولًا.")
        else:
            try:
                with st.spinner("يعمل ORBITX على تنفيذ المهمة..."):
                    result = orchestrator.run(research_task.strip())
                    result["task"] = research_task.strip()
                    run_id = database.save_run(result)

                    st.session_state.active_task = research_task.strip()
                    st.session_state["last_run_id"] = run_id

                if result.get("status") == "completed":
                    st.success("اكتملت المهمة بنجاح!")
                elif result.get("status") == "error":
                    st.error("حدث خطأ أثناء تنفيذ المهمة.")
                    st.write(result.get("error", "لا توجد تفاصيل إضافية."))
                else:
                    st.warning(
                        f"حالة المهمة: {result.get('status', 'unknown')}"
                    )

                st.rerun()

            except Exception as error:
                st.error(f"حدث خطأ أثناء تنفيذ المهمة: {error}")

    st.markdown("</div>", unsafe_allow_html=True)

if page == "نظرة عامة":
    st.button(
        "🚀 إنشاء مهمة جديدة",
        use_container_width=True,
        on_click=navigate_to,
        args=("مهمة جديدة",)
    )
    # 5 و6) التقرير النهائي وسجل المهام السابقة
    report_col, history_col = st.columns([1, 1])
    with report_col:
        st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>التقرير النهائي <span class='badge'>مخرجات الوكلاء</span></div>", unsafe_allow_html=True)
        if runs:
            latest_run = runs[0]
            result = latest_run.get("result", {})
            report = result.get("final_report")

            st.markdown(f"**المهمة:** {latest_run['task']}")

            if isinstance(report, dict):
                render_report(report, latest_run.get("status"))

                st.download_button(
                    "تنزيل التقرير",
                    data=str(report),
                    file_name=f"orbitx-report-{latest_run['id']}.txt",
                    use_container_width=True,
                )

            elif result.get("error"):
                st.error(result["error"])
            else:
                st.info("لم ينتج النظام تقريرًا نهائيًا لهذه المهمة.")
        else:
            st.caption("لا توجد تقارير محفوظة حتى الآن.")
        st.markdown("</div>", unsafe_allow_html=True)
    with history_col:
        st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>سجل المهام والتقارير السابقة <span class='badge'>History</span></div>", unsafe_allow_html=True)
        for item in runs[:5]:
            st.markdown(
                f"""
                <div class='activity'>
                    <b>{item['task'][:55]}</b><br>
                    <small>
                        رقم المهمة: {item['id']} ·
                        الحالة: {item['status']} ·
                        التاريخ: {item['created_at']}
                    </small>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if not runs:
            st.caption("لا توجد مهام محفوظة حتى الآن.")

if page == "نظرة عامة":
    cols = st.columns(4)

    total_tasks = len(runs)
    completed_tasks = sum(
        1 for item in runs
        if item.get("status") == "completed"
    )

    incomplete_tasks = sum(
        1 for item in runs
        if item.get("status") in [
            "incomplete",
            "error",
            "needs_attention",
            "needs_evidence_review",
        ]
    )

    completion_rate = (
        round(completed_tasks / total_tasks * 100)
        if total_tasks else 0
    )

    metrics = [
        ("إجمالي المهام", str(total_tasks), "من قاعدة البيانات"),
        ("المهام المكتملة", str(completed_tasks), "تنفيذ ناجح"),
        ("مهام تحتاج مراجعة", str(incomplete_tasks),
         "تحتاج انتباهًا أو أدلة إضافية"),
        ("نسبة الإنجاز", f"{completion_rate}%", "حسب المهام المسجلة"),
    ]

    for col, (label, value, delta) in zip(cols, metrics):
        col.markdown(
            f"<div class='metric rtl'><div class='label'>{label}</div><div class='value'>{value}</div><div class='delta'>↗ {delta}</div></div>",
            unsafe_allow_html=True
        )

    st.write("")
    left, right = st.columns([1.35, 1])

    with left:
        st.markdown(
            "<div class='card rtl'>"
            "<div class='card-title'>المهام المسجلة "
            "<span class='badge'>قاعدة البيانات</span></div>",
            unsafe_allow_html=True
        )

        if runs:
            for item in runs[:5]:
                status = item.get("status", "unknown")
                status_labels = {
                    "completed": "مكتملة",
                    "incomplete": "غير مكتملة",
                    "error": "فشلت",
                    "needs_attention": "تحتاج مراجعة",
                    "needs_evidence_review": "تحتاج مراجعة الأدلة",
                }

                st.markdown(f"**المهمة #{item['id']}**")
                st.write(item["task"])
                st.caption(
                    f"الحالة: {status_labels.get(status, status)}"
                    f" · التاريخ: {item['created_at']}"
                )
                st.divider()
        else:
            st.info("لا توجد مهام مسجلة حتى الآن.")

        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown(
            "<div class='card rtl'>"
            "<div class='card-title'>آخر المهام الفعلية "
            "<span class='badge'>سجل التنفيذ</span></div>",
            unsafe_allow_html=True
        )

        status_labels = {
            "completed": "مكتملة",
            "incomplete": "غير مكتملة",
            "error": "فشلت",
            "needs_attention": "تحتاج مراجعة",
            "needs_evidence_review": "تحتاج مراجعة الأدلة",
        }

        if runs:
            for item in runs[:5]:
                result = item.get("result", {})
                research = result.get("research", {})

                if not isinstance(research, dict):
                    research = {}

                web_search = research.get("web_search", {})

                if not isinstance(web_search, dict):
                    web_search = {}

                st.markdown(
                    f"**المهمة #{item['id']}**"
                )

                st.write(item.get("task", "مهمة بدون اسم"))

                status = item.get("status", "unknown")

                st.caption(
                    f"الحالة: {status_labels.get(status, status)}"
                    f" · التاريخ: {item.get('created_at', 'غير متاح')}"
                )

                result_count = web_search.get("result_count")
                fetched_count = web_search.get("fetched_count")

                if result_count is not None:
                    st.caption(
                        f"نتائج البحث: {result_count}"
                    )

                if fetched_count is not None:
                    st.caption(
                        f"صفحات تم جلبها: {fetched_count}"
                    )

                st.divider()

        else:
            st.info("لا توجد مهام مسجلة حتى الآن.")

        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    a, b, c = st.columns(3)
    with a:
        st.button(
            "＋ إنشاء مهمة جديدة",
            use_container_width=True,
            on_click=navigate_to,
            args=("مهمة جديدة",)
        )

    with b:
        st.button(
            "عرض الوكلاء",
            use_container_width=True,
            on_click=navigate_to,
            args=("الوكلاء",)
        )

    with c:
        st.button(
            "عرض التقارير →",
            use_container_width=True,
            on_click=navigate_to,
            args=("التقارير",)
        )

elif page == "الوكلاء":

    st.markdown("<div class='card rtl'><div class='card-title'>وكلاء Orbitx <span class='badge'>4 وكلاء مسجلون</span></div>", unsafe_allow_html=True)
    for icon, name, role, detail in [("🔎", "وكيل البحث", "Research Agent", "يجمع المصادر ويتحقق من موثوقيتها"), ("📊", "وكيل التحليل", "Analysis Agent", "يحوّل البيانات إلى رؤى وتوصيات"), ("📋", "وكيل الإدارة", "Manager Agent", "ينظّم العمل ويوزّع المهام على الوكلاء ويتابع تنفيذها."), ("🧪", "وكيل المراجعة", "Review Agent", "يراجع النتائج ويقترح التحسينات")]:
        st.markdown(
            f"<div class='agent-row agent'><div class='avatar'>{icon}</div><div><div class='agent-name'>{name}</div><div class='agent-role'>{role} · {detail}</div></div><span class='status'>● متصل</span></div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
elif page == "المهام":
    st.markdown(
        "<div class='card rtl'>"
        "<div class='card-title'>إدارة المهام "
        "<span class='badge'>قاعدة البيانات</span></div>",
        unsafe_allow_html=True
    )

    search_query = st.text_input(
        "ابحث عن مهمة",
        placeholder="اكتب اسم المهمة..."
    )

    status_filter = st.selectbox(
        "تصفية حسب الحالة",
        ["كل المهام", "مكتملة", "تحتاج مراجعة"]
    )

    filtered_runs = runs

    if search_query.strip():
        filtered_runs = [
            item for item in filtered_runs
            if search_query.strip().lower() in item["task"].lower()
        ]

    if status_filter == "مكتملة":
        filtered_runs = [
            item for item in filtered_runs
            if item["status"] == "completed"
        ]
    elif status_filter == "تحتاج مراجعة":
        filtered_runs = [
            item for item in filtered_runs
            if item.get("status") in [
                "incomplete",
                "error",
                "needs_attention",
                "needs_evidence_review",
            ]
        ]

    st.caption(f"عدد المهام المعروضة: {len(filtered_runs)}")

    if filtered_runs:
        for display_number, item in enumerate(filtered_runs, start=1):
            with st.expander(
                f"المهمة {display_number} — {item['task'][:70]}"
            ):
                st.write("**اسم المهمة:**", item["task"])
                st.write("**الحالة:**", item["status"])
                st.write("**تاريخ الإنشاء:**", item["created_at"])

                result = item.get("result", {})
                report = result.get("final_report")
                if isinstance(report, dict):
                    st.markdown("### التقرير النهائي")
                    st.write(report.get("summary", "لا يوجد ملخص."))

                    st.write(
                        "**مستوى الثقة:**",
                        report.get("confidence", "غير محدد")
                    )

                    st.write(
                        "**حالة مراجعة الأدلة:**",
                        report.get(
                            "evidence_review_status",
                            "غير متاحة"
                        )
                    )

                    for assessment in report.get(
                        "evidence_assessments", []
                    ):
                        if not isinstance(assessment, dict):
                            continue

                        finding = assessment.get(
                            "finding",
                            "نتيجة غير محددة"
                        )
                        status = assessment.get("status")

                        if status == "potentially_supported":
                            st.success(f"دعم نصي محتمل: {finding}")
                        elif status in [
                            "weak_or_unmatched",
                            "insufficient_evidence",
                        ]:
                            st.warning(f"تحتاج أدلة إضافية: {finding}")
                        elif status == "not_assessed":
                            st.info(f"لم تُقيّم: {finding}")

                    st.caption(
                        "التطابق النصي لا يثبت صحة المعلومة بشكل مستقل."
                    )
                elif result.get("error"):
                    st.error(result["error"])
                else:
                    st.info("لا يوجد تقرير نهائي لهذه المهمة.")
                st.divider()
                run_id = item["id"]
                if st.session_state.confirm_delete_run_id == run_id:
                    st.warning(
                        f"هل أنت متأكدة من حذف المهمة #{run_id} "
                        "ونتيجتها؟ لا يمكن التراجع عن هذا الإجراء."
                    )
                    confirm_col, cancel_col = st.columns(2)

                    with confirm_col:
                        if st.button(
                            "تأكيد الحذف",
                            key=f"confirm_delete_{run_id}",
                            use_container_width=True
                        ):
                            deleted = database.delete_run(run_id)

                            if deleted:
                                st.session_state.confirm_delete_run_id = None
                                st.success("تم حذف المهمة ونتيجتها.")
                                st.rerun()
                            else:
                                st.error("لم يتم العثور على المهمة.")

                    with cancel_col:
                        if st.button(
                            "إلغاء",
                            key=f"cancel_delete_{run_id}",
                            use_container_width=True
                        ):
                            st.session_state.confirm_delete_run_id = None
                            st.rerun()

                else:
                    if st.button(
                        "🗑️ حذف المهمة",
                        key=f"delete_run_{run_id}",
                        use_container_width=True
                    ):
                        st.session_state.confirm_delete_run_id = run_id
                        st.rerun()

    else:
        st.info("لا توجد مهام تطابق البحث أو التصفية.")

    st.markdown("</div>", unsafe_allow_html=True)

elif page == "التقارير":
    st.markdown(
        "<div class='card rtl'>"
        "<div class='card-title'>التقارير والمخرجات "
        "<span class='badge'>تقارير ORBITX</span></div>",
        unsafe_allow_html=True
    )
    reports = []
    for item in runs:
        result = item.get("result", {})
        report = result.get("final_report")

        if isinstance(report, dict):
            reports.append((item, report))
    st.markdown("### التقارير المحفوظة")
    st.caption(f"عدد التقارير المتاحة: {len(reports)}")
    if reports:
        for display_number, (item, report) in enumerate(reports, start=1):
            run_id = item.get("id", "unknown")
            status = item.get("status", "unknown")
            with st.expander(
                f"التقرير {display_number} — {item.get('task', 'مهمة بدون اسم')[:65]}"
            ):
                st.write("**تاريخ الإنشاء:**", item.get("created_at"))
                st.write("**حالة المهمة:**", status)
                render_report(report, status)
                evidence_status = report.get(
                    "evidence_review_status", "not_available")
                assessments = report.get("evidence_assessments", [])
                # إنشاء نسخة نصية فعلية من التقرير
                report_lines = [
                    "ORBITX - Research Report",
                    "=" * 50,
                    f"Task ID: {run_id}",
                    f"Task: {item.get('task', '')}",
                    f"Date: {item.get('created_at', '')}",
                    f"Task Status: {status}",
                    "",
                    "SUMMARY",
                    report.get("summary", ""),
                    "",
                    "KEY FINDINGS",
                ]
                for finding in report.get("key_findings", []):
                    report_lines.append(f"- {finding}")

                report_lines.extend(["", "RECOMMENDATIONS"])

                for recommendation in report.get("recommendations", []):
                    report_lines.append(f"- {recommendation}")

                report_lines.extend([
                    "",
                    "EVIDENCE REVIEW",
                    f"Status: {evidence_status}",
                ])
                for assessment in assessments:
                    if isinstance(assessment, dict):
                        report_lines.append(
                            f"- [{assessment.get('status', 'unknown')}] "
                            f"{assessment.get('finding', '')}"
                        )
                report_lines.extend(["", "EVIDENCE GAPS"])
                for gap in report.get("evidence_gaps", []):
                    report_lines.append(f"- {gap}")
                report_lines.extend([
                    "",
                    "FINAL EVALUATION",
                    f"Confidence: {report.get('confidence', 'unknown')}",
                    f"Review Score: {report.get('review_score', 0)}",
                    f"Reviewer Approved: {report.get('approved', False)}",
                    "",
                    "Note: Potential textual support does not independently "
                    "verify factual accuracy or source reliability.",
                ])
                report_lines.extend([
                    "", "FULL STORED REPORT",
                    json.dumps(report, ensure_ascii=False, indent=2),
                ])
                report_text = "\n".join(str(line) for line in report_lines)
                st.download_button(
                    "تنزيل التقرير الكامل",
                    data=report_text,
                    file_name=f"ORBITX-report-{run_id}.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key=f"download_report_{run_id}",
                )

                pdf_key = f"prepared_pdf_{item['id']}"

                # نتأكد أن النسخة المجهزة تخص بيانات التقرير الحالية.
                pdf_signature = json.dumps(
                    item,
                    ensure_ascii=False,
                    sort_keys=True,
                    default=str,
                )

                saved_pdf = st.session_state.get(pdf_key)
                if saved_pdf and saved_pdf["signature"] != pdf_signature:
                    del st.session_state[pdf_key]

                if st.button(
                    "📄 تجهيز نسخة PDF",
                    key=f"prepare_pdf_{item['id']}",
                    use_container_width=True,
                ):
                    try:
                        with st.spinner("جارٍ تجهيز التقرير..."):
                            pdf_data = build_report_pdf(item)

                        st.session_state[pdf_key] = {
                            "signature": pdf_signature,
                            "data": pdf_data,
                        }
                        st.success("التقرير جاهز للتنزيل.")

                    except Exception as error:
                        st.error(f"تعذّر تجهيز PDF: {error}")

                if pdf_key in st.session_state:
                    st.download_button(
                        "⬇️ تنزيل التقرير — PDF",
                        data=st.session_state[pdf_key]["data"],
                        file_name=f"ORBITX-report-{item['id']}.pdf",
                        mime="application/pdf",
                        key=f"download_pdf_{item['id']}",
                        use_container_width=True,
                    )
                    st.caption(
                        "يُحدَّث تاريخ إنشاء الملف عند إعادة تجهيزه."
                    )

                st.download_button(
                    "⬇️ تنزيل التقرير — JSON",
                    data=json.dumps(report, ensure_ascii=False, indent=2),
                    file_name=f"orbitx-report-{item['id']}.json",
                    mime="application/json",
                    key=f"download_saved_report_{item['id']}",
                    use_container_width=True,
                )
    else:
        st.info("لا توجد تقارير محفوظة حتى الآن.")
    st.markdown("</div>", unsafe_allow_html=True)
