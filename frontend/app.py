from datetime import datetime
from html import escape
import json
import logging
from pathlib import Path
import re
import sys
import unicodedata

from fpdf import FPDF
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import Database
from backend.orchestrator import Orchestrator

# إعداد سجل تشخيص ORBITX
LOG_FILE = PROJECT_ROOT / "research_debug.log"

orbitx_logger = logging.getLogger("ORBITX")
orbitx_logger.setLevel(logging.INFO)

if not any(
    isinstance(handler, logging.FileHandler)
    and Path(handler.baseFilename).resolve() == LOG_FILE.resolve()
    for handler in orbitx_logger.handlers
):
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    orbitx_logger.addHandler(file_handler)

orbitx_logger.propagate = False


st.set_page_config(
    page_title="Orbitx Dashboard",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)


STATUS_LABELS = {
    "completed": "مكتملة",
    "completed_with_fallback": "مكتملة بمسار بديل (حدود أدلة موضحة)",
    "incomplete": "غير مكتملة",
    "error": "فشلت",
    "running": "قيد التنفيذ",
    "pending": "قيد الانتظار",
    "needs_attention": "تحتاج مراجعة",
    "needs_evidence_review": "تحتاج مراجعة الأدلة",
}


def _is_arabic_text(text: str) -> bool:
    """Return True if the text contains Arabic script characters."""
    return bool(re.search(r"[\u0600-\u06FF]", str(text or "")))


def _resolve_language(task_text: str = "", fallback_text: str = "") -> str:
    """Return 'ar' for Arabic tasks and 'en' otherwise."""
    if str(task_text or "").strip():
        return "ar" if _is_arabic_text(task_text) else "en"
    if str(fallback_text or "").strip():
        return "ar" if _is_arabic_text(fallback_text) else "en"
    return "ar"


def format_confidence(value, lang: str = "ar") -> str:
    """Format confidence level consistently in Arabic or English."""
    key = str(value or "").strip().lower()
    if lang == "en":
        return {
            "high": "High",
            "medium": "Medium",
            "low": "Low",
        }.get(key, str(value).capitalize() if value else "Not specified")
    return {
        "high": "مرتفع",
        "medium": "متوسط",
        "low": "منخفض",
    }.get(key, str(value) if value else "غير محدد")


def format_evidence_review_status(value, lang: str = "ar") -> str:
    """Format evidence review status consistently in Arabic or English."""
    key = str(value or "").strip().lower()
    if lang == "en":
        return {
            "no_detected_gaps": "No detected gaps",
            "needs_evidence_review": "Needs evidence review",
            "not_available": "Not available",
        }.get(key, str(value).replace("_", " ").capitalize() if value else "Not available")
    return {
        "no_detected_gaps": "لا توجد فجوات أدلة مرصودة",
        "needs_evidence_review": "تحتاج مراجعة الأدلة",
        "not_available": "غير متاحة",
    }.get(key, str(value) if value else "غير متاحة")


def format_assessment_status(status_code: str, lang: str = "ar") -> str:
    """Format individual evidence assessment status in Arabic or English."""
    key = str(status_code or "").strip().lower()
    if lang == "en":
        return {
            "potentially_supported": "Potentially supported",
            "weak_or_unmatched": "Needs additional evidence",
            "insufficient_evidence": "Insufficient evidence",
            "not_assessed": "Not assessed",
        }.get(key, str(status_code).replace("_", " ").capitalize() if status_code else "Not assessed")
    return {
        "potentially_supported": "دعم نصي محتمل",
        "weak_or_unmatched": "تحتاج أدلة إضافية",
        "insufficient_evidence": "أدلة غير كافية",
        "not_assessed": "لم تُقيّم",
    }.get(key, str(status_code) if status_code else "غير محدد")


def _render_auto_dir_line(label: str, value: str, lang: str = "ar") -> None:
    """Render a label + value line with clean bidi direction and no stray punctuation."""
    align = "right" if lang == "ar" else "left"
    dir_attr = "rtl" if lang == "ar" else "ltr"
    st.markdown(
        f"<div dir='{dir_attr}' style='text-align:{align}; margin:6px 0; "
        f"line-height:1.7; unicode-bidi:isolate;'>"
        f"<strong>{escape(str(label))}:</strong> "
        f"<span dir='auto' style='unicode-bidi:isolate;'>{escape(str(value))}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def navigate_to(page_name: str) -> None:
    if page_name == "مهمة جديدة":
        st.session_state["research_input"] = ""
        st.session_state["new_task_notice"] = True
    st.session_state["pending_page"] = page_name
    st.rerun()


def _strip_internal_tags(text: str) -> str:
    """Remove bracketed internal tags like [no_external_source_text] and normalize spaces."""
    cleaned = re.sub(
        r"\[(?:no_external_source_text|[a-z0-9_:-]+)\]",
        "",
        str(text or ""),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([،.؛:!?])", r"\1", cleaned)
    return cleaned.strip()


def _format_pdf_url(url: str) -> str:
    clean_url = str(url or "").strip()
    if not clean_url:
        return ""
    if len(clean_url) > 85:
        return clean_url[:82] + "..."
    return clean_url


def _format_clean_sources_for_pdf(raw_sources) -> list[str]:
    """Convert raw source objects into clean human-readable lines without raw JSON dumps."""
    if not isinstance(raw_sources, list) or not raw_sources:
        return []

    formatted: list[str] = []
    for src in raw_sources:
        if isinstance(src, dict):
            title = _strip_internal_tags(src.get("title") or src.get("name") or "")
            url = _format_pdf_url(src.get("url") or src.get("link") or "")
            snippet = _strip_internal_tags(src.get("snippet") or src.get("summary") or "")

            parts = []
            if title:
                parts.append(title)
            if url:
                parts.append(url)
            if not parts and snippet:
                parts.append(snippet[:180])

            line = " — ".join(parts) if parts else "مصدر مرجعي"
            formatted.append(line)
        else:
            text = _strip_internal_tags(src)
            if text:
                formatted.append(text[:220])

    return formatted


def _format_clean_assessments_for_pdf(raw_assessments) -> list[str]:
    """Convert evidence assessments into clean Arabic summary lines without raw tags."""
    if not isinstance(raw_assessments, list) or not raw_assessments:
        return []

    status_map = {
        "potentially_supported": "دعم نصي محتمل",
        "weak_or_unmatched": "تحتاج مراجعة أو أدلة إضافية",
        "insufficient_evidence": "أدلة غير كافية",
        "not_assessed": "لم تُقيّم",
    }

    formatted: list[str] = []
    for item in raw_assessments:
        if not isinstance(item, dict):
            continue

        raw_finding = str(item.get("finding") or "نتيجة غير محددة").strip()
        cleaned_finding = _strip_internal_tags(raw_finding)

        st_code = str(item.get("status") or "not_assessed").strip()
        st_label = status_map.get(st_code, st_code)
        formatted.append(f"[{st_label}] {cleaned_finding or 'نتيجة غير محددة'}")

    return formatted


def build_report_pdf(run: dict) -> bytes:
    font_path = Path(__file__).resolve().parent / "fonts" / "Arabic.ttf"

    if not font_path.is_file():
        raise FileNotFoundError(
            "الخط غير موجود. ضعي Arabic.ttf داخل frontend/fonts."
        )

    result = run.get("result") or {}
    report = result.get("final_report")

    if not isinstance(report, dict):
        raise ValueError("لا يوجد تقرير محفوظ صالح للتصدير.")

    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    created_at_raw = str(run.get("created_at") or "غير متوفر")

    class OrbitxPDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 24)
            self.set_text_color(15, 42, 70)
            self.cell(0, 12, "ORBITX", new_x="LMARGIN", new_y="NEXT")
            self.set_draw_color(40, 150, 190)
            self.line(18, self.get_y(), 192, self.get_y())
            self.ln(7)

        def footer(self):
            self.set_y(-14)
            self.set_font("Helvetica", size=9)
            self.set_text_color(100, 110, 125)
            self.cell(0, 8, f"ORBITX | Page {self.page_no()}", align="C")

    pdf = OrbitxPDF()
    pdf.set_margins(18, 18, 18)
    pdf.set_auto_page_break(auto=True, margin=22)
    pdf.add_font("Arabic", fname=str(font_path))
    pdf.set_text_shaping(True)
    pdf.set_title(f"ORBITX - Report {run.get('id', '')}")
    pdf.set_author("ORBITX")
    pdf.add_page()

    def write_text(value) -> None:
        if isinstance(value, (dict, list)):
            text = _strip_internal_tags(json.dumps(value, ensure_ascii=False, indent=2))
        else:
            text = _strip_internal_tags(str(value) if value is not None else "")

        if not text.strip():
            text = "غير متوفر"

        for paragraph in text.splitlines():
            clean_para = _strip_internal_tags(paragraph)
            is_url_or_code = clean_para.startswith(("http://", "https://"))
            direction = next(
                (
                    unicodedata.bidirectional(char)
                    for char in clean_para
                    if unicodedata.bidirectional(char) in ("L", "R", "AL")
                ),
                "R",
            )
            align = "L" if (is_url_or_code or direction == "L") else "R"

            pdf.set_font("Arabic", size=11 if is_url_or_code else 12)
            pdf.set_text_color(30, 42, 55)
            pdf.multi_cell(
                0,
                8,
                clean_para or " ",
                align=align,
                new_x="LMARGIN",
                new_y="NEXT",
                wrapmode="CHAR",
            )
        pdf.ln(2)

    def section(title: str, content) -> None:
        if pdf.get_y() > pdf.h - 48:
            pdf.add_page()

        pdf.ln(3)
        pdf.set_font("Arabic", size=15)
        pdf.set_text_color(15, 65, 100)
        pdf.set_fill_color(233, 242, 249)
        pdf.multi_cell(
            0,
            11,
            title,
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
                            entry_text = _strip_internal_tags(
                                json.dumps(
                                    entry,
                                    ensure_ascii=False,
                                    indent=2,
                                )
                            )
                        else:
                            entry_text = _strip_internal_tags(str(entry))
                        write_text(f"{index}. {entry_text}")
            else:
                write_text("لا توجد بيانات لهذا القسم.")
        else:
            write_text(content)

    status = run.get("status")
    status_text = STATUS_LABELS.get(status, status or "غير محددة")

    section(
        "بيانات المهمة",
        [
            f"رقم المهمة: {run.get('id', 'غير متوفر')}",
            f"عنوان المهمة: {run.get('task', 'غير متوفر')}",
            f"الحالة: {status_text}",
            f"تاريخ تسجيل المهمة: {created_at_raw}",
            f"تاريخ إنشاء التقرير: {generated_at}",
        ],
    )

    if status not in ("completed", "completed_with_fallback"):
        section(
            "تنبيه",
            "هذه المهمة غير مكتملة؛ المخرجات لا تمثل تقريرًا مكتملًا "
            "ويجب مراجعتها قبل الاعتماد.",
        )

    section("الملخص", report.get("summary"))
    section("النتائج الرئيسية", report.get("key_findings") or [])
    section("التوصيات", report.get("recommendations") or [])

    clean_sources = _format_clean_sources_for_pdf(report.get("sources"))
    research = result.get("research") or {}
    if not clean_sources and isinstance(research, dict):
        clean_sources = _format_clean_sources_for_pdf(research.get("sources"))

    if clean_sources:
        section("المصادر الواردة في التقرير", clean_sources)

    evidence_status_ar = format_evidence_review_status(
        report.get("evidence_review_status"), lang="ar"
    )
    section("حالة مراجعة الأدلة", evidence_status_ar)

    clean_assessments = _format_clean_assessments_for_pdf(
        report.get("evidence_assessments") or []
    )
    section("تقييمات الأدلة", clean_assessments)
    section(
        "حدود مراجعة الأدلة",
        "الدعم النصي المحتمل لا يُعد تحققًا مستقلًا من صحة المعلومة أو موثوقية المصدر.",
    )

    section("فجوات الأدلة", report.get("evidence_gaps") or [])

    confidence_text = format_confidence(report.get("confidence"), lang="ar")

    approved = report.get("approved")
    approval_text = (
        "معتمد"
        if approved is True
        else "غير معتمد"
        if approved is False
        else "غير محدد"
    )

    score = report.get("review_score")
    eval_items = [
        f"مستوى الثقة: {confidence_text}",
        f"نتيجة المراجعة: {score if score is not None else 'غير متوفر'}",
        f"اعتماد المراجع: {approval_text}",
    ]
    if report.get("confidence_basis"):
        eval_items.append(f"أساس الثقة: {report['confidence_basis']}")

    section("تقييم التقرير", eval_items)

    return bytes(pdf.output())


def render_evidence_review(report: dict, lang: str = "ar") -> None:
    is_en = lang == "en"
    with st.container(border=True):
        st.markdown("#### Evidence Review" if is_en else "#### مراجعة الأدلة")
        evidence_status = report.get("evidence_review_status", "not_available")
        assessments = report.get("evidence_assessments", [])

        if evidence_status == "no_detected_gaps":
            if assessments:
                st.success(
                    "No textual overlap gaps were detected between findings and sources."
                    if is_en
                    else "لم تُكتشف فجوات في المطابقة النصية للنتائج مع المصادر."
                )
            else:
                st.info(
                    "No evidence gaps recorded; no external sources were attached for textual verification."
                    if is_en
                    else "لا توجد فجوات أدلة مسجلة؛ لا توجد مصادر خارجية مرفقة للتحقق النصي."
                )
        elif evidence_status == "needs_evidence_review":
            st.warning(
                "Some findings require additional evidence or review."
                if is_en
                else "بعض النتائج تحتاج إلى أدلة إضافية أو مراجعة."
            )
        else:
            st.info(
                "Evidence review is not available."
                if is_en
                else "مراجعة الأدلة غير متاحة."
            )

        supported = [
            item
            for item in assessments
            if isinstance(item, dict) and item.get("status") == "potentially_supported"
        ]

        needs_review = [
            item
            for item in assessments
            if isinstance(item, dict)
            and item.get("status") in ["weak_or_unmatched", "insufficient_evidence"]
        ]

        not_assessed = [
            item
            for item in assessments
            if isinstance(item, dict) and item.get("status") == "not_assessed"
        ]

        st.markdown(
            "#### Findings with Potential Textual Support"
            if is_en
            else "#### النتائج ذات الدعم النصي المحتمل"
        )
        if supported:
            for item in supported:
                st.write(
                    f"✓ {item.get('finding', 'Unspecified finding' if is_en else 'نتيجة غير محددة')}"
                )
        else:
            st.caption(
                "No findings in this category."
                if is_en
                else "لا توجد نتائج في هذه الفئة."
            )

        st.markdown(
            "#### Findings Needing Additional Evidence"
            if is_en
            else "#### نتائج تحتاج إلى أدلة إضافية"
        )
        if needs_review:
            for item in needs_review:
                st.warning(
                    item.get("finding", "Unspecified finding" if is_en else "نتيجة غير محددة")
                )
                st.caption(
                    f"Assessment status: {format_assessment_status(item.get('status'), 'en')}"
                    if is_en
                    else f"حالة التقييم: {format_assessment_status(item.get('status'), 'ar')}"
                )
        else:
            st.caption(
                "No findings in this category."
                if is_en
                else "لا توجد نتائج في هذه الفئة."
            )

        st.markdown("#### Not Assessed Findings" if is_en else "#### نتائج لم تُقيّم")
        if not_assessed:
            for item in not_assessed:
                st.write(
                    f"• {item.get('finding', 'Unspecified finding' if is_en else 'نتيجة غير محددة')}"
                )
        else:
            st.caption(
                "No unassessed findings."
                if is_en
                else "لا توجد نتائج غير مُقيّمة."
            )

        st.caption(
            "Potential textual support is based on text similarity with sources and "
            "does not independently verify factual accuracy or source reliability."
            if is_en
            else "الدعم النصي المحتمل يعتمد على تشابه النص مع المصادر، "
            "ولا يُعد تحققًا مستقلًا من صحة المعلومة أو موثوقية المصدر."
        )
        if assessments:
            with st.expander(
                "Evidence assessment & matching source details"
                if is_en
                else "تفاصيل تقييمات الأدلة والمصادر المطابقة"
            ):
                st.json(assessments)


def render_report(report: dict, run_status: str, task_text: str = "") -> None:
    lang = _resolve_language(task_text, str(report.get("summary") or ""))
    is_en = lang == "en"

    if run_status not in ("completed", "completed_with_fallback"):
        st.warning(
            "The task needs review; outputs do not represent a completed, approved report."
            if is_en
            else "المهمة تحتاج مراجعة؛ المخرجات لا تمثل تقريرًا مكتملًا معتمدًا."
        )
    elif report.get("fallback_used"):
        st.info(
            "This response was generated via a fallback path with stated evidence boundaries."
            if is_en
            else "تم توليد هذه الإجابة عبر مسار بديل (Fallback) مع توضيح حدود الأدلة."
        )

    with st.container(border=True):
        st.markdown("#### 📝 Summary" if is_en else "#### 📝 الملخص")
        st.write(
            report.get("summary")
            or ("No summary available." if is_en else "لا يوجد ملخص متوفر.")
        )

    sections_config = (
        [
            ("📊 Key Findings", "key_findings"),
            ("💡 Recommendations", "recommendations"),
            ("🔍 Evidence Gaps", "evidence_gaps"),
        ]
        if is_en
        else [
            ("📊 النتائج الرئيسية", "key_findings"),
            ("💡 التوصيات", "recommendations"),
            ("🔍 فجوات الأدلة", "evidence_gaps"),
        ]
    )

    for title, field in sections_config:
        with st.container(border=True):
            st.markdown(f"#### {title}")
            entries = report.get(field)
            if isinstance(entries, list) and entries:
                for index, entry in enumerate(entries, 1):
                    st.markdown(
                        f'<div dir="auto" style="text-align:start; margin-bottom:12px; '
                        f'line-height:1.9; overflow-wrap:anywhere;">'
                        f"{index}. {escape(str(entry))}</div>",
                        unsafe_allow_html=True,
                    )
            elif entries:
                st.write(entries)
            else:
                st.caption(
                    "No items available for this section."
                    if is_en
                    else "لا توجد بيانات لهذا القسم."
                )

    render_evidence_review(report, lang=lang)

    with st.container(border=True):
        st.markdown("#### ✅ Report Evaluation" if is_en else "#### ✅ تقييم التقرير")
        confidence = report.get("confidence")
        confidence_text = format_confidence(confidence, lang=lang)

        approved = report.get("approved")
        if is_en:
            approval_text = (
                "Approved"
                if approved is True
                else "Not approved"
                if approved is False
                else "Not specified"
            )
        else:
            approval_text = (
                "معتمد"
                if approved is True
                else "غير معتمد"
                if approved is False
                else "غير محدد"
            )

        score = report.get("review_score")
        score_text = (
            score
            if score is not None
            else ("Not available" if is_en else "غير متوفر")
        )

        _render_auto_dir_line(
            "Confidence" if is_en else "مستوى الثقة",
            confidence_text,
            lang=lang,
        )
        _render_auto_dir_line(
            "Review Score" if is_en else "نتيجة المراجعة",
            str(score_text),
            lang=lang,
        )
        _render_auto_dir_line(
            "Reviewer Approval" if is_en else "اعتماد المراجع",
            approval_text,
            lang=lang,
        )
        if report.get("confidence_basis"):
            st.caption(
                f"Confidence basis: {report['confidence_basis']}"
                if is_en
                else f"أساس الثقة: {report['confidence_basis']}"
            )


@st.cache_resource
def get_backend_services():
    database = Database()
    orchestrator = Orchestrator()
    return database, orchestrator


database, orchestrator = get_backend_services()

try:
    is_light_theme = st.context.theme.type == "light"
except Exception:
    is_light_theme = False

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
:root { --bg:#08111f; --panel:#101d30; --panel2:#14253b; --line:#223751; --text:#f2f6ff; --muted:#91a4bf; --cyan:#61d9ff; --purple:#9b8cff; --green:#59df9a; --sidebar:#0b1728; --input:#122238; --input-border:#2b4664; }
*, *::before, *::after { font-family:'Cairo', sans-serif; }
.stApp { background: radial-gradient(circle at 80% 0%, #132b4b 0, var(--bg) 38%); color:var(--text); }
[data-testid="stSidebar"] { background:#0b1728; border-right:1px solid var(--line); }
[data-testid="stSidebar"] * { direction:rtl; text-align:right; }
.block-container { padding:2rem 3rem 3rem; max-width:1500px; }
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
    margin: 7px 0 !important;
    padding: 9px 14px !important;
    min-height: 44px;
    border-radius: 14px;
    border: 1px solid rgba(151,203,255,.22);
    background: linear-gradient(135deg,rgba(76,155,210,.18),rgba(124,93,205,.12));
    backdrop-filter: blur(12px);
    transition: all .2s ease;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    border-color: #8ce7ff;
    transform: translateX(-3px);
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(1) { border-color:rgba(97,217,255,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(2) { border-color:rgba(89,223,154,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(3) { border-color:rgba(255,190,92,.45); }
[data-testid="stSidebar"] [data-testid="stRadio"] label:nth-of-type(4) { border-color:rgba(235,112,145,.55); }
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
.card { background:var(--panel); border:1px solid var(--line); border-radius:18px; padding:20px; margin-bottom:14px; }
.card-title { display:flex; justify-content:space-between; align-items:center; font-size:18px; font-weight:700; }
.badge { background:#173a42; color:var(--green); border-radius:99px; padding:4px 10px; font-size:12px; }
.agent { background:var(--panel2); border-radius:14px; padding:13px; margin:9px 0; border:1px solid #26415e; }
.agent-row { display:flex; gap:12px; align-items:center; }
.avatar { width:38px; height:38px; border-radius:12px; display:grid; place-items:center; background:#263b67; font-size:20px; }
.agent-name { font-weight:700; }
.agent-role { color:var(--muted); font-size:12px; }
.status { color:var(--green); font-size:12px; margin-right:auto; }
.activity { border-bottom:1px solid var(--line); padding:12px 0; }
.activity:last-child { border:0; }
.activity small { color:var(--muted); }
.rtl { direction:rtl; text-align:right; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"],
[data-testid="stMain"] [data-testid="stWidgetLabel"] {
    direction: rtl;
    text-align: right;
}
[data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
[data-testid="stMain"] [data-testid="stMarkdownContainer"] li {
    unicode-bidi: plaintext;
    text-align: start;
}
div[data-testid="stButton"] button { border-radius:10px; border:1px solid #31577b; background:#173250; color:white; font-weight:700; }
div[data-testid="stButton"] button:hover { border-color:var(--cyan); color:var(--cyan); }
.stTextInput input, .stSelectbox div[data-baseweb="select"] { background:var(--input) !important; color:var(--text) !important; border-color:var(--input-border) !important; }

@media (prefers-color-scheme: light) {
  :root { --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8; }
  .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:var(--text) !important; }
  [data-testid="stSidebar"] { background:var(--sidebar) !important; border-color:var(--line) !important; }
  .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; box-shadow:0 12px 35px rgba(39,73,105,.12) !important; }
  .metric, .card { background:var(--panel) !important; border-color:var(--line) !important; box-shadow:0 8px 24px rgba(39,73,105,.06); }
  .agent { background:var(--panel2) !important; border-color:var(--line) !important; }
  .avatar { background:#dce9f5 !important; }
  .badge { background:#dff4ec !important; color:#14734f !important; }
  .sub, .metric .label, .agent-role, .activity small { color:var(--muted) !important; }
  .stTextInput input, .stSelectbox div[data-baseweb="select"] { background:#fff !important; color:#172235 !important; }
  [data-testid="stSidebar"] [data-testid="stRadio"] label { background:rgba(255,255,255,.72) !important; color:#172235 !important; }
}

[data-theme="light"], body[data-theme="light"], .stApp[data-theme="light"] {
  --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8;
}
[data-theme="light"] .stApp, body[data-theme="light"] .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:var(--text) !important; }
[data-theme="light"] [data-testid="stSidebar"], body[data-theme="light"] [data-testid="stSidebar"] { background:var(--sidebar) !important; }
[data-theme="light"] .hero, body[data-theme="light"] .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; }
[data-theme="light"] .metric, [data-theme="light"] .card, body[data-theme="light"] .metric, body[data-theme="light"] .card { background:#fff !important; border-color:var(--line) !important; }
[data-theme="light"] .agent, body[data-theme="light"] .agent { background:var(--panel2) !important; border-color:var(--line) !important; }
[data-theme="light"] .stTextInput input, [data-theme="light"] .stSelectbox div[data-baseweb="select"], body[data-theme="light"] .stTextInput input { background:#fff !important; color:#172235 !important; }
</style>
""",
    unsafe_allow_html=True,
)

if is_light_theme:
    st.markdown(
        """
    <style>
    :root { --bg:#f4f7fb; --panel:#ffffff; --panel2:#f1f5fa; --line:#d5dfeb; --text:#172235; --muted:#5d6d83; --cyan:#087ea5; --purple:#6854c7; --green:#16845c; --sidebar:#eef3f8; --input:#ffffff; --input-border:#b7c6d8; }
    .stApp { background:linear-gradient(135deg,#f8fbff,#eaf1f8) !important; color:#172235 !important; }
    [data-testid="stSidebar"] { background:#eef3f8 !important; border-color:#d5dfeb !important; }
    [data-testid="stSidebar"] *, .stApp, .stApp p, .stApp label { color:#172235; }
    .hero { background:linear-gradient(135deg,#e5f2fa,#ffffff) !important; border-color:#b7d3e5 !important; box-shadow:0 12px 35px rgba(39,73,105,.12) !important; }
    .metric, .card { background:#ffffff !important; border-color:#d5dfeb !important; box-shadow:0 8px 24px rgba(39,73,105,.06); }
    .agent { background:#f1f5fa !important; border-color:#d5dfeb !important; }
    .avatar { background:#dce9f5 !important; }
    .badge { background:#dff4ec !important; color:#14734f !important; }
    .sub, .metric .label, .agent-role, .activity small { color:#5d6d83 !important; }
    .stTextInput input, .stSelectbox div[data-baseweb="select"] { background:#fff !important; color:#172235 !important; border-color:#b7c6d8 !important; }
    [data-testid="stSidebar"] [data-testid="stRadio"] label { background:rgba(255,255,255,.72) !important; color:#172235 !important; }
    div[data-testid="stButton"] button,
    div[data-testid="stButton"] button p,
    div[data-testid="stButton"] button span { color:#ffffff !important; }
    div[data-testid="stButton"] button { background:#173250 !important; border-color:#31577b !important; }
    div[data-testid="stButton"] button:hover { background:#244d76 !important; border-color:#61d9ff !important; color:#ffffff !important; transform:translateY(-2px); box-shadow:0 8px 20px rgba(23,50,80,.24); }
    div[data-testid="stButton"] button:active { background:#10263e !important; transform:translateY(0); box-shadow:inset 0 2px 5px rgba(0,0,0,.25); }
    </style>
    """,
        unsafe_allow_html=True,
    )

llm_ready = orchestrator.llm_client.is_configured()

with st.sidebar:
    st.markdown(
        "<h2 style='direction:ltr;text-align:left;color:#61d9ff'>✦ ORBITX</h2>",
        unsafe_allow_html=True,
    )
    st.caption("مجتمع وكلاء الذكاء الاصطناعي")
    st.markdown("### لوحة التحكم")
    if "pending_page" in st.session_state:
        st.session_state["page_navigation"] = st.session_state.pop("pending_page")
    page = st.radio(
        "التنقل",
        ["نظرة عامة", "مهمة جديدة", "الوكلاء", "المهام", "التقارير"],
        label_visibility="collapsed",
        key="page_navigation",
    )

    st.divider()
    st.markdown("**حالة النظام**")
    if llm_ready:
        st.info("إعدادات النموذج مكتملة · الاتصال يحتاج تجربة تنفيذ")
    else:
        st.warning("النموذج غير مُهيّأ · يلزم استكمال الإعدادات مع مسؤول النظام")

today_label = datetime.now().strftime("%d / %m / %Y")
st.markdown(
    f"<div class='hero rtl'><div class='eyebrow'>منظومة ORBITX للتحليل المنهجي والتحقق الذكي · {today_label}</div>"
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
        unsafe_allow_html=True,
    )

    st.markdown(
        "<div class='card rtl'>"
        "<div class='card-title'>تفاصيل المهمة "
        f"<span class='badge'>{'إعدادات النموذج مكتملة' if llm_ready else 'النموذج غير مُهيّأ'}</span></div>",
        unsafe_allow_html=True,
    )

    if st.session_state.pop("new_task_notice", False):
        st.info("النموذج جاهز لإدخال مهمة جديدة.")

    with st.form("research_task_form"):
        research_task = st.text_area(
            "اكتبي المهمة البحثية",
            placeholder="مثال: لخّص أبرز مخاطر سلاسل الإمداد البرمجية مع ذكر المصادر...",
            height=130,
            key="research_input",
        )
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

                if result.get("status") in ("completed", "completed_with_fallback"):
                    st.success("اكتملت المهمة بنجاح!")
                elif result.get("status") == "error":
                    st.error("حدث خطأ أثناء تنفيذ المهمة.")
                    st.write(result.get("error", "لا توجد تفاصيل إضافية."))
                else:
                    st.warning(
                        f"حالة المهمة: {STATUS_LABELS.get(result.get('status', ''), result.get('status', 'unknown'))}"
                    )

                st.rerun()

            except Exception as error:
                st.error(f"حدث خطأ أثناء تنفيذ المهمة: {error}")

    st.markdown("</div>", unsafe_allow_html=True)

elif page == "نظرة عامة":
    cols = st.columns(4)

    total_tasks = len(runs)
    completed_tasks = sum(
        1 for item in runs if item.get("status") in ("completed", "completed_with_fallback")
    )
    incomplete_tasks = sum(
        1
        for item in runs
        if item.get("status")
        in ["incomplete", "error", "needs_attention", "needs_evidence_review"]
    )
    completion_rate = round(completed_tasks / total_tasks * 100) if total_tasks else 0

    metrics = [
        ("إجمالي المهام", str(total_tasks), "من قاعدة البيانات"),
        ("المهام المكتملة", str(completed_tasks), "تنفيذ ناجح"),
        ("مهام تحتاج مراجعة", str(incomplete_tasks), "تحتاج انتباهًا أو أدلة إضافية"),
        ("نسبة الإنجاز", f"{completion_rate}%", "حسب المهام المسجلة"),
    ]

    for col, (label, value, delta) in zip(cols, metrics):
        col.markdown(
            f"<div class='metric rtl'><div class='label'>{label}</div>"
            f"<div class='value'>{value}</div><div class='delta'>↗ {delta}</div></div>",
            unsafe_allow_html=True,
        )

    st.write("")
    left, right = st.columns([1.35, 1])

    with left:
        with st.container(border=True):
            st.markdown(
                "<div class='card-title rtl'>المهام المسجلة "
                "<span class='badge'>قاعدة البيانات</span></div>",
                unsafe_allow_html=True,
            )
            st.divider()
            if runs:
                for idx, item in enumerate(runs[:5]):
                    status = item.get("status", "unknown")
                    st.markdown(f"**المهمة #{item['id']}**")
                    st.write(item["task"])
                    st.caption(
                        f"الحالة: {STATUS_LABELS.get(status, status)} · التاريخ: {item['created_at']}"
                    )
                    if idx < len(runs[:5]) - 1:
                        st.divider()
            else:
                st.info("لا توجد مهام مسجلة حتى الآن.")

    with right:
        with st.container(border=True):
            st.markdown(
                "<div class='card-title rtl'>آخر المهام الفعلية "
                "<span class='badge'>سجل التنفيذ</span></div>",
                unsafe_allow_html=True,
            )
            st.divider()
            if runs:
                for idx, item in enumerate(runs[:5]):
                    result = item.get("result", {})
                    research = result.get("research", {})
                    if not isinstance(research, dict):
                        research = {}
                    web_search = research.get("web_search", {})
                    if not isinstance(web_search, dict):
                        web_search = {}

                    status = item.get("status", "unknown")
                    st.markdown(f"**المهمة #{item['id']}**")
                    st.write(item.get("task", "مهمة بدون اسم"))
                    st.caption(
                        f"الحالة: {STATUS_LABELS.get(status, status)} · "
                        f"التاريخ: {item.get('created_at', 'غير متاح')}"
                    )

                    result_count = web_search.get("result_count")
                    fetched_count = web_search.get("fetched_count")
                    if result_count is not None:
                        st.caption(f"نتائج البحث: {result_count}")
                    if fetched_count is not None:
                        st.caption(f"صفحات تم جلبها: {fetched_count}")
                    if idx < len(runs[:5]) - 1:
                        st.divider()
            else:
                st.info("لا توجد مهام مسجلة حتى الآن.")

    st.write("")
    report_col, history_col = st.columns([1, 1])

    with report_col:
        with st.container(border=True):
            st.markdown(
                "<div class='card-title rtl'>التقرير النهائي "
                "<span class='badge'>مخرجات الوكلاء</span></div>",
                unsafe_allow_html=True,
            )
            st.divider()
            if runs:
                latest_run = runs[0]
                result = latest_run.get("result", {})
                report = result.get("final_report")
                st.markdown(f"**المهمة:** {latest_run['task']}")

                if isinstance(report, dict):
                    render_report(
                        report,
                        latest_run.get("status"),
                        task_text=str(latest_run.get("task") or ""),
                    )
                    st.download_button(
                        "تنزيل التقرير",
                        data=json.dumps(report, ensure_ascii=False, indent=2),
                        file_name=f"orbitx-report-{latest_run['id']}.json",
                        use_container_width=True,
                    )
                elif result.get("error"):
                    st.error(result["error"])
                else:
                    st.info("لم ينتج النظام تقريرًا نهائيًا لهذه المهمة.")
            else:
                st.caption("لا توجد تقارير محفوظة حتى الآن.")

    with history_col:
        with st.container(border=True):
            st.markdown(
                "<div class='card-title rtl'>سجل المهام والتقارير السابقة "
                "<span class='badge'>History</span></div>",
                unsafe_allow_html=True,
            )
            st.divider()
            for item in runs[:5]:
                st.markdown(
                    f"""
                    <div class='activity rtl'>
                        <b>{escape(str(item['task'][:55]))}</b><br>
                        <small>
                            رقم المهمة: {item['id']} ·
                            الحالة: {STATUS_LABELS.get(item['status'], item['status'])} ·
                            التاريخ: {item['created_at']}
                        </small>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            if not runs:
                st.caption("لا توجد مهام محفوظة حتى الآن.")

    st.write("")
    a, b, c = st.columns(3)
    with a:
        if st.button("＋ إنشاء مهمة جديدة", key="nav_new_task_btn", use_container_width=True):
            navigate_to("مهمة جديدة")
    with b:
        if st.button("عرض الوكلاء", key="nav_agents_btn", use_container_width=True):
            navigate_to("الوكلاء")
    with c:
        if st.button("عرض التقارير →", key="nav_reports_btn", use_container_width=True):
            navigate_to("التقارير")

elif page == "الوكلاء":
    st.markdown(
        "<div class='card rtl'><div class='card-title'>وكلاء Orbitx "
        "<span class='badge'>4 وكلاء مسجلون</span></div>",
        unsafe_allow_html=True,
    )
    agents_info = [
        ("🔎", "وكيل البحث", "Research Agent", "يجمع المصادر ويتحقق من موثوقيتها"),
        ("📊", "وكيل التحليل", "Analysis Agent", "يحوّل البيانات إلى رؤى وتوصيات"),
        (
            "📋",
            "وكيل الإدارة",
            "Manager Agent",
            "ينظّم العمل ويوزّع المهام على الوكلاء ويتابع تنفيذها.",
        ),
        ("🧪", "وكيل المراجعة", "Review Agent", "يراجع النتائج ويقترح التحسينات"),
    ]
    for icon, name, role, detail in agents_info:
        st.markdown(
            f"<div class='agent-row agent'><div class='avatar'>{icon}</div>"
            f"<div><div class='agent-name'>{name}</div>"
            f"<div class='agent-role'>{role} · {detail}</div></div>"
            f"<span class='status'>● متصل</span></div>",
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

elif page == "المهام":
    st.markdown(
        "<div class='card rtl'>"
        "<div class='card-title'>إدارة المهام "
        "<span class='badge'>قاعدة البيانات</span></div>",
        unsafe_allow_html=True,
    )

    search_query = st.text_input("ابحث عن مهمة", placeholder="اكتب اسم المهمة...")
    status_filter = st.selectbox(
        "تصفية حسب الحالة",
        ["كل المهام", "مكتملة", "تحتاج مراجعة"],
    )

    filtered_runs = runs
    if search_query.strip():
        filtered_runs = [
            item
            for item in filtered_runs
            if search_query.strip().lower() in item["task"].lower()
        ]

    if status_filter == "مكتملة":
        filtered_runs = [
            item
            for item in filtered_runs
            if item["status"] in ("completed", "completed_with_fallback")
        ]
    elif status_filter == "تحتاج مراجعة":
        filtered_runs = [
            item
            for item in filtered_runs
            if item.get("status")
            in ["incomplete", "error", "needs_attention", "needs_evidence_review"]
        ]

    st.caption(f"عدد المهام المعروضة: {len(filtered_runs)}")

    if filtered_runs:
        for display_number, item in enumerate(filtered_runs, start=1):
            task_str = str(item.get("task") or "")
            result = item.get("result", {})
            report = result.get("final_report") if isinstance(result, dict) else None
            lang = _resolve_language(
                task_str,
                str(report.get("summary") or "") if isinstance(report, dict) else "",
            )
            is_en = lang == "en"

            expander_title = (
                f"Task {display_number} — {task_str[:70]}"
                if is_en
                else f"المهمة {display_number} — {task_str[:70]}"
            )

            with st.expander(expander_title):
                _render_auto_dir_line(
                    "Task" if is_en else "اسم المهمة",
                    task_str,
                    lang=lang,
                )
                status_val = (
                    str(item.get("status") or "unknown").replace("_", " ").capitalize()
                    if is_en
                    else STATUS_LABELS.get(item.get("status"), item.get("status"))
                )
                _render_auto_dir_line(
                    "Status" if is_en else "الحالة",
                    str(status_val),
                    lang=lang,
                )
                _render_auto_dir_line(
                    "Created At" if is_en else "تاريخ الإنشاء",
                    str(item.get("created_at") or ""),
                    lang=lang,
                )

                if isinstance(report, dict):
                    st.markdown("### Final Report" if is_en else "### التقرير النهائي")
                    st.markdown(
                        f'<div dir="auto" style="text-align:start; margin-bottom:10px; '
                        f'line-height:1.8; overflow-wrap:anywhere;">'
                        f'{escape(str(report.get("summary") or ("No summary." if is_en else "لا يوجد ملخص.")))}</div>',
                        unsafe_allow_html=True,
                    )
                    _render_auto_dir_line(
                        "Confidence" if is_en else "مستوى الثقة",
                        format_confidence(report.get("confidence"), lang=lang),
                        lang=lang,
                    )
                    _render_auto_dir_line(
                        "Evidence Review Status" if is_en else "حالة مراجعة الأدلة",
                        format_evidence_review_status(
                            report.get("evidence_review_status"), lang=lang
                        ),
                        lang=lang,
                    )

                    for assessment in report.get("evidence_assessments", []):
                        if not isinstance(assessment, dict):
                            continue
                        finding = assessment.get(
                            "finding",
                            "Unspecified finding" if is_en else "نتيجة غير محددة",
                        )
                        assessment_status = assessment.get("status")

                        if assessment_status == "potentially_supported":
                            prefix = (
                                "Potentially supported" if is_en else "دعم نصي محتمل"
                            )
                            st.success(f"{prefix}: {finding}")
                        elif assessment_status in [
                            "weak_or_unmatched",
                            "insufficient_evidence",
                        ]:
                            prefix = (
                                "Needs additional evidence"
                                if is_en
                                else "تحتاج أدلة إضافية"
                            )
                            st.warning(f"{prefix}: {finding}")
                        elif assessment_status == "not_assessed":
                            prefix = "Not assessed" if is_en else "لم تُقيّم"
                            st.info(f"{prefix}: {finding}")

                    st.caption(
                        "Textual overlap alone does not independently verify factual accuracy."
                        if is_en
                        else "التطابق النصي لا يثبت صحة المعلومة بشكل مستقل."
                    )
                elif isinstance(result, dict) and result.get("error"):
                    st.error(result["error"])
                else:
                    st.info(
                        "No final report available for this task."
                        if is_en
                        else "لا يوجد تقرير نهائي لهذه المهمة."
                    )

                st.divider()
                run_id = item["id"]
                if st.session_state.confirm_delete_run_id == run_id:
                    st.warning(
                        f"Are you sure you want to delete Task #{run_id} and its result? "
                        "This action cannot be undone."
                        if is_en
                        else f"هل أنت متأكدة من حذف المهمة #{run_id} "
                        "ونتيجتها؟ لا يمكن التراجع عن هذا الإجراء."
                    )
                    confirm_col, cancel_col = st.columns(2)

                    with confirm_col:
                        if st.button(
                            "Confirm Delete" if is_en else "تأكيد الحذف",
                            key=f"confirm_delete_{run_id}",
                            use_container_width=True,
                        ):
                            deleted = database.delete_run(run_id)
                            if deleted:
                                st.session_state.confirm_delete_run_id = None
                                st.success(
                                    "Task and its result deleted."
                                    if is_en
                                    else "تم حذف المهمة ونتيجتها."
                                )
                                st.rerun()
                            else:
                                st.error(
                                    "Task not found."
                                    if is_en
                                    else "لم يتم العثور على المهمة."
                                )

                    with cancel_col:
                        if st.button(
                            "Cancel" if is_en else "إلغاء",
                            key=f"cancel_delete_{run_id}",
                            use_container_width=True,
                        ):
                            st.session_state.confirm_delete_run_id = None
                            st.rerun()
                else:
                    if st.button(
                        "🗑️ Delete Task" if is_en else "🗑️ حذف المهمة",
                        key=f"delete_run_{run_id}",
                        use_container_width=True,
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
        unsafe_allow_html=True,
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
            task_str = str(item.get("task") or "")
            lang = _resolve_language(task_str, str(report.get("summary") or ""))
            is_en = lang == "en"

            with st.expander(
                f"التقرير {display_number} — {task_str or 'مهمة بدون اسم'[:65]}"
            ):
                _render_auto_dir_line(
                    "Created At" if is_en else "تاريخ الإنشاء",
                    str(item.get("created_at") or ""),
                    lang=lang,
                )
                _render_auto_dir_line(
                    "Task Status" if is_en else "حالة المهمة",
                    str(status).replace("_", " ").capitalize()
                    if is_en
                    else STATUS_LABELS.get(status, status),
                    lang=lang,
                )
                render_report(report, status, task_text=task_str)

                evidence_status = report.get("evidence_review_status", "not_available")
                assessments = report.get("evidence_assessments", [])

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

                report_lines.extend(
                    ["", "EVIDENCE REVIEW", f"Status: {evidence_status}"]
                )
                for assessment in assessments:
                    if isinstance(assessment, dict):
                        report_lines.append(
                            f"- [{assessment.get('status', 'unknown')}] "
                            f"{assessment.get('finding', '')}"
                        )

                report_lines.extend(["", "EVIDENCE GAPS"])
                for gap in report.get("evidence_gaps", []):
                    report_lines.append(f"- {gap}")

                report_lines.extend(
                    [
                        "",
                        "FINAL EVALUATION",
                        f"Confidence: {report.get('confidence', 'unknown')}",
                        f"Review Score: {report.get('review_score', 0)}",
                        f"Reviewer Approved: {report.get('approved', False)}",
                        "",
                        "Note: Potential textual support does not independently "
                        "verify factual accuracy or source reliability.",
                        "",
                        "FULL STORED REPORT",
                        json.dumps(report, ensure_ascii=False, indent=2),
                    ]
                )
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
                    st.caption("يُحدَّث تاريخ إنشاء الملف عند إعادة تجهيزه.")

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