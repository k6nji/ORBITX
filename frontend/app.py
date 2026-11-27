
import streamlit as st
import logging
from pathlib import Path
from datetime import datetime

from backend.database import Database
from backend.orchestrator import Orchestrator


# إعداد سجل تشخيص ORBITX
PROJECT_ROOT = Path(__file__).resolve().parent.parent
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
    st.session_state.page_navigation = page_name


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
.stApp { background: radial-gradient(circle at 80% ,0%, #132b4b 0, var(--bg) 38%); color:var(--text); }
[data-testid="stSidebar"] { background:#0b1728; border-right:1px solid var(--line); }
[data-testid="stSidebar"] * { direction:rtl; text-align:right; }
.block-container { padding:2rem 3rem 3rem; max-width:1500px; }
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
    st.markdown("<h2 style='direction:ltr;text-align:left;color:#61d9ff'>✦ ORBITX</h2>", unsafe_allow_html=True)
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

if llm_ready:
    st.success("النظام جاهز · نموذج الذكاء الاصطناعي متصل")
else:
    st.warning("النظام يعمل دون نموذج ذكاء اصطناعي")

st.markdown("""<div class='hero rtl'><div class='eyebrow'>لوحة قيادة المشروع · الثلاثاء 17 نوفمبر 2026</div><h1>مرحبًا بك في Orbitx </h1><div class='sub'>تابع أداء الوكلاء، أدر المهام، وحوّل المعرفة إلى نتائج قابلة للتطبيق.</div></div>""", unsafe_allow_html=True)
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
        "<span class='badge'>AI Powered</span></div>",
        unsafe_allow_html=True
    )

    with st.form("research_task_form"):
        research_task = st.text_area(
            "اكتبي المهمة البحثية",
            placeholder="مثال: حلّل أحدث اتجاهات الذكاء الاصطناعي...",
            height=130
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
                st.markdown("### الملخص")
                st.write(report.get("summary", "لا يوجد ملخص."))

                st.markdown("### النتائج الرئيسية")
                for finding in report.get("key_findings", []):
                    st.write(f"- {finding}")

                st.markdown("### التوصيات")
                for recommendation in report.get("recommendations", []):
                    st.write(f"- {recommendation}")
                st.markdown("### مراجعة الأدلة")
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

                st.markdown("#### فجوات الأدلة")
                evidence_gaps = report.get("evidence_gaps", [])

                if evidence_gaps:
                    for gap in evidence_gaps:
                        st.write(f"- {gap}")
                else:
                    st.caption("لا توجد فجوات مسجلة.")

                st.markdown("#### مستوى الثقة والمراجعة")
                st.write(
                    "مستوى الثقة:",
                    report.get("confidence", "غير محدد")
                )
                st.write(
                    "نتيجة المراجعة:",
                    report.get("review_score", 0)
                )
                st.write(
                    "اعتماد المراجع:",
                    report.get("approved", False)
                )

                st.caption(
                    "ملاحظة: الدعم النصي المحتمل يعتمد على تشابه نص النتيجة "
                    "مع محتوى المصادر، ولا يُعد تحققًا مستقلًا من صحة المعلومة "
                    "أو موثوقية المصدر."
                )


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
        ("مهام تحتاج مراجعة", str(incomplete_tasks), "تحتاج انتباهًا أو أدلة إضافية"),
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
            "＋ إضافة وكيل",
            use_container_width=True,
            on_click=navigate_to,
            args=("الوكلاء",)
        )

    with c:
        st.button(
            "عرض آخر تقرير →",
            use_container_width=True,
            on_click=navigate_to,
            args=("التقارير",)
        )

elif page == "الوكلاء":



    st.markdown("<div class='card rtl'><div class='card-title'>وكلاء Orbitx <span class='badge'>4 وكلاء مسجلون</span></div>", unsafe_allow_html=True)
    for icon, name, role, detail in [("🔎","وكيل البحث","Research Agent","يجمع المصادر ويتحقق من موثوقيتها"),("📊","وكيل التحليل","Analysis Agent","يحوّل البيانات إلى رؤى وتوصيات"),("📋", "وكيل الإدارة", "Manager Agent", "ينظّم العمل ويوزّع المهام على الوكلاء ويتابع تنفيذها."),("🧪","وكيل المراجعة","Review Agent","يراجع النتائج ويقترح التحسينات")]:
        st.markdown(f"<div class='agent-row agent'><div class='avatar'>{icon}</div><div><div class='agent-name'>{name}</div><div class='agent-role'>{role} · {detail}</div></div><span class='status'>● متصل</span></div>", unsafe_allow_html=True)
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
        for item in filtered_runs:
            with st.expander( f"المهمة #{item['id']} — {item['task'][:70]}" ):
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
        for item, report in reports:
            run_id = item.get("id", "unknown")
            status = item.get("status", "unknown")
            with st.expander(
                f"التقرير #{run_id} — {item.get('task', 'مهمة بدون اسم')[:65]}"
            ):
                st.write("**تاريخ الإنشاء:**", item.get("created_at"))
                st.write("**حالة المهمة:**", status)
                st.markdown("#### الملخص")
                st.write(report.get("summary", "لا يوجد ملخص."))
                st.markdown("#### النتائج الرئيسية")
                findings = report.get("key_findings", [])
                if findings:
                    for finding in findings:
                        st.write(f"- {finding}")
                else:
                    st.caption("لا توجد نتائج رئيسية.")
                st.markdown("#### التوصيات")
                recommendations = report.get("recommendations", [])
                if recommendations:
                    for recommendation in recommendations:
                        st.write(f"- {recommendation}")
                else:
                    st.caption("لا توجد توصيات.")
                st.markdown("#### مراجعة الأدلة")
                evidence_status = report.get(
                    "evidence_review_status",
                    "not_available"
                )
                st.write("حالة مراجعة الأدلة:", evidence_status)
                assessments = report.get("evidence_assessments", [])
                if assessments:
                    for assessment in assessments:
                        if not isinstance(assessment, dict):
                            continue
                        finding = assessment.get(
                            "finding", "نتيجة غير محددة"
                        )
                        evidence_state = assessment.get("status")
                        if evidence_state == "potentially_supported":
                            st.success(f"دعم نصي محتمل: {finding}")
                        elif evidence_state in [
                            "weak_or_unmatched",
                            "insufficient_evidence",
                        ]:
                            st.warning(f"تحتاج أدلة إضافية: {finding}")
                        elif evidence_state == "not_assessed":
                            st.info(f"لم تُقيّم: {finding}")
                else:
                    st.caption("لا توجد تقييمات أدلة محفوظة لهذا التقرير.")
                st.markdown("#### فجوات الأدلة")
                for gap in report.get("evidence_gaps", []):
                    st.write(f"- {gap}")
                st.markdown("#### التقييم النهائي")
                st.write("مستوى الثقة:", report.get("confidence", "غير محدد"))
                st.write("نتيجة المراجعة:", report.get("review_score", 0))
                st.write("اعتماد المراجع:", report.get("approved", False))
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
                report_text = "\n".join(report_lines)
                st.download_button(
                    "تنزيل التقرير الكامل",
                    data=report_text,
                    file_name=f"ORBITX-report-{run_id}.txt",
                    mime="text/plain",
                    use_container_width=True,
                    key=f"download_report_{run_id}",
                )
    else:
        st.info("لا توجد تقارير محفوظة حتى الآن.")
    st.markdown("</div>", unsafe_allow_html=True)