import streamlit as st
from datetime import datetime

st.set_page_config(page_title="Orbitx Dashboard", page_icon="✦", layout="wide", initial_sidebar_state="expanded")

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
    st.success("جميع الأنظمة تعمل")
    st.caption("آخر تحديث: منذ دقيقتين")

st.markdown("""<div class='hero rtl'><div class='eyebrow'>لوحة قيادة المشروع · الثلاثاء 17 نوفمبر 2026</div><h1>مرحبًا بك في Orbitx 👋</h1><div class='sub'>تابع أداء الوكلاء، أدر المهام، وحوّل المعرفة إلى نتائج قابلة للتطبيق.</div></div>""", unsafe_allow_html=True)

# بيانات Demo مؤقتة؛ يستبدلها فريق الـ Backend لاحقًا بطلبات API أو قاعدة بيانات.
if "task_history" not in st.session_state:
    st.session_state.task_history = [
        {"task": "تحليل سوق أدوات الذكاء الاصطناعي", "status": "قيد التنفيذ", "date": "اليوم", "report": "مسودة تحليل أولية"},
        {"task": "إعداد التقرير الأسبوعي", "status": "مكتملة", "date": "أمس", "report": "التقرير الأسبوعي جاهز"},
    ]
if "active_task" not in st.session_state:
    st.session_state.active_task = ""

