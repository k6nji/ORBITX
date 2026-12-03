"""Reviewer agent for quality-checking ORBITX research results.

Performs deterministic structural checks and heuristic claim-to-evidence
matching. Distinguishes full-page evidence from RSS metadata, and balances
scoring when external web sources are unavailable or limited.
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
    "sources_present": "Sources are included when external evidence is used.",
    "source_urls_usable": "Source entries contain usable HTTP/HTTPS URLs.",
    "limitations_reported": "Uncertainties, assumptions, or limitations are disclosed.",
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


def _dedupe_preserve_order(items: List[str]) -> List[str]:
    result: List[str] = []
    seen = set()
    for item in items:
        cleaned = item.strip()
        key = cleaned.casefold()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


class ReviewerAgent:
    """Review research structure, confidence balance, and evidence alignment."""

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
            word
            for word in words
            if len(word) > 2
            and word not in STOP_WORDS
            and word not in ARABIC_STOP_WORDS
        }

    @staticmethod
    def _is_underspecified_task(
        task: str,
        summary: str = "",
        findings_text: str = "",
    ) -> bool:
        """Detect vague, incomplete, gibberish, flawed, or unresearched inputs in AR or EN."""
        cleaned = re.sub(r"\s+", " ", (task or "")).strip()
        if not cleaned:
            return True

        normalized = ReviewerAgent._normalize_arabic(cleaned)
        words = re.findall(r"[a-z0-9_]+|[\u0621-\u064A]+", normalized)
        if not words:
            return True

        if len(words) == 1 and len(words[0]) <= 2:
            return True

        if len(words) == 1:
            token = words[0]
            if (
                re.search(r"(.)\1\1", token)
                or re.search(r"(.{2})\1\1", token)
                or (
                    re.fullmatch(r"[\u0621-\u064A]{6,}", token)
                    and not (token.startswith("ال") and len(token) >= 7)
                )
                or (
                    re.fullmatch(r"[a-z]{4,}", token)
                    and (
                        bool(re.findall(r"[^aeiouy]{3,}", token))
                        or len(re.findall(r"[aeiouy]", token)) == 0
                        or (len(token) <= 6 and len(re.findall(r"[aeiouy]", token)) <= 1)
                        or any(
                            bg in token
                            for bg in ("jsh", "hgf", "qwr", "zxc", "vbn", "mnb", "fgh", "jkl")
                        )
                    )
                )
            ):
                return True

        vague_short_terms = {
            "الفرق",
            "فرق",
            "مقارنة",
            "مقارنه",
            "شرح",
            "اشرح",
            "تحليل",
            "تشفير",
            "difference",
            "compare",
            "explain",
            "analysis",
        }
        if len(words) <= 2 and normalized in vague_short_terms:
            return True

        ambiguous_markers = (
            "بينهما",
            "الاول",
            "الثاني",
            "هذا",
            "هذه",
            "ذلك",
            "تلك",
            "بدون تفاصيل",
            "بشكل عام",
            "ما هي افضل طريقة",
            "خلال ثانية",
            "without details",
            "compare them",
            "how does this work",
            "tell me about it",
        )
        if any(marker in normalized for marker in ambiguous_markers) and len(words) <= 10:
            return True

        summary_norm = ReviewerAgent._normalize_arabic(summary or "")
        findings_norm = ReviewerAgent._normalize_arabic(findings_text or "")
        combined_norm = f"{normalized} {summary_norm} {findings_norm}"

        flawed_markers = (
            "غير معروف",
            "غير مفهوم",
            "غير مفهومة",
            "غير واضح",
            "خطا املائي",
            "اخطاء املائية",
            "لا توجد معلومات",
            "لا توجد نتائج",
            "لم يتم العثور",
            "بدون توضيح",
            "لا يمكن تحديد",
            "لا يمكن اجراء مقارنة",
            "عدم توفر معلومات كافية",
            "does not correspond to recognizable",
            "cannot be determined",
            "meaning cannot be determined",
            "unable to determine",
            "nonsensical",
            "typographical error",
            "unknown term",
            "not found",
            "no reliable information",
            "no web evidence",
            "no search results",
            "no information available",
            "unrecognized",
            "gibberish",
            "meaningless",
        )
        if any(marker in combined_norm for marker in flawed_markers):
            return True

        return False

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
        parts = [ReviewerAgent._text(source.get(field)) for field in fields]
        return " ".join(part for part in parts if part)

    @staticmethod
    def _source_evidence_type(source: Any) -> str:
        """Classify evidence based on explicit fetching information."""
        if not isinstance(source, dict):
            return "unknown"

        fetch_status = ReviewerAgent._text(source.get("fetch_status")).lower()
        content = ReviewerAgent._text(source.get("content"))

        if fetch_status == "fetched" and content:
            return "full_page"

        if fetch_status == "rss_only":
            return "rss_metadata_only"

        return "unknown"

    @staticmethod
    def _confidence_band(score: int) -> str:
        if score >= 75:
            return "high"
        if score >= 45:
            return "medium"
        return "low"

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
                matches.append(
                    {
                        "source_index": source_index,
                        "url": self._source_url(source),
                        "overlapping_terms": sorted(overlap),
                        "overlap_ratio": round(overlap_ratio, 2),
                        "evidence_type": self._source_evidence_type(source),
                    }
                )

        if matches:
            result["status"] = "potentially_supported"
            result["matched_sources"] = matches

            if all(
                item["evidence_type"] == "rss_metadata_only"
                for item in matches
            ):
                result["message"] = (
                    "Textual overlap found in RSS metadata only; "
                    "full article text was not retrieved."
                )
            else:
                result["message"] = (
                    "Textual overlap found with one or more sources "
                    "(heuristic match, not independent verification)."
                )

        elif sources_with_text == 0:
            result["status"] = "no_external_source_text"
            result["message"] = (
                "No external source text was provided for comparison; "
                "treat as unverified externally unless known/assumed."
            )

        else:
            result["status"] = "unmatched_in_sources"
            result["message"] = (
                "No direct lexical match in provided sources; "
                "requires separate verification if factual or time-sensitive."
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
            "unmatched_in_sources": 0,
            "no_external_source_text": 0,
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
                "Lexical overlap is not proof of factual accuracy or source "
                "credibility. Absence of external sources does not automatically "
                "invalidate coherent analysis or foundational knowledge."
            ),
        }

    def run(self, research_result: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(research_result, dict):
            return {
                "agent": "reviewer",
                "status": "error",
                "approved": False,
                "score": 0,
                "confidence_level": "low",
                "confidence_reason": "Invalid research result structure.",
                "issues": ["Research result must be a dictionary."],
                "suggestions": [
                    "Pass the structured output returned by ResearcherAgent."
                ],
                "checks": {},
            }

        task_text = self._text(research_result.get("task"))
        summary_text = self._text(research_result.get("summary"))
        task_present = bool(task_text)
        summary_present = bool(summary_text)

        findings = self._items(research_result.get("findings"))
        finding_texts = [self._finding_text(item) for item in findings if self._finding_text(item)]
        findings_present = bool(finding_texts)
        underspecified_task = self._is_underspecified_task(
            task_text,
            summary_text,
            " ".join(finding_texts),
        )

        sources = self._items(research_result.get("sources"))
        source_urls = [self._source_url(source) for source in sources]
        usable_urls = [url for url in source_urls if self._usable_url(url)]

        sources_present = bool(sources)
        source_urls_usable = (
            bool(usable_urls) and len(usable_urls) == len(sources)
            if sources_present
            else True
        )

        limitations = self._items(research_result.get("limitations"))
        limitations_reported = any(bool(self._text(item)) for item in limitations)

        evidence_types = [self._source_evidence_type(source) for source in sources]
        rss_only_count = evidence_types.count("rss_metadata_only")
        full_page_count = evidence_types.count("full_page")
        unknown_count = evidence_types.count("unknown")

        full_content_available = full_page_count > 0

        checks = {
            "task_present": task_present,
            "task_well_specified": task_present and not underspecified_task,
            "summary_present": summary_present,
            "findings_present": findings_present,
            "sources_present": sources_present,
            "source_urls_usable": source_urls_usable,
            "limitations_reported": limitations_reported,
            "full_content_available": full_content_available,
        }

        score = 0
        if task_present:
            score += 10
        if summary_present:
            score += 25
        if findings_present:
            score += 30
        if limitations_reported:
            score += 10

        if sources_present:
            if full_page_count > 0:
                score += 15
            elif rss_only_count > 0:
                score += 8
            else:
                score += 6

            if len(usable_urls) == len(sources) and usable_urls:
                score += 10
            elif usable_urls:
                score += 5
        else:
            score += 5

        if underspecified_task:
            score -= 55

        structural_score = max(0, min(100, score))
        score = structural_score

        issues: List[str] = []
        suggestions: List[str] = []

        if not task_present:
            issues.append("The original research task is missing.")
            suggestions.append("Include the exact research question or task.")
        elif underspecified_task:
            issues.append(
                "The research task is underspecified, ambiguous, misspelled, or lacks reliable research evidence."
            )
            suggestions.append(
                "Specify the exact subject, entities, or constraints and verify spelling before relying on general assumptions."
            )

        if not summary_present:
            issues.append("The research summary is missing.")
            suggestions.append("Add a concise summary of the result.")

        if not findings_present:
            issues.append("No specific findings were provided.")
            suggestions.append(
                "Add specific, clear points or findings relevant to the task."
            )

        if not limitations_reported:
            suggestions.append(
                "State assumptions, scope limits, or items needing verification."
            )

        if sources_present and not (bool(usable_urls) and len(usable_urls) == len(sources)):
            issues.append(
                "One or more provided source entries lack a valid HTTP/HTTPS URL."
            )
            suggestions.append(
                "Ensure attached sources include valid HTTP/HTTPS URLs."
            )

        evidence_review = self._review_evidence(
            findings=findings,
            sources=sources,
        )

        if sources_present:
            unmatched_or_no_text = [
                a
                for a in evidence_review["assessments"]
                if a["status"] in ("unmatched_in_sources", "no_external_source_text")
            ]
            if unmatched_or_no_text:
                penalty = min(10, len(unmatched_or_no_text) * 3)
                score = max(0, score - penalty)
                suggestions.append(
                    "Verify claims without direct source overlap against primary references."
                )

            if rss_only_count == len(sources):
                score = min(score, 68)
                issues.append(
                    "Available sources contain RSS metadata only; full article text was not fetched."
                )
                suggestions.append(
                    "Fetch full source pages if detailed verification is needed."
                )
            elif rss_only_count > 0:
                score = max(0, score - min(8, rss_only_count * 3))
                suggestions.append(
                    "Prefer full-page sources when verifying key claims."
                )
        else:
            suggestions.append(
                "Add external sources if factual or up-to-date verification is required."
            )

        if underspecified_task:
            score = min(score, 35)

        score = max(0, min(100, score))
        confidence_level = self._confidence_band(score)

        if underspecified_task:
            confidence_reason = (
                "Task is unclear, misspelled, lacks specific context, or lacks "
                "reliable search evidence; findings cannot be verified reliably."
            )
        elif sources_present and full_page_count > 0:
            confidence_reason = (
                "Structured output with full-page source evidence available."
            )
        elif sources_present and rss_only_count > 0:
            confidence_reason = (
                "Structured output with preliminary RSS metadata; full pages not retrieved."
            )
        elif not sources_present and summary_present and findings_present:
            confidence_reason = (
                "Coherent structured response without external web sources; "
                "external verification not performed."
            )
        else:
            confidence_reason = (
                "Partial structure or limited supporting details."
            )

        approved = (
            score >= self.approval_threshold
            and task_present
            and summary_present
            and findings_present
            and not underspecified_task
        )

        return {
            "agent": "reviewer",
            "status": "reviewed",
            "approved": approved,
            "score": score,
            "structural_score": structural_score,
            "confidence_level": confidence_level,
            "confidence_reason": confidence_reason,
            "threshold": self.approval_threshold,
            "checks": checks,
            "criteria": self.criteria.copy(),
            "source_quality": {
                "total_sources": len(sources),
                "full_page_sources": full_page_count,
                "rss_only_sources": rss_only_count,
                "unknown_status_sources": unknown_count,
                "full_page_count": full_page_count,
                "rss_only_count": rss_only_count,
                "unknown_count": unknown_count,
                "full_content_available": full_content_available,
            },
            "evidence_review": evidence_review,
            "issues": _dedupe_preserve_order(issues),
            "suggestions": _dedupe_preserve_order(suggestions),
            "verification_scope": (
                "Structural checks, confidence calibration, and heuristic "
                "evidence matching. RSS metadata is treated as preliminary. "
                "Independent factual and live URL verification are not performed."
            ),
        }

    review = run
    __call__ = run