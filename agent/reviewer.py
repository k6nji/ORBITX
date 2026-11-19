"""Reviewer agent for quality-checking ORBITX research results.

This reviewer performs deterministic structural and evidence checks. It does
not claim to fact-check source contents or verify live URLs; those require an
external source-verification capability.
"""

from __future__ import annotations

from typing import Any, Dict, List

REVIEW_CRITERIA = {
    "task_present": "The original research task is clear.",
    "summary_present": "A concise summary is provided.",
    "findings_present": "At least one specific finding is provided.",
    "sources_present": "Sources are included for evidence-based claims.",
    "source_urls_usable": "Source entries contain usable HTTP/HTTPS URLs.",
    "limitations_reported": "Uncertainties or limitations are disclosed when relevant.",
}


class ReviewerAgent:
    """Review a Researcher result and return a score, issues, and suggestions."""

    def __init__(self, approval_threshold: int = 70) -> None:
        if not 0 <= approval_threshold <= 100:
            raise ValueError("approval_threshold must be between 0 and 100.")
        self.approval_threshold = approval_threshold
        self.criteria = REVIEW_CRITERIA.copy()

    @staticmethod
    def _text(value: Any) -> str:
        return str(value).strip() if value is not None else ""

    @staticmethod
    def _items(value: Any) -> List[Any]:
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _source_url(source: Any) -> str:
        if isinstance(source, str):
            return source.strip()
        if isinstance(source, dict):
            return str(source.get("url", "")).strip()
        return ""

    def run(self, research_result: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(research_result, dict):
            return {
                "agent": "reviewer",
                "status": "error",
                "approved": False,
                "score": 0,
                "issues": ["Research result must be a dictionary."],
                "suggestions": ["Pass the structured output returned by ResearcherAgent."],
                "checks": {},
            }

        task_present = bool(self._text(research_result.get("task")))
        summary_present = bool(self._text(research_result.get("summary")))
        findings = self._items(research_result.get("findings"))
        findings_present = any(
            bool(self._text(item.get("text", item.get("claim", ""))) if isinstance(item, dict) else self._text(item))
            for item in findings
        )
        sources = self._items(research_result.get("sources"))
        source_urls = [self._source_url(source) for source in sources]
        usable_urls = [url for url in source_urls if url.startswith(("https://", "http://"))]
        sources_present = bool(sources)
        source_urls_usable = bool(usable_urls) and len(usable_urls) == len(sources)
        limitations = self._items(research_result.get("limitations"))
        limitations_reported = bool([item for item in limitations if self._text(item)])

        checks = {
            "task_present": task_present,
            "summary_present": summary_present,
            "findings_present": findings_present,
            "sources_present": sources_present,
            "source_urls_usable": source_urls_usable,
            "limitations_reported": limitations_reported,
        }
        weights = {
            "task_present": 10,
            "summary_present": 20,
            "findings_present": 25,
            "sources_present": 15,
            "source_urls_usable": 20,
            "limitations_reported": 10,
        }
        score = sum(weight for name, weight in weights.items() if checks[name])

        issues: List[str] = []
        suggestions: List[str] = []
        missing_messages = {
            "task_present": "The original research task is missing.",
            "summary_present": "The research summary is missing.",
            "findings_present": "No specific findings were provided.",
            "sources_present": "No sources were provided.",
            "source_urls_usable": "One or more source entries do not contain a usable HTTP/HTTPS URL.",
            "limitations_reported": "No limitations or uncertainty notes were reported.",
        }
        suggestion_messages = {
            "task_present": "Include the exact research question or task.",
            "summary_present": "Add a concise summary of the result.",
            "findings_present": "Add specific, independently understandable findings.",
            "sources_present": "Attach sources for factual claims.",
            "source_urls_usable": "Use source objects with title, publisher, and a valid URL.",
            "limitations_reported": "State what could not be verified and any scope limitations.",
        }
        for name, passed in checks.items():
            if not passed:
                issues.append(missing_messages[name])
                suggestions.append(suggestion_messages[name])

        # This is a structure/evidence review, not independent fact verification.
        approved = score >= self.approval_threshold and task_present and summary_present and findings_present
        return {
            "agent": "reviewer",
            "status": "reviewed",
            "approved": approved,
            "score": score,
            "threshold": self.approval_threshold,
            "checks": checks,
            "criteria": self.criteria.copy(),
            "issues": issues,
            "suggestions": suggestions,
            "verification_scope": "Structural and evidence-presence checks only; source content and live URLs were not independently verified.",
        }

    review = run
    __call__ = run
