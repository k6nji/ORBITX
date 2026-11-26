import streamlit as st
from datetime import datetime
from backend.database import Database
from backend.orchestrator import Orchestrator

st.set_page_config(page_title="Orbitx Dashboard", page_icon="✦", layout="wide", initial_sidebar_state="expanded")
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
    page = st.radio("التنقل", ["نظرة عامة", "الوكلاء", "المهام", "التقارير"], label_visibility="collapsed")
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

runs = database.get_recent_runs(100)

if page == "نظرة عامة":
    # 3) إدخال المهمة البحثية وتشغيلها
    st.markdown(
    "<div class='card rtl'>"
    "<div class='card-title'>ابدأ مهمة بحثية جديدة "
    "<span class='badge'>AI Powered</span></div>",
    unsafe_allow_html=True
)
    with st.form("research_task_form"):
        research_task = st.text_area("اكتب المهمة البحثية", placeholder="مثال: حلّل أحدث اتجاهات وكلاء الذكاء الاصطناعي واكتب أهم الفرص والتحديات...", height=90, label_visibility="visible")
        submitted = st.form_submit_button("🚀 بدء تنفيذ المهمة", use_container_width=True)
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

                st.markdown("### فجوات الأدلة")
                for gap in report.get("evidence_gaps", []):
                    st.write(f"- {gap}")

                st.write("مستوى الثقة:", report.get("confidence", "غير محدد"))
                st.write("نتيجة المراجعة:", report.get("review_score", 0))
                st.write("اعتماد المراجع:", report.get("approved", False))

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
        if item["status"] == "completed"
    )

    incomplete_tasks = sum(
        1 for item in runs
        if item["status"] in ["incomplete", "error"]
    )

    completion_rate = (
        round(completed_tasks / total_tasks * 100)
        if total_tasks else 0
    )

    metrics = [
        ("إجمالي المهام", str(total_tasks), "من قاعدة البيانات"),
        ("المهام المكتملة", str(completed_tasks), "تنفيذ ناجح"),
        ("المهام غير المكتملة", str(incomplete_tasks), "تحتاج مراجعة"),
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
            "<div class='card rtl'><div class='card-title'>نشاط الوكلاء "
            "<span class='badge'>اليوم</span></div>",
            unsafe_allow_html=True
        )

        for icon, title, detail in [
            ("🔎", "وكيل البحث جمع 12 مصدرًا", "منذ 8 دقائق"),
            ("🧠", "وكيل التحليل اكتشف 3 رؤى جديدة", "منذ 24 دقيقة"),
            ("✅", "اكتملت مهمة التقرير الأسبوعي", "منذ ساعة"),
            ("🤝", "بدأت مراجعة مشتركة", "منذ ساعتين")
        ]:
            st.markdown(
                f"<div class='activity'><b>{icon} &nbsp;{title}</b><br><small>{detail}</small></div>",
                unsafe_allow_html=True
            )

        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    a, b, c = st.columns(3)

    with a:
        st.button("＋ إنشاء مهمة جديدة", use_container_width=True)

    with b:
        st.button("＋ إضافة وكيل", use_container_width=True)

    with c:
        st.button("عرض آخر تقرير →", use_container_width=True)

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
        ["كل المهام", "مكتملة", "غير مكتملة"]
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

    elif status_filter == "غير مكتملة":
        filtered_runs = [
            item for item in filtered_runs
            if item["status"] in ["incomplete", "error"]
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

                elif result.get("error"):
                    st.error(result["error"])

                else:
                    st.info("لا يوجد تقرير نهائي لهذه المهمة.")

    else:
        st.info("لا توجد مهام تطابق البحث أو التصفية.")

    st.markdown("</div>", unsafe_allow_html=True)

else:
    st.markdown("<div class='card rtl'><div class='card-title'>التقارير والمخرجات</div><p style='color:#91a4bf'>ستظهر هنا التقارير التي ينتجها الوكلاء بعد اكتمال المهام ومراجعتها.</p>", unsafe_allow_html=True)
    st.download_button("تنزيل تقرير تجريبي", "Orbitx weekly report\nStatus: Demo", "orbitx-report.txt", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)
