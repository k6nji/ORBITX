"""Analyst agent for synthesising Researcher output and Reviewer feedback."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


class AnalystAgent:
    """Turn research findings and review feedback into a structured analysis."""

    @staticmethod
    def _items(value: Any) -> List[Any]:
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, (int, float)):
            return str(value).strip()
        return ""

    @staticmethod
    def _finding_text(item: Any) -> str:
        if isinstance(item, dict):
            return (
                AnalystAgent._text(item.get("text"))
                or AnalystAgent._text(item.get("claim"))
                or AnalystAgent._text(item.get("finding"))
            )
        return AnalystAgent._text(item)

    @staticmethod
    def _is_arabic(text: str) -> bool:
        return bool(re.search(r"[\u0600-\u06FF]", text or ""))

    @staticmethod
    def _is_underspecified_query(task_text: str, summary: str = "") -> bool:
        """Detect vague, incomplete, or pronoun-dependent tasks without a clear subject."""
        cleaned = re.sub(r"\s+", " ", (task_text or "")).strip()
        if not cleaned:
            return True

        words = re.findall(r"[\w\u0600-\u06FF]+", cleaned)
        lowered = cleaned.casefold()
        summary_lower = (summary or "").casefold()

        vague_exact_or_short = {
            "الفرق",
            "فرق",
            "مقارنة",
            "شرح",
            "اشرح",
            "تحليل",
            "تشفير",
            "difference",
            "compare",
            "explain",
        }
        if len(words) <= 2 and lowered in vague_exact_or_short:
            return True

        ambiguous_markers = (
            "بينهما",
            "الأول",
            "الاول",
            "الثاني",
            "هذا",
            "هذه",
            "ذلك",
            "تلك",
            "بدون تفاصيل",
            "بشكل عام",
            "ما هي أفضل طريقة",
            "ما هي افضل طريقة",
            "خلال ثانية",
            "without details",
            "compare them",
            "how does this work",
        )
        if any(marker in lowered for marker in ambiguous_markers) and len(words) <= 10:
            return True

        lack_context_summary_markers = (
            "بدون توضيح",
            "لا يمكن تحديد",
            "لا يمكن إجراء مقارنة",
            "لا يمكن اجراء مقارنة",
            "عدم توفر معلومات كافية",
            "لا توجد معلومات محددة",
            "بدون معرفة ما هو",
            "لا توجد مصادر موثوقة في نتائج البحث",
        )
        if any(marker in summary_lower for marker in lack_context_summary_markers):
            return True

        return False

    @staticmethod
    def _is_missing_context_finding(finding: str) -> bool:
        """Check whether a finding is merely noting missing context/data rather than an actionable step."""
        lower = (finding or "").casefold()
        markers = (
            "لا توجد معلومات",
            "لا توجد تفاصيل",
            "عدم توفر",
            "غير محدد",
            "يحتاج إلى توضيح",
            "يحتاج الى توضيح",
            "لا توجد مصادر موثوقة",
            "افتراض:",
            "ملاحظة:",
            "no information",
            "missing context",
            "unclear",
            "assumption:",
            "note:",
        )
        return any(marker in lower for marker in markers)

    @staticmethod
    def _is_assumption_or_unverified_finding(finding: str) -> bool:
        """Detect findings explicitly marked as assumptions or lacking verification sources."""
        lower = (finding or "").casefold()
        markers = (
            "assumption:",
            "assumption",
            "افتراض:",
            "افتراض",
            "يحتاج إلى بيانات",
            "يحتاج الى بيانات",
            "لا توجد مصادر",
            "needs verification",
            "unverified",
        )
        return any(marker in lower for marker in markers)

    @staticmethod
    def _unique(values: List[str]) -> List[str]:
        result: List[str] = []
        seen = set()

        for value in values:
            cleaned = re.sub(r"\s+", " ", value).strip()
            key = re.sub(r"[^\w\u0600-\u06FF]+", " ", cleaned.casefold()).strip()

            if cleaned and key and key not in seen:
                seen.add(key)
                result.append(cleaned)

        return result

    @classmethod
    def _collapse_similar_gaps(cls, raw_gaps: List[str], arabic: bool) -> List[str]:
        """Collapse repetitive RSS/full-text/search-provider notes (AR & EN) while keeping real gaps."""
        cleaned_items = cls._unique(raw_gaps)
        rss_or_fetch_phrases = (
            "rss",
            "full-text",
            "full text",
            "full article",
            "full source",
            "search providers",
            "external web sources",
            "external sources",
            "no external sources",
            "metadata only",
            "نصوص كاملة",
            "النصوص الكاملة",
            "مصادر ويب",
            "مصادر خارجية",
            "لم يتم توفير أي مصادر",
            "لم تُرفق مصادر",
            "نقص المصادر",
        )
        rss_notes: List[str] = []
        other_gaps: List[str] = []

        for item in cleaned_items:
            lower = item.lower()
            if any(phrase in lower for phrase in rss_or_fetch_phrases):
                rss_notes.append(item)
            else:
                other_gaps.append(item)

        merged = list(other_gaps)
        if rss_notes:
            if arabic:
                merged.append(
                    "لم تتوفر مصادر خارجية أو نصوص كاملة للمقالات؛ "
                    "النتائج تعتمد على الملخصات المتاحة والمعرفة العامة وتُقدَّم بحدود ثقة واضحة."
                )
            else:
                merged.append(
                    "Full article texts or external web sources were not retrieved; findings rely on "
                    "available snippets/metadata and general domain knowledge with explicit confidence bounds."
                )

        return cls._unique(merged)[:5]

    @staticmethod
    def _extract_context_constraints(research_result: Dict[str, Any]) -> Dict[str, Any]:
        """Extract budget, scope, or priority hints from task/context if present."""
        topic = AnalystAgent._text(research_result.get("task"))
        summary = AnalystAgent._text(research_result.get("summary"))
        combined = f"{topic} {summary}".lower()

        budget_mentions = re.findall(
            r"(?:\$|usd|sar|yer|budget|ميزانية|تكلفة|سعر)\s*[:\-]?\s*[\d,]+(?:\.\d+)?(?:\s*(?:k|m|الف|مليون))?",
            combined,
            flags=re.IGNORECASE,
        )
        has_budget_constraint = bool(
            budget_mentions
            or any(
                k in combined
                for k in (
                    "budget",
                    "cost",
                    "cheap",
                    "low-cost",
                    "limited budget",
                    "ميزانية",
                    "تكلفة",
                    "محدود",
                )
            )
        )
        has_urgency_or_priority = any(
            k in combined
            for k in (
                "priority",
                "priorities",
                "urgent",
                "first",
                "mvp",
                "أولوية",
                "أولويات",
                "عاجل",
                "البدء",
                "أهم",
            )
        )

        return {
            "has_budget_constraint": has_budget_constraint,
            "budget_hints": budget_mentions[:3],
            "has_priority_focus": has_urgency_or_priority,
        }

    @staticmethod
    def _source_quality(
        research_result: Dict[str, Any],
        review_result: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Summarize source content availability without assuming verification."""
        reviewer_quality = (
            review_result.get("source_quality", {})
            if isinstance(review_result, dict)
            else {}
        )
        if not isinstance(reviewer_quality, dict):
            reviewer_quality = {}

        sources = AnalystAgent._items(research_result.get("sources"))
        total = reviewer_quality.get(
            "total_sources",
            reviewer_quality.get("total", len(sources)),
        )
        rss_only = reviewer_quality.get("rss_only_count", 0)
        full_page = reviewer_quality.get(
            "full_page_count",
            reviewer_quality.get("full_content_count", 0),
        )
        unknown = reviewer_quality.get("unknown_count", 0)

        if sources and not reviewer_quality:
            rss_only = 0
            full_page = 0
            unknown = 0

            for source in sources:
                if not isinstance(source, dict):
                    unknown += 1
                    continue

                fetch_status = source.get("fetch_status")
                content = AnalystAgent._text(source.get("content"))

                if fetch_status == "rss_only":
                    rss_only += 1
                elif fetch_status == "fetched" and content:
                    full_page += 1
                else:
                    unknown += 1

        try:
            total = max(0, int(total))
            rss_only = max(0, int(rss_only))
            full_page = max(0, int(full_page))
            unknown = max(0, int(unknown))
        except (TypeError, ValueError):
            total = len(sources)
            rss_only = 0
            full_page = 0
            unknown = total

        all_rss_only = total > 0 and rss_only >= total

        return {
            "total_sources": total,
            "full_page_count": full_page,
            "rss_only_count": rss_only,
            "unknown_count": unknown,
            "all_sources_rss_only": all_rss_only,
        }

    def _analyze_evidence(
        self,
        findings: List[str],
        review_result: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Organize findings using their original Researcher indexes."""
        evidence_review = (
            review_result.get("evidence_review", {})
            if review_result
            else {}
        )
        if not isinstance(evidence_review, dict):
            evidence_review = {}

        assessments = evidence_review.get("assessments", [])
        if not isinstance(assessments, list):
            assessments = []

        supported = []
        needs_review = []
        not_assessed = []
        assessment_by_index: Dict[int, Dict[str, Any]] = {}

        for assessment in assessments:
            if not isinstance(assessment, dict):
                continue

            index = assessment.get("finding_index")
            if isinstance(index, int) and not isinstance(index, bool) and index >= 0:
                assessment_by_index[index] = assessment

        for index, finding in enumerate(findings):
            if not finding:
                continue

            assessment = assessment_by_index.get(index)
            if not assessment:
                if self._is_assumption_or_unverified_finding(finding):
                    needs_review.append(
                        {
                            "finding_index": index,
                            "finding": finding,
                            "status": "weak_or_unmatched",
                            "matched_sources": [],
                            "message": (
                                "Finding contains an assumption or lacks direct "
                                "verification sources."
                            ),
                        }
                    )
                else:
                    not_assessed.append(
                        {
                            "finding_index": index,
                            "finding": finding,
                            "status": "not_assessed",
                            "matched_sources": [],
                            "message": (
                                "No separate claim-level evidence assessment was recorded."
                            ),
                        }
                    )
                continue

            status = assessment.get("status", "not_assessed")
            matched_sources = assessment.get("matched_sources", [])
            if not isinstance(matched_sources, list):
                matched_sources = []

            if status == "potentially_supported" and self._is_assumption_or_unverified_finding(
                finding
            ):
                status = "weak_or_unmatched"

            item = {
                "finding_index": index,
                "finding": finding,
                "status": status,
                "matched_sources": matched_sources,
                "message": self._text(assessment.get("message")),
            }

            if status == "potentially_supported":
                supported.append(item)
            elif status in ("weak_or_unmatched", "insufficient_evidence"):
                needs_review.append(item)
            else:
                not_assessed.append(item)

        return {
            "supported_findings": supported,
            "findings_needing_evidence": needs_review,
            "findings_not_assessed": not_assessed,
            "evidence_review_available": bool(assessment_by_index) or bool(needs_review),
            "warning": (
                "Potential textual support does not establish factual accuracy, "
                "source credibility, or independent verification."
            ),
        }

    def _prioritize_recommendations(
        self,
        raw_recommendations: List[str],
        constraints: Dict[str, Any],
        has_findings_or_summary: bool,
        has_gaps: bool,
    ) -> List[Dict[str, Any]]:
        """Rank recommendations by priority, context, and budget fit without duplicates."""
        deduped: List[str] = []
        seen_concepts = set()

        for rec in self._unique(raw_recommendations):
            lower = rec.lower()
            if any(k in lower for k in ("full article", "full source", "publisher")):
                concept = "fetch_full_sources"
            elif any(k in lower for k in ("verify", "primary sources", "تحقق")):
                concept = "verify_sources"
            elif any(k in lower for k in ("budget", "low-cost", "prioritize", "ميزانية", "أولوية")):
                concept = "budget_priority"
            else:
                concept = f"other:{re.sub(r'[^\\w\\u0600-\\u06FF]+', ' ', lower).strip()}"

            if concept in seen_concepts:
                continue
            seen_concepts.add(concept)
            deduped.append(rec)

        scored: List[tuple[int, str, str]] = []
        for rec in deduped:
            lower = rec.lower()
            priority_score = 55

            if not has_findings_or_summary and (
                "research" in lower or "additional" in lower or "بحث" in lower
            ):
                priority_score = 95
            elif any(
                k in lower
                for k in (
                    "budget",
                    "cost",
                    "low-cost",
                    "ميزانية",
                    "تكلفة",
                    "أولوية",
                    "priority",
                    "core",
                    "essential",
                    "تطبيق",
                    "الخطوة الأولى",
                )
            ):
                priority_score = (
                    85
                    if (constraints["has_budget_constraint"] or constraints["has_priority_focus"])
                    else 78
                )
            elif has_gaps and any(
                k in lower
                for k in ("verify", "source", "passage", "evidence", "تحقق", "مصدر", "أدلة", "مراجع")
            ):
                priority_score = 72
            elif any(k in lower for k in ("full", "publisher", "article", "كامل", "مقال")):
                priority_score = 62

            tier = (
                "high"
                if priority_score >= 80
                else ("medium" if priority_score >= 65 else "low")
            )
            scored.append((priority_score, tier, rec))

        scored.sort(key=lambda entry: (-entry[0], entry[2]))

        prioritized_items: List[Dict[str, Any]] = []
        for rank, (p_score, tier, text) in enumerate(scored, start=1):
            prioritized_items.append(
                {
                    "rank": rank,
                    "priority": tier,
                    "priority_score": p_score,
                    "recommendation": text,
                }
            )
        return prioritized_items[:5]

    @classmethod
    def _build_domain_recommendations(
        cls,
        task_text: str,
        findings: List[str],
        summary: str,
        arabic: bool,
        has_sources: bool,
    ) -> List[str]:
        """Create concrete, task-specific next steps only when the topic and findings are clear."""
        if cls._is_underspecified_query(task_text, summary):
            if arabic:
                return [
                    "حدّد الموضوع أو العنصرين أو النظام المطلوب بدقة وأعد صياغة المهمة بوضوح للحصول على تحليل وتوصيات دقيقة.",
                    "راجع أحدث التوثيقات الرسمية أو المراجع المتخصصة في هذا المجال للتحقق من التفاصيل والتحديثات قبل الاعتماد الكامل.",
                ]
            return [
                "Specify the exact subject, items, or system and rephrase the request clearly so the analysis can target your goal.",
                "Cross-check key details against up-to-date official documentation or domain references before full implementation.",
            ]

        topic = task_text or (findings[0][:80] if findings else "")
        first_step = ""
        for candidate in findings:
            if candidate and not cls._is_missing_context_finding(candidate):
                first_step = re.sub(r"^(?:Confirmed|Assumption):\s*", "", candidate, flags=re.IGNORECASE).strip()
                break

        if len(first_step) > 120:
            first_step = first_step[:117].rstrip() + "..."

        recs: List[str] = []
        if arabic:
            if topic:
                recs.append(
                    f"ابدأ بتطبيق الخطوة التأسيسية في «{topic}» عمليًا ضمن نطاق تجريبي واضح وقيّم التقدم قبل الانتقال للمراحل التالية."
                )
            if first_step:
                recs.append(
                    f"حوّل النقطة الأولى «{first_step}» إلى قائمة مهام قابلة للقياس مع جدول زمني يناسب مستواك وإمكاناتك الحالية."
                )
            if not has_sources:
                recs.append(
                    "راجع أحدث التوثيقات الرسمية أو المراجع المتخصصة في هذا المجال للتحقق من التفاصيل والتحديثات قبل الاعتماد الكامل."
                )
        else:
            if topic:
                recs.append(
                    f"Start by executing the foundational step for '{topic}' in a scoped practical setup and measure progress before advancing."
                )
            if first_step:
                recs.append(
                    f"Turn the primary finding '{first_step}' into a measurable action checklist with a timeline suited to your current resources."
                )
            if not has_sources:
                recs.append(
                    "Cross-check key details against up-to-date official documentation or domain references before full implementation."
                )
        return recs

    def run(
        self,
        research_result: Dict[str, Any],
        review_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(research_result, dict):
            return {
                "agent": "analyst",
                "status": "error",
                "error": "Research result must be a dictionary.",
            }

        if review_result is not None and not isinstance(review_result, dict):
            return {
                "agent": "analyst",
                "status": "error",
                "error": "Review result must be a dictionary when provided.",
            }

        raw_findings = [
            self._finding_text(item)
            for item in self._items(research_result.get("findings"))
        ]
        findings = self._unique(raw_findings)
        summary = self._text(research_result.get("summary"))
        task_text = self._text(research_result.get("task"))
        arabic = self._is_arabic(f"{task_text} {summary} {' '.join(findings[:2])}")

        limitations = self._unique(
            [self._text(item) for item in self._items(research_result.get("limitations"))]
        )

        review_issues: List[str] = []
        review_suggestions: List[str] = []

        if review_result:
            review_issues = self._unique(
                [self._text(item) for item in self._items(review_result.get("issues"))]
            )
            review_suggestions = self._unique(
                [
                    self._text(item)
                    for item in self._items(review_result.get("suggestions"))
                ]
            )

        evidence_analysis = self._analyze_evidence(
            findings=raw_findings,
            review_result=review_result,
        )

        findings_needing_evidence = evidence_analysis["findings_needing_evidence"]
        findings_not_assessed = evidence_analysis["findings_not_assessed"]
        source_quality = self._source_quality(research_result, review_result)
        constraints = self._extract_context_constraints(research_result)

        generated_evidence_gaps: List[str] = []
        for item in findings_needing_evidence:
            if item.get("status") == "no_external_source_text":
                continue
            if arabic:
                generated_evidence_gaps.append(
                    f"النتيجة {item['finding_index'] + 1} تحتاج إلى أدلة إضافية: "
                    f"{item['finding']}"
                )
            else:
                generated_evidence_gaps.append(
                    f"Finding {item['finding_index'] + 1} needs additional evidence: "
                    f"{item['finding']}"
                )

        gaps = self._collapse_similar_gaps(
            limitations + review_issues + generated_evidence_gaps,
            arabic=arabic,
        )

        candidate_recommendations: List[str] = []

        if constraints["has_budget_constraint"] or constraints["has_priority_focus"]:
            if arabic:
                candidate_recommendations.append(
                    "ابدأ بالخطوات عالية الأثر ومنخفضة التكلفة التي تناسب "
                    "الميزانية والقيود المحددة قبل التوسع."
                )
            else:
                candidate_recommendations.append(
                    "Prioritize high-impact, low-cost actions first that fit "
                    "the stated context and budget constraints before expanding scope."
                )

        for sug in review_suggestions:
            if self._is_arabic(sug) == arabic:
                candidate_recommendations.append(sug)

        if findings_needing_evidence and source_quality["total_sources"] > 0:
            if arabic:
                candidate_recommendations.append(
                    "تحقق من النقاط التي لم تجد تطابقًا مباشرًا في المصادر "
                    "بالرجوع إلى مصادر أولية موثوقة."
                )
            else:
                candidate_recommendations.append(
                    "Verify claims that lacked direct source match against "
                    "reliable primary sources."
                )

        if source_quality["all_sources_rss_only"]:
            if arabic:
                candidate_recommendations.append(
                    "اجلب نصوص المقالات الكاملة للنقاط المحورية عند الحاجة "
                    "إلى مستوى تحقق أعمق."
                )
            else:
                candidate_recommendations.append(
                    "Fetch full article pages for key claims when higher "
                    "verification depth is needed."
                )

        if (findings or summary) and len(candidate_recommendations) < 2:
            candidate_recommendations.extend(
                self._build_domain_recommendations(
                    task_text=task_text,
                    findings=findings,
                    summary=summary,
                    arabic=arabic,
                    has_sources=source_quality["total_sources"] > 0,
                )
            )

        if not findings and not summary:
            candidate_recommendations.insert(
                0,
                "وضّح سياق المهمة أو أعد تنفيذ البحث قبل استخلاص نتائج نهائية."
                if arabic
                else "Provide clearer task context or run an additional research "
                "pass before drawing conclusions.",
            )

        has_content = bool(findings or summary)
        has_real_gaps = bool(findings_needing_evidence or review_issues)

        prioritized = self._prioritize_recommendations(
            raw_recommendations=candidate_recommendations,
            constraints=constraints,
            has_findings_or_summary=has_content,
            has_gaps=has_real_gaps,
        )
        recommendations = [entry["recommendation"] for entry in prioritized]

        if summary:
            executive_summary = summary
        elif findings:
            executive_summary = " ".join(findings[:3])
        else:
            executive_summary = (
                "لم يتم إنتاج مخرجات مهيكلة كافية؛ راجع السياق المتاح "
                "وأعد صياغة الطلب للحصول على إجابة أشمل."
                if arabic
                else "Limited structured output was produced; review available context "
                "and refine the request to obtain a fuller answer."
            )

        score = review_result.get("score") if review_result else None
        approved = review_result.get("approved") if review_result else None

        evidence_review_available = evidence_analysis["evidence_review_available"]
        all_sources_rss_only = source_quality["all_sources_rss_only"]

        if not has_content:
            confidence = "low"
            confidence_basis = (
                "لم يتم إنتاج ملخص أو نتائج جوهرية بعد."
                if arabic
                else "No substantive summary or findings were produced yet."
            )
            evidence_review_status = "insufficient_output"
        elif findings_needing_evidence:
            confidence = "medium" if (score is None or score >= 50) else "low"
            confidence_basis = (
                "النتائج متماسكة إجمالًا، لكن بعض النقاط تحتاج إلى أدلة "
                "أو مصادر إضافية لتعزيز التحقق."
                if arabic
                else "Findings are coherent overall, though specific points "
                "benefit from additional source evidence for stronger verification."
            )
            evidence_review_status = "needs_evidence_review"
        elif source_quality["total_sources"] > 0 and source_quality["full_page_count"] > 0:
            confidence = "high" if (score is None or score >= 75) else "medium"
            confidence_basis = (
                "نتائج متماسكة مدعومة بنصوص كاملة لمصادر متاحة دون فجوات "
                "أدلة حرجة."
                if arabic
                else "Coherent findings supported by available full-page source "
                "evidence without detected evidence gaps."
            )
            evidence_review_status = "no_detected_gaps"
        elif source_quality["total_sources"] > 0 and all_sources_rss_only:
            confidence = "medium"
            confidence_basis = (
                "إجابة متماسكة تعتمد على ملخصات وبيانات أولية فقط دون "
                "فجوات جوهرية، مع عدم جلب النصوص الكاملة."
                if arabic
                else "Coherent answer with preliminary RSS metadata only; "
                "no major evidence gaps detected, but full pages were not fetched."
            )
            evidence_review_status = "no_detected_gaps"
        else:
            confidence = "medium" if (score is None or score >= 60) else "low"
            confidence_basis = (
                "إجابة متماسكة دون مصادر ويب خارجية؛ لم تُرصد فجوات داخلية "
                "ولم يُجرَ تحقق خارجي."
                if arabic
                else "Coherent response without external web sources; no internal "
                "evidence gaps detected, though external verification was not run."
            )
            evidence_review_status = (
                "no_detected_gaps" if evidence_review_available else "not_available"
            )

        implications = self._unique(
            [
                self._text(item)
                for item in self._items(research_result.get("implications"))
            ]
        )

        return {
            "agent": "analyst",
            "status": "completed" if has_content else "incomplete",
            "topic": task_text,
            "executive_summary": executive_summary,
            "key_findings": findings,
            "implications": implications,
            "evidence_gaps": gaps,
            "recommendations": recommendations,
            "prioritized_recommendations": prioritized,
            "review_score": score,
            "review_approved": approved,
            "confidence": confidence,
            "confidence_basis": confidence_basis,
            "supported_findings": evidence_analysis["supported_findings"],
            "findings_needing_evidence": findings_needing_evidence,
            "findings_not_assessed": findings_not_assessed,
            "evidence_review_status": evidence_review_status,
            "evidence_warning": evidence_analysis["warning"],
            "source_quality": source_quality,
            "context_constraints": constraints,
        }

    analyze = run
    __call__ = run