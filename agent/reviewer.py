
"""Reviewer agent for quality-checking ORBITX research results.

Performs deterministic structural checks and heuristic claim-to-evidence
matching. Distinguishes full-page evidence from RSS metadata.
Text overlap is not factual verification.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List
from urllib.parse import urlparse


REVIEW_CRITERIA = {
    "task_present": "The original research task is clear.",
    "summary_present": "A concise summary is provided.",
    "findings_present": "At least one specific finding is provided.",
    "sources_present": "Sources are included for evidence-based claims.",
    "source_urls_usable": "Source entries contain usable HTTP/HTTPS URLs.",
    "limitations_reported": "Uncertainties or limitations are disclosed when relevant.",
    "full_content_available": "Full source content is available where required.",
}


STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are",
    "was", "were", "has", "have", "had", "its", "into", "their",
    "they", "them", "than", "then", "when", "where", "which",
    "while", "about", "also", "such", "more", "most", "some",
    "many", "much", "very", "over", "under", "between", "through",
    "using", "used", "use", "can", "could", "would", "should",
    "will", "may", "might", "not", "but", "all", "any", "each",
    "other", "been", "being", "one", "two", "first", "second",
    "based", "according", "including", "include",
}


ARABIC_STOP_WORDS = {
    "في", "من", "على", "الى", "عن", "مع", "هذا", "هذه",
    "ذلك", "تلك", "هو", "هي", "هم", "كما", "كان", "كانت",
    "يكون", "تكون", "تم", "قد", "ما", "لا", "لم", "لن",
    "ان", "او", "بين", "بعد", "قبل", "كل", "بعض", "هناك",
    "حيث", "عند", "ضمن", "بشكل", "حول", "مثل", "التي",
    "الذي", "الذين", "وقد", "وهي", "وهو", "انه", "انها",
    "به", "بها", "له", "لها", "ايضا",
}


class ReviewerAgent:
    """Review research structure and potential evidence alignment."""

    def __init__(self, approval_threshold: int = 70) -> None:
        if not 0 <= approval_threshold <= 100:
            raise ValueError("approval_threshold must be between 0 and 100.")

        self.approval_threshold = approval_threshold
        self.criteria = REVIEW_CRITERIA.copy()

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
    def _items(value: Any) -> List[Any]:
        if value is None:
            return []
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _finding_text(finding: Any) -> str:
        if isinstance(finding, dict):
            return (
                ReviewerAgent._text(finding.get("text"))
                or ReviewerAgent._text(finding.get("claim"))
                or ReviewerAgent._text(finding.get("finding"))
            )
        return ReviewerAgent._text(finding)

    @staticmethod
    def _source_url(source: Any) -> str:
        if isinstance(source, str):
            return source.strip()
        if isinstance(source, dict):
            return ReviewerAgent._text(source.get("url"))
        return ""

    @staticmethod
    def _usable_url(url: str) -> bool:
        try:
            parsed = urlparse(url)
            return (
                parsed.scheme.lower() in ("http", "https")
                and bool(parsed.hostname)
                and " " not in url
            )
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _normalize_arabic(text: str) -> str:
        text = unicodedata.normalize("NFKC", text.lower())
        text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
        text = text.replace("ـ", "")

        return (
            text.replace("أ", "ا")
            .replace("إ", "ا")
            .replace("آ", "ا")
            .replace("ٱ", "ا")
            .replace("ى", "ي")
        )

    @staticmethod
    def _tokens(text: str) -> set:
        if not text:
            return set()

        normalized = ReviewerAgent._normalize_arabic(text)

        words = re.findall(
            r"[a-zA-Z0-9_]+|[\u0621-\u064A]+",
            normalized,
        )

        return {
            word for word in words
            if len(word) > 2
            and word not in STOP_WORDS
            and word not in ARABIC_STOP_WORDS
        }

    @staticmethod
    def _source_evidence(source: Any) -> str:
        """Collect available textual evidence from a source."""
        if not isinstance(source, dict):
            return ""

        fields = (
            "title",
            "publisher",
            "snippet",
            "description",
            "content",
        )

        parts = [
            ReviewerAgent._text(source.get(field))
            for field in fields
        ]

        return " ".join(part for part in parts if part)

    @staticmethod
    def _source_evidence_type(source: Any) -> str:
        """Classify evidence based on explicit fetching information."""
        if not isinstance(source, dict):
            return "unknown"

        fetch_status = ReviewerAgent._text(
            source.get("fetch_status")
        ).lower()

        content = ReviewerAgent._text(source.get("content"))

        if fetch_status == "fetched" and content:
            return "full_page"

        if fetch_status == "rss_only":
            return "rss_metadata_only"

        return "unknown"

    def _review_finding_evidence(
        self,
        finding: Any,
        sources: List[Any],
        finding_index: int,
    ) -> Dict[str, Any]:
        """Find possible textual overlap without claiming verification."""

        claim = self._finding_text(finding)
        claim_tokens = self._tokens(claim)

        result = {
            "finding_index": finding_index,
            "finding": claim,
            "status": "not_assessed",
            "matched_sources": [],
            "message": "",
        }

        if not claim:
            result["message"] = "Finding has no readable text."
            return result

        if len(claim_tokens) < 2:
            result["message"] = (
                "Finding contains too little distinctive text for matching."
            )
            return result

        sources_with_text = 0
        matches = []

        for source_index, source in enumerate(sources):
            evidence_text = self._source_evidence(source)

            if not evidence_text:
                continue

            evidence_tokens = self._tokens(evidence_text)

            if not evidence_tokens:
                continue

            sources_with_text += 1

            overlap = claim_tokens.intersection(evidence_tokens)
            overlap_ratio = len(overlap) / len(claim_tokens)

            if len(overlap) >= 2 and overlap_ratio >= 0.25:
                matches.append({
                    "source_index": source_index,
                    "url": self._source_url(source),
                    "overlapping_terms": sorted(overlap),
                    "overlap_ratio": round(overlap_ratio, 2),
                    "evidence_type": self._source_evidence_type(source),
                })

        if matches:
            result["status"] = "potentially_supported"
            result["matched_sources"] = matches

            if all(
                item["evidence_type"] == "rss_metadata_only"
                for item in matches
            ):
                result["message"] = (
                    "Textual overlap was found only in RSS metadata. "
                    "The full article content was not retrieved."
                )
            else:
                result["message"] = (
                    "Textual overlap found with one or more sources. "
                    "This is not independent factual verification."
                )

        elif sources_with_text == 0:
            result["status"] = "insufficient_evidence"
            result["message"] = (
                "No usable textual source evidence was available "
                "for comparison."
            )

        else:
            result["status"] = "weak_or_unmatched"
            result["message"] = (
                "No sufficient textual overlap was found. "
                "This does not prove the finding is false."
            )

        return result

    def _review_evidence(
        self,
        findings: List[Any],
        sources: List[Any],
    ) -> Dict[str, Any]:

        assessments = [
            self._review_finding_evidence(
                finding=finding,
                sources=sources,
                finding_index=index,
            )
            for index, finding in enumerate(findings)
            if self._finding_text(finding)
        ]

        counts = {
            "potentially_supported": 0,
            "weak_or_unmatched": 0,
            "insufficient_evidence": 0,
            "not_assessed": 0,
        }

        for assessment in assessments:
            status = assessment["status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "total_findings_reviewed": len(assessments),
            "counts": counts,
            "assessments": assessments,
            "method": (
                "Deterministic lexical overlap between finding text "
                "and source title, publisher, snippet, description, "
                "or fetched content. Arabic and English tokenization "
                "with basic Arabic normalization."
            ),
            "warning": (
                "Potential textual support is not proof of factual accuracy, "
                "source credibility, or causal correctness. "
                "Live URLs and source contents were not independently verified."
            ),
        }

    def run(self, research_result: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(research_result, dict):
            return {
                "agent": "reviewer",
                "status": "error",
                "approved": False,
                "score": 0,
                "issues": ["Research result must be a dictionary."],
                "suggestions": [
                    "Pass the structured output returned by ResearcherAgent."
                ],
                "checks": {},
            }

        task_present = bool(self._text(research_result.get("task")))
        summary_present = bool(self._text(research_result.get("summary")))

        findings = self._items(research_result.get("findings"))
        findings_present = any(
            bool(self._finding_text(item))
            for item in findings
        )

        sources = self._items(research_result.get("sources"))

        source_urls = [
            self._source_url(source)
            for source in sources
        ]

        usable_urls = [
            url for url in source_urls
            if self._usable_url(url)
        ]

        sources_present = bool(sources)
        source_urls_usable = (
            bool(usable_urls)
            and len(usable_urls) == len(sources)
        )

        limitations = self._items(
            research_result.get("limitations")
        )

        limitations_reported = any(
            bool(self._text(item))
            for item in limitations
        )

        # Explicitly classify sources. Unknown status is not assumed
        # to mean that a page was or was not fetched.
        evidence_types = [
            self._source_evidence_type(source)
            for source in sources
        ]

        rss_only_count = evidence_types.count("rss_metadata_only")
        full_page_count = evidence_types.count("full_page")

        full_content_available = full_page_count > 0

        checks = {
            "task_present": task_present,
            "summary_present": summary_present,
            "findings_present": findings_present,
            "sources_present": sources_present,
            "source_urls_usable": source_urls_usable,
            "limitations_reported": limitations_reported,
            "full_content_available": full_content_available,
        }

        weights = {
            "task_present": 10,
            "summary_present": 20,
            "findings_present": 25,
            "sources_present": 15,
            "source_urls_usable": 20,
            "limitations_reported": 10,
        }

        # Preserve the original structural score.
        structural_score = sum(
            weight
            for name, weight in weights.items()
            if checks[name]
        )

        score = structural_score

        issues: List[str] = []
        suggestions: List[str] = []

        missing_messages = {
            "task_present": "The original research task is missing.",
            "summary_present": "The research summary is missing.",
            "findings_present": "No specific findings were provided.",
            "sources_present": "No sources were provided.",
            "source_urls_usable": (
                "One or more source entries do not contain "
                "a usable HTTP/HTTPS URL."
            ),
            "limitations_reported": (
                "No limitations or uncertainty notes were reported."
            ),
        }

        suggestion_messages = {
            "task_present": "Include the exact research question or task.",
            "summary_present": "Add a concise summary of the result.",
            "findings_present": (
                "Add specific, independently understandable findings."
            ),
            "sources_present": "Attach sources for factual claims.",
            "source_urls_usable": (
                "Use source objects with title, publisher, and a valid URL."
            ),
            "limitations_reported": (
                "State what could not be verified and any scope limitations."
            ),
        }

        for name, passed in checks.items():
            if name == "full_content_available":
                continue

            if not passed:
                issues.append(missing_messages[name])
                suggestions.append(suggestion_messages[name])

        evidence_review = self._review_evidence(
            findings=findings,
            sources=sources,
        )

        for assessment in evidence_review["assessments"]:
            if assessment["status"] in (
                "weak_or_unmatched",
                "insufficient_evidence",
            ):
                issues.append(
                    f"Finding {assessment['finding_index'] + 1}: "
                    f"{assessment['message']}"
                )

                suggestions.append(
                    "Review this finding and attach a relevant source "
                    "passage or supporting reference."
                )

        # RSS-only evidence is preliminary metadata, not full article
        # evidence. It must not receive full approval.
        if sources and rss_only_count == len(sources):
            score = min(score, 55)

            issues.append(
                "All available sources contain RSS metadata only. "
                "No full article content was retrieved."
            )

            suggestions.append(
                "Retrieve and review the original publisher pages "
                "before approving the research report."
            )

        elif rss_only_count > 0:
            score = max(0, score - min(20, rss_only_count * 5))

            issues.append(
                f"{rss_only_count} source(s) contain RSS metadata only."
            )

            suggestions.append(
                "Prefer full publisher-page content for important findings."
            )
        score = max(0, min(100, score))

        # A report based entirely on RSS metadata cannot be approved,
        # even if its structure and URLs are complete.
        evidence_is_adequate = (
    not sources
    or rss_only_count == 0
)

        approved = (
            score >= self.approval_threshold
            and task_present
            and summary_present
            and findings_present
            and evidence_is_adequate
        )

        return {
            "agent": "reviewer",
            "status": "reviewed",
            "approved": approved,
            "score": score,
            "structural_score": structural_score,
            "threshold": self.approval_threshold,
            "checks": checks,
            "criteria": self.criteria.copy(),
            "source_quality": {
                "total_sources": len(sources),
                "full_page_sources": full_page_count,
                "rss_only_sources": rss_only_count,
                "unknown_status_sources": evidence_types.count("unknown"),
                "full_content_available": full_content_available,
            },
            "evidence_review": evidence_review,
            "issues": issues,
            "suggestions": suggestions,
            "verification_scope": (
                "Structural checks and heuristic evidence matching only. "
                "RSS metadata is treated as preliminary evidence. "
                "No independent factual verification or live URL verification "
                "was performed."
            ),
        }

    review = run
    __call__ = run
