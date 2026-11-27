
"""
ORBITX - Orchestrator
Coordinates all agents and manages the execution workflow.
"""

from typing import Any, Dict, Optional

from agent.manager import ManagerAgent
from agent.researcher import ResearcherAgent
from agent.reviewer import ReviewerAgent
from agent.analyst import AnalystAgent

from backend.llm_client import LLMClient
from backend.search_service import SearchService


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
                model = lambda prompt: self.llm_client.chat_json(
                    [
                        {
                            "role": "user",
                            "content": prompt,
                        }
                    ]
                )

            self.researcher = ResearcherAgent(
                model=model,
                search_service=self.search_service,
            )

        self.reviewer = reviewer or ReviewerAgent()
        self.analyst = analyst or AnalystAgent()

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

        # Step 2: Research using the LLM and web search service.
        try:
            research_result = self.researcher.run(
                task=manager_result["task"],
                context=manager_result["context"],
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

        # Step 5: Evaluate the workflow and evidence review.
        research_status = research_result.get("status")
        analysis_status = analysis_result.get("status")
        review_approved = review_result.get("approved", False)

        evidence_review = review_result.get("evidence_review", {})

        if not isinstance(evidence_review, dict):
            evidence_review = {}

        assessments = evidence_review.get("assessments", [])

        if not isinstance(assessments, list):
            assessments = []

        evidence_gap_statuses = {
            "weak_or_unmatched",
            "insufficient_evidence",
            "not_assessed",
        }

        evidence_gaps_found = any(
            isinstance(item, dict)
            and item.get("status") in evidence_gap_statuses
            for item in assessments
        )

        if evidence_gaps_found:
            evidence_review_status = "needs_evidence_review"
        else:
            evidence_review_status = "no_detected_gaps"

        review_status = (
            "approved"
            if review_approved
            else "needs_attention"
        )

        if (
            research_status != "completed"
            or analysis_status != "completed"
        ):
            overall_status = "incomplete"

        elif not review_approved:
            overall_status = "needs_attention"

        elif evidence_gaps_found:
            overall_status = "needs_evidence_review"

        else:
            overall_status = "completed"

        # Step 6: Build the final report.
        final_report = {
            "summary": analysis_result.get(
                "executive_summary", ""
            ),
            "key_findings": analysis_result.get(
                "key_findings", []
            ),
            "recommendations": analysis_result.get(
                "recommendations", []
            ),
            "evidence_gaps": analysis_result.get(
                "evidence_gaps", []
            ),
            "confidence": analysis_result.get(
                "confidence", "low"
            ),
            "review_score": review_result.get("score", 0),
            "approved": review_approved,
            "review_status": review_status,
            "evidence_review_status": evidence_review_status,
            "evidence_assessments": assessments,
        }

        return {
            "project": "ORBITX",
            "status": overall_status,
            "task": manager_result["task"],
            "execution_order": manager_result["execution_order"],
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
