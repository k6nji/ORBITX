
"""Analyst agent for synthesising Researcher output and Reviewer feedback."""

from __future__ import annotations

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
    def _unique(values: List[str]) -> List[str]:
        result: List[str] = []
        seen = set()

        for value in values:
            value = value.strip()
            key = value.casefold()

            if value and key not in seen:
                seen.add(key)
                result.append(value)

        return result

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
        assessment_by_index = {}

        for assessment in assessments:
            if not isinstance(assessment, dict):
                continue

            index = assessment.get("finding_index")

            if isinstance(index, int) and not isinstance(index, bool) and index >= 0:
                assessment_by_index[index] = assessment

        # IMPORTANT:
        # Do not deduplicate this list before matching reviewer indexes.
        # The indexes refer to the original Researcher findings.
        for index, finding in enumerate(findings):

            # Empty findings are ignored, but their original positions
            # are preserved so later indexes remain aligned.
            if not finding:
                continue

            assessment = assessment_by_index.get(index)

            if not assessment:
                not_assessed.append({
                    "finding_index": index,
                    "finding": finding,
                    "status": "not_assessed",
                    "matched_sources": [],
                    "message": (
                        "No evidence assessment was provided for this finding."
                    ),
                })
                continue

            status = assessment.get("status", "not_assessed")

            item = {
                "finding_index": index,
                "finding": finding,
                "status": status,
                "matched_sources": assessment.get("matched_sources", []),
                "message": self._text(assessment.get("message")),
            }

            if status == "potentially_supported":
                supported.append(item)

            elif status in (
                "weak_or_unmatched",
                "insufficient_evidence",
            ):
                needs_review.append(item)

            else:
                not_assessed.append(item)

        return {
            "supported_findings": supported,
            "findings_needing_evidence": needs_review,
            "findings_not_assessed": not_assessed,
            "evidence_review_available": bool(assessments),
            "warning": (
                "Potential textual support does not establish factual accuracy, "
                "source credibility, or independent verification."
            ),
        }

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

        # Preserve original finding positions for evidence assessment.
        raw_findings = [
            self._finding_text(item)
            for item in self._items(research_result.get("findings"))
        ]

        # Deduplicate only the findings displayed in the final analysis.
        findings = self._unique(raw_findings)

        summary = self._text(research_result.get("summary"))

        limitations = self._unique([
            self._text(item)
            for item in self._items(research_result.get("limitations"))
        ])

        review_issues: List[str] = []
        review_suggestions: List[str] = []

        if review_result:
            review_issues = self._unique([
                self._text(item)
                for item in self._items(review_result.get("issues"))
            ])

            review_suggestions = self._unique([
                self._text(item)
                for item in self._items(review_result.get("suggestions"))
            ])

        # Analyze evidence against the original Researcher findings.
        evidence_analysis = self._analyze_evidence(
            findings=raw_findings,
            review_result=review_result,
        )

        findings_needing_evidence = (
            evidence_analysis["findings_needing_evidence"]
        )

        findings_not_assessed = (
            evidence_analysis["findings_not_assessed"]
        )

        # Build explicit evidence gaps.
        generated_evidence_gaps = []

        for item in findings_needing_evidence:
            generated_evidence_gaps.append(
                f"Finding {item['finding_index'] + 1} needs additional evidence: "
                f"{item['finding']}"
            )

        for item in findings_not_assessed:
            generated_evidence_gaps.append(
                f"Finding {item['finding_index'] + 1} has not been assessed "
                f"against source evidence: {item['finding']}"
            )

        gaps = self._unique(
            limitations
            + review_issues
            + generated_evidence_gaps
        )

        recommendations = list(review_suggestions)

        if findings_needing_evidence:
            recommendations.append(
                "Collect relevant source passages for findings without sufficient textual support."
            )

        if findings_not_assessed:
            recommendations.append(
                "Run evidence assessment for findings that have not yet been reviewed."
            )

        if not findings and not summary:
            recommendations.insert(
                0,
                "Request additional research before drawing conclusions.",
            )

        recommendations = self._unique(recommendations)

        # Build the executive summary.
        if summary:
            executive_summary = summary
        elif findings:
            executive_summary = " ".join(findings[:3])
        else:
            executive_summary = (
                "No research findings are available for analysis yet."
            )

        score = review_result.get("score") if review_result else None
        approved = review_result.get("approved") if review_result else None

        evidence_review_available = evidence_analysis[
            "evidence_review_available"
        ]

        has_evidence_gaps = bool(
            findings_needing_evidence or findings_not_assessed
        )

        # Confidence is deliberately conservative.
        # Lexical overlap alone can never justify high confidence.
        if not findings or not summary or approved is False:
            confidence = "low"
            confidence_basis = (
                "The research is incomplete or the reviewer did not approve it."
            )

        elif has_evidence_gaps:
            confidence = "low"
            confidence_basis = (
                "One or more findings lack sufficient textual evidence "
                "or have not been assessed."
            )

        elif evidence_review_available:
            confidence = "medium"
            confidence_basis = (
                "All assessed findings have potential textual overlap with "
                "available sources. This is not independent factual verification."
            )

        else:
            confidence = "medium"
            confidence_basis = (
                "A summary and findings are available, but claim-to-evidence "
                "assessment is unavailable. Independent validation is still needed."
            )

        # Evidence review status.
        if has_evidence_gaps:
            evidence_review_status = "needs_evidence_review"
        elif evidence_review_available:
            evidence_review_status = "no_detected_gaps"
        else:
            evidence_review_status = "not_available"

        implications = self._items(
            research_result.get("implications")
        )

        return {
            "agent": "analyst",
            "status": "completed" if (summary or findings) else "incomplete",
            "topic": self._text(research_result.get("task")),
            "executive_summary": executive_summary,
            "key_findings": findings,
            "implications": implications,

            # Existing fields retained for compatibility.
            "evidence_gaps": gaps,
            "recommendations": recommendations,
            "review_score": score,
            "review_approved": approved,
            "confidence": confidence,
            "confidence_basis": confidence_basis,

            # Evidence analysis fields.
            "supported_findings": evidence_analysis[
                "supported_findings"
            ],
            "findings_needing_evidence": findings_needing_evidence,
            "findings_not_assessed": findings_not_assessed,
            "evidence_review_status": evidence_review_status,
            "evidence_warning": evidence_analysis["warning"],
        }

    analyze = run
    __call__ = run