if page == "نظرة عامة":
    # 3) إدخال المهمة البحثية وتشغيلها
    st.markdown("<div class='card rtl'><div class='card-title'>ابدأ مهمة بحثية جديدة <span class='badge'>Demo · جاهز للـ Backend</span></div>", unsafe_allow_html=True)
    with st.form("research_task_form"):
        research_task = st.text_area("اكتب المهمة البحثية", placeholder="مثال: حلّل أحدث اتجاهات وكلاء الذكاء الاصطناعي واكتب أهم الفرص والتحديات...", height=90, label_visibility="visible")
        submitted = st.form_submit_button("🚀 بدء تنفيذ المهمة", use_container_width=True)
    if submitted:
        if research_task.strip():
            st.session_state.active_task = research_task.strip()
            st.session_state.task_history.insert(0, {"task": research_task.strip(), "status": "قيد التنفيذ", "date": "الآن", "report": "بانتظار اكتمال الوكلاء"})
            st.success("تم إنشاء المهمة وبدء توزيعها على الوكلاء — هذه محاكاة مؤقتة حتى يتم ربط الـ Backend.")
        else:
            st.warning("اكتب المهمة البحثية أولًا.")
    st.markdown("</div>", unsafe_allow_html=True)

    # 2) وكلاء ORBTIX الأربعة ووظيفة كل واحد
    st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>وكلاء ORBTIX الأربعة <span class='badge'>4 Agents</span></div>", unsafe_allow_html=True)
    agent_data = [("🔎", "وكيل البحث", "Research Agent", "يجمع المصادر، يتحقق من موثوقيتها، ويستخرج المعلومات المطلوبة."), ("🧠", "وكيل التحليل", "Analysis Agent", "يحلل البيانات والمصادر ويحوّلها إلى رؤى واستنتاجات."), ("⚙️", "وكيل التطوير", "Development Agent", "يحوّل الأفكار والاستنتاجات إلى حلول وتطبيقات عملية."), ("✅", "وكيل المراجعة", "Review Agent", "يراجع النتائج، يكتشف الأخطاء، ويحسّن جودة التقرير النهائي.")]
    agent_cols = st.columns(4)
    for col, (icon, name, role, description) in zip(agent_cols, agent_data):
        with col:
            st.markdown(f"<div class='agent rtl' style='min-height:145px'><div style='font-size:27px'>{icon}</div><div class='agent-name'>{name}</div><div class='agent-role'>{role}</div><p style='font-size:12px;color:var(--muted)'>{description}</p></div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    # 4) مراحل التنفيذ وحالة كل وكيل
    st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>مراحل تنفيذ المهمة <span class='badge'>تتبع مباشر</span></div>", unsafe_allow_html=True)
    stages = [("1", "التخطيط والتوزيع", "تحديد المطلوب وتوزيع الأدوار", "مكتملة", 100), ("2", "البحث وجمع المصادر", "يجمع وكيل البحث المصادر ذات الصلة", "قيد التنفيذ", 72), ("3", "التحليل والتطوير", "تحليل النتائج وتحويلها إلى حلول", "قيد الانتظار", 30), ("4", "المراجعة وإنتاج التقرير", "مراجعة المخرجات وتجهيز التقرير النهائي", "قيد الانتظار", 0)]
    for number, title, detail, status, progress in stages:
        status_color = "#16845c" if status == "مكتملة" else ("#087ea5" if status == "قيد التنفيذ" else "#8a98aa")
        st.markdown(f"<div class='agent'><div style='display:flex;align-items:center;gap:12px'><b style='background:#6854c7;color:white;border-radius:50%;width:28px;height:28px;text-align:center;padding-top:3px'>{number}</b><div style='flex:1'><b>{title}</b><br><small style='color:var(--muted)'>{detail}</small></div><span style='color:{status_color};font-size:12px'>{status}</span></div><div class='progress'><div class='fill' style='width:{progress}%'></div></div></div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

    # 5 و6) التقرير النهائي وسجل المهام السابقة
    report_col, history_col = st.columns([1, 1])
    with report_col:
        st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>التقرير النهائي <span class='badge'>مخرجات الوكلاء</span></div>", unsafe_allow_html=True)
        if st.session_state.active_task:
            st.info("التقرير قيد التجهيز. سيظهر هنا بعد انتهاء الوكلاء من العمل.")
            st.markdown(f"**المهمة الحالية:** {st.session_state.active_task}")
        else:
            st.caption("لا يوجد تقرير نهائي بعد. اكتب مهمة بحثية واضغط بدء التنفيذ.")
        st.download_button("⬇️ تنزيل التقرير", "Orbitx Demo Report\n\nسيتم استبدال هذا التقرير بمخرجات الـ Backend.", "orbitx-report.txt", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with history_col:
        st.markdown("<div class='card rtl' style='margin-top:18px'><div class='card-title'>سجل المهام والتقارير السابقة <span class='badge'>History</span></div>", unsafe_allow_html=True)
        for item in st.session_state.task_history[:5]:
            st.markdown(f"<div class='activity'><b>{item['task'][:55]}</b><br><small>{item['date']} · {item['status']} · {item['report']}</small></div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

if page == "نظرة عامة":
    cols = st.columns(4)
    metrics = [("المهام النشطة", "24", "+12% هذا الأسبوع"), ("الوكلاء المتصلون", "08", "كلهم متاحون"), ("نسبة الإنجاز", "78%", "+8% من الأمس"), ("التقارير الجاهزة", "16", "+4 هذا الأسبوع")]
    for col, (label, value, delta) in zip(cols, metrics):
        col.markdown(f"<div class='metric rtl'><div class='label'>{label}</div><div class='value'>{value}</div><div class='delta'>↗ {delta}</div></div>", unsafe_allow_html=True)
    st.write("")
    left, right = st.columns([1.35, 1])
    with left:
        st.markdown("<div class='card rtl'><div class='card-title'>المهام الحالية <span class='badge'>تحديث مباشر</span></div>", unsafe_allow_html=True)
        tasks = [("تحليل سوق أدوات الذكاء الاصطناعي", "بحث وتحليل", 82, "قيد التنفيذ"), ("مقارنة حلول تخزين المعرفة", "تطوير", 56, "قيد التنفيذ"), ("إعداد التقرير الأسبوعي", "مراجعة", 100, "مكتملة"), ("جمع مصادر مشروع Orbitx", "بحث وتعلم", 35, "قيد التنفيذ")]
        for name, kind, progress, status in tasks:
            color = "#59df9a" if status == "مكتملة" else "#61d9ff"
            st.markdown(f"<div class='agent'><div style='display:flex;justify-content:space-between'><b>{name}</b><span style='color:{color};font-size:12px'>{status}</span></div><small style='color:#91a4bf'>{kind} · {progress}%</small><div class='progress'><div class='fill' style='width:{progress}%'></div></div></div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with right:
        st.markdown("<div class='card rtl'><div class='card-title'>نشاط الوكلاء <span class='badge'>اليوم</span></div>", unsafe_allow_html=True)
        for icon, title, detail in [("🔎", "وكيل البحث جمع 12 مصدرًا", "منذ 8 دقائق"), ("🧠", "وكيل التحليل اكتشف 3 رؤى جديدة", "منذ 24 دقيقة"), ("✅", "اكتملت مهمة التقرير الأسبوعي", "منذ ساعة"), ("🤝", "بدأت مراجعة مشتركة", "منذ ساعتين")]:
            st.markdown(f"<div class='activity'><b>{icon} &nbsp;{title}</b><br><small>{detail}</small></div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    st.write("")
    a, b, c = st.columns(3)
    with a: st.button("＋ إنشاء مهمة جديدة", use_container_width=True)
    with b: st.button("＋ إضافة وكيل", use_container_width=True)
    with c: st.button("عرض آخر تقرير →", use_container_width=True)
elif page == "الوكلاء":
    st.markdown("<div class='card rtl'><div class='card-title'>وكلاء Orbitx <span class='badge'>8 متصلون</span></div>", unsafe_allow_html=True)
    for icon, name, role, detail in [("🔎","وكيل البحث","Research Agent","يجمع المصادر ويتحقق من موثوقيتها"),("📊","وكيل التحليل","Analysis Agent","يحوّل البيانات إلى رؤى وتوصيات"),("⚙️","وكيل التطوير","Development Agent","يبني الحلول والتطبيقات العملية"),("🧪","وكيل المراجعة","Review Agent","يراجع النتائج ويقترح التحسينات")]:
        st.markdown(f"<div class='agent-row agent'><div class='avatar'>{icon}</div><div><div class='agent-name'>{name}</div><div class='agent-role'>{role} · {detail}</div></div><span class='status'>● متصل</span></div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
elif page == "المهام":
    st.markdown("<div class='card rtl'><div class='card-title'>إدارة المهام</div>", unsafe_allow_html=True)
    st.text_input("ابحث عن مهمة", placeholder="اكتب اسم المهمة...")
    st.selectbox("تصفية حسب الحالة", ["كل المهام", "قيد التنفيذ", "مكتملة", "معلقة"])
    st.info("هذه نسخة تجريبية ببيانات مؤقتة. سيتم ربط المهام بالـ Back-End لاحقًا.")
    st.markdown("</div>", unsafe_allow_html=True)
else:
    st.markdown("<div class='card rtl'><div class='card-title'>التقارير والمخرجات</div><p style='color:#91a4bf'>ستظهر هنا التقارير التي ينتجها الوكلاء بعد اكتمال المهام ومراجعتها.</p>", unsafe_allow_html=True)
    st.download_button("تنزيل تقرير تجريبي", "Orbitx weekly report\nStatus: Demo", "orbitx-report.txt", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)
