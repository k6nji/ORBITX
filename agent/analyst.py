"""Analyst agent for synthesising Researcher output and Reviewer feedback."""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class AnalystAgent:
    """Turn research findings and review feedback into a concise analysis."""

    @staticmethod
    def _items(value: Any) -> List[Any]:
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _finding_text(item: Any) -> str:
        if isinstance(item, dict):
            return str(item.get("text", item.get("claim", item.get("finding", "")))).strip()
        return str(item).strip()

    @staticmethod
    def _unique(values: List[str]) -> List[str]:
        result: List[str] = []
        seen = set()
        for value in values:
            key = value.casefold()
            if value and key not in seen:
                seen.add(key)
                result.append(value)
        return result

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

        findings = self._unique(
            [self._finding_text(item) for item in self._items(research_result.get("findings"))]
        )
        summary = str(research_result.get("summary") or "").strip()
        limitations = self._unique(
            [str(item).strip() for item in self._items(research_result.get("limitations")) if str(item).strip()]
        )
        review_issues: List[str] = []
        review_suggestions: List[str] = []
        if review_result:
            review_issues = self._unique(
                [str(item).strip() for item in self._items(review_result.get("issues")) if str(item).strip()]
            )
            review_suggestions = self._unique(
                [str(item).strip() for item in self._items(review_result.get("suggestions")) if str(item).strip()]
            )

        gaps = self._unique(limitations + review_issues)
        recommendations = self._unique(review_suggestions)
        if not findings and not summary:
            recommendations.insert(0, "Request additional research before drawing conclusions.")

        if summary:
            executive_summary = summary
        elif findings:
            executive_summary = " ".join(findings[:3])
        else:
            executive_summary = "No research findings are available for analysis yet."

        score = review_result.get("score") if review_result else None
        approved = review_result.get("approved") if review_result else None
        if approved is True and len(gaps) == 0:
            confidence = "high"
            confidence_basis = "The reviewer approved the result and no explicit evidence gaps were reported."
        elif findings and summary and approved is not False:
            confidence = "medium"
            confidence_basis = "A summary and findings are available, but further validation may be needed."
        else:
            confidence = "low"
            confidence_basis = "The available research is incomplete or the reviewer identified unresolved issues."

        return {
            "agent": "analyst",
            "status": "completed" if (summary or findings) else "incomplete",
            "topic": str(research_result.get("task") or "").strip(),
            "executive_summary": executive_summary,
            "key_findings": findings,
            "implications": self._items(research_result.get("implications")),
            "evidence_gaps": gaps,
            "recommendations": recommendations,
            "review_score": score,
            "review_approved": approved,
            "confidence": confidence,
            "confidence_basis": confidence_basis,
            
        }

    analyze = run
    __call__ = run
