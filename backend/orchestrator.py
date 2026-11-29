"""
ORBITX - Orchestrator
Coordinates all agents and manages the execution workflow.
"""

import re
from typing import Any, Dict, List, Optional

from agent.analyst import AnalystAgent
from agent.manager import ManagerAgent
from agent.researcher import ResearcherAgent
from agent.reviewer import ReviewerAgent

from backend.llm_client import LLMClient
from backend.search_service import SearchService


def _detect_language(text: str, context: Optional[Dict[str, Any]] = None) -> str:
    """Detect user language ('ar' or 'en') from context or task text."""
    ctx = context if isinstance(context, dict) else {}
    explicit = str(ctx.get("language") or ctx.get("lang") or "").strip().lower()
    if explicit.startswith("ar"):
        return "ar"
    if explicit.startswith("en"):
        return "en"

    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", str(text or "")))
    latin_chars = len(re.findall(r"[A-Za-z]", str(text or "")))
    return "ar" if arabic_chars >= latin_chars and arabic_chars > 0 else "en"


class Orchestrator:
    """Coordinate the ORBITX agents from task input to final report."""

    def __init__(
        self,
        manager=None,
        researcher=None,
        reviewer=None,
        analyst=None,
        llm_client=None,
        search_service=None,
    ):
        self.manager = manager or ManagerAgent()
        self.llm_client = llm_client or LLMClient()
        self.search_service = search_service or SearchService()

        if researcher is not None:
            self.researcher = researcher
        else:
            model = None
            if self.llm_client.is_configured():
                def _call_llm_json(prompt: str) -> Dict[str, Any]:
                    return self.llm_client.chat_json(
                        [{"role": "user", "content": prompt}]
                    )
                model = _call_llm_json

            self.researcher = ResearcherAgent(
                model=model,
                search_service=self.search_service,
            )

        self.reviewer = reviewer or ReviewerAgent()
        self.analyst = analyst or AnalystAgent()

    @staticmethod
    def _build_fallback_summary(
        task: str,
        lang: str,
        research_result: Dict[str, Any],
        analysis_result: Dict[str, Any],
    ) -> str:
        """Build a helpful fallback summary when external evidence is absent or partial."""
        existing_summary = str(analysis_result.get("executive_summary") or "").strip()
        if existing_summary and not existing_summary.lower().startswith("limited structured output"):
            return existing_summary

        findings = analysis_result.get("key_findings") or research_result.get("findings") or []
        clean_findings = [str(item).strip() for item in findings if str(item).strip()]
        if clean_findings:
            return " ".join(clean_findings[:2])

        if lang == "ar":
            return (
                f"تمت معالجة المهمة «{task}» ضمن المتاح حاليًا دون توفر مصادر خارجية كافية. "
                "تُعرض النتيجة بحدود ثقة واضحة ويمكن تزويد النظام بتفاصيل أو مصادر إضافية لتعميق التحليل."
            )
        return (
            f"Processed task '{task}' with available context in the absence of sufficient external sources. "
            "Results are presented with clear confidence bounds; add more context or sources to refine further."
        )

    def run(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:

        # Step 1: Validate and organize the task.
        try:
            manager_result = self.manager.run(task, context)
        except (TypeError, ValueError) as error:
            return {
                "status": "error",
                "stage": "manager",
                "error": str(error),
            }
        except Exception as error:
            return {
                "status": "error",
                "stage": "manager",
                "error": f"{type(error).__name__}: {error}",
            }

        if not isinstance(manager_result, dict) or "task" not in manager_result:
            return {
                "status": "error",
                "stage": "manager",
                "error": "Manager must return a dictionary containing 'task'.",
            }

        managed_task = manager_result["task"]
        managed_context = manager_result.get("context")
        execution_order = manager_result.get("execution_order", [])
        target_lang = _detect_language(managed_task, managed_context)

        if isinstance(managed_context, dict) and "language" not in managed_context:
            managed_context = dict(managed_context)
            managed_context["language"] = target_lang

        # Step 2: Research using the LLM and web search service.
        try:
            research_result = self.researcher.run(
                task=managed_task,
                context=managed_context,
            )
        except Exception as error:
            return {
                "status": "error",
                "stage": "researcher",
                "manager": manager_result,
                "error": f"{type(error).__name__}: {error}",
            }

        if not isinstance(research_result, dict):
            return {
                "status": "error",
                "stage": "researcher",
                "manager": manager_result,
                "error": "Researcher must return a dictionary.",
            }

        # Step 3: Review the research.
        try:
            review_result = self.reviewer.run(research_result)
        except Exception as error:
            return {
                "status": "error",
                "stage": "reviewer",
                "manager": manager_result,
                "research": research_result,
                "error": f"{type(error).__name__}: {error}",
            }

        if not isinstance(review_result, dict):
            return {
                "status": "error",
                "stage": "reviewer",
                "manager": manager_result,
                "research": research_result,
                "error": "Reviewer must return a dictionary.",
            }

        # Step 4: Analyze the research and review feedback.
        try:
            analysis_result = self.analyst.run(
                research_result,
                review_result,
            )
        except Exception as error:
            return {
                "status": "error",
                "stage": "analyst",
                "manager": manager_result,
                "research": research_result,
                "review": review_result,
                "error": f"{type(error).__name__}: {error}",
            }

        if not isinstance(analysis_result, dict):
            return {
                "status": "error",
                "stage": "analyst",
                "manager": manager_result,
                "research": research_result,
                "review": review_result,
                "error": "Analyst must return a dictionary.",
            }

        # Step 5: Evaluate workflow, evidence review status, and fallback handling.
        research_status = research_result.get("status")
        analysis_status = analysis_result.get("status")
        review_approved = bool(review_result.get("approved", False))
        review_score = review_result.get("score", 0)

        evidence_review = review_result.get("evidence_review", {})
        if not isinstance(evidence_review, dict):
            evidence_review = {}

        assessments = evidence_review.get("assessments", [])
        if not isinstance(assessments, list):
            assessments = []

        sources = research_result.get("sources")
        has_sources = isinstance(sources, list) and len(sources) > 0

        # Real evidence gaps only apply when sources exist and claims fail matching
        # or have insufficient source support.
        real_gap_statuses = {"weak_or_unmatched", "insufficient_evidence"}
        evidence_gaps_found = has_sources and any(
            isinstance(item, dict) and item.get("status") in real_gap_statuses
            for item in assessments
        )

        analyst_gap_status = analysis_result.get("evidence_review_status")
        if evidence_gaps_found or analyst_gap_status == "needs_evidence_review":
            evidence_review_status = "needs_evidence_review"
        elif has_sources and assessments:
            evidence_review_status = "no_detected_gaps"
        else:
            evidence_review_status = "no_detected_gaps"

        review_status = "approved" if review_approved else "needs_attention"

        has_any_content = bool(
            str(analysis_result.get("executive_summary") or "").strip()
            or analysis_result.get("key_findings")
            or research_result.get("findings")
        )

        fallback_used = False
        if not has_any_content or research_status != "completed" or analysis_status != "completed":
            fallback_used = True

        summary_text = self._build_fallback_summary(
            task=managed_task,
            lang=target_lang,
            research_result=research_result,
            analysis_result=analysis_result,
        )

        key_findings: List[Any] = list(analysis_result.get("key_findings") or [])
        if not key_findings and research_result.get("findings"):
            key_findings = list(research_result.get("findings") or [])
        if not key_findings:
            key_findings = [summary_text]

        recommendations: List[Any] = list(analysis_result.get("recommendations") or [])
        if not recommendations:
            recommendations = (
                [
                    "البدء بأعلى نقطة أولوية تتناسب مع السياق والميزانية المتاحة، ثم التحقق من المصادر عند الحاجة."
                    if target_lang == "ar"
                    else "Start with the highest-priority step aligned with context and budget, then verify sources as needed."
                ]
            )

        evidence_gaps: List[Any] = list(analysis_result.get("evidence_gaps") or [])
        if not has_sources:
            no_src_note = (
                "لم تُرفق مصادر خارجية؛ تعتمد النتيجة على السياق والتحليل المتاح وتُقدَّم بحدود ثقة واضحة."
                if target_lang == "ar"
                else "No external sources were attached; output relies on available context and analysis with explicit confidence bounds."
            )
            if no_src_note not in evidence_gaps:
                evidence_gaps.append(no_src_note)

        confidence = analysis_result.get("confidence", "medium")
        if fallback_used and confidence == "high":
            confidence = "medium"

        if fallback_used and not has_sources:
            overall_status = "completed_with_fallback"
        elif research_status != "completed" or analysis_status != "completed":
            overall_status = "incomplete"
        elif not review_approved and review_score < 50:
            overall_status = "needs_attention"
        elif evidence_gaps_found:
            overall_status = "needs_evidence_review"
        else:
            overall_status = "completed"

        # Step 6: Build the final report.
        final_report: Dict[str, Any] = {
            "language": target_lang,
            "fallback_used": fallback_used,
            "summary": summary_text,
            "key_findings": key_findings,
            "recommendations": recommendations,
            "evidence_gaps": evidence_gaps,
            "confidence": confidence,
            "confidence_basis": analysis_result.get("confidence_basis", ""),
            "review_score": review_score,
            "approved": review_approved,
            "review_status": review_status,
            "evidence_review_status": evidence_review_status,
            "evidence_assessments": assessments,
        }

        if isinstance(analysis_result.get("sources"), list):
            final_report["sources"] = analysis_result["sources"]
        elif isinstance(research_result.get("sources"), list):
            final_report["sources"] = research_result["sources"]
        else:
            final_report["sources"] = []

        return {
            "project": "ORBITX",
            "status": overall_status,
            "task": managed_task,
            "execution_order": execution_order,
            "manager": manager_result,
            "research": research_result,
            "review": review_result,
            "analysis": analysis_result,
            "review_status": review_status,
            "evidence_review_status": evidence_review_status,
            "final_report": final_report,
        }


# Allow the Orchestrator object to be called directly.
Orchestrator.__call__ = Orchestrator.run