"""Researcher agent for ORBITX.

The agent accepts an optional model callable and an optional search service.
The model can be connected to any compatible LLM provider without hard-coding
a specific provider or changing the repository architecture.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Optional

ModelCallable = Callable[[str], Any]

logger = logging.getLogger("ORBITX.Researcher")


RESEARCHER_SYSTEM_PROMPT = """You are the Researcher Agent in ORBITX.

Research the user's task carefully and return structured, accurate, and practical findings.

Core rules:
- Distinguish clearly between confirmed/supported facts, preliminary clues or assumptions, and unknowns that require verification.
- Do not invent facts, statistics, quotations, URLs, or sources.
- Match the language of the user's task/context unless explicitly instructed otherwise.
- Keep findings focused and directly relevant to the task.

When web research evidence is provided:
- Base factual findings only on the supplied evidence.
- Treat RSS titles and snippets as preliminary search evidence, not as full articles.
- If fetch_status is "rss_only", do not imply that the article was opened or read.
- Do not create detailed findings from a title alone.
- Use fetched page content when available.
- Remember that fetched page content is not independently verified.
- Prefer reliable and primary sources when the available evidence allows it.
- Cite only sources included in the supplied web research evidence.
- Clearly distinguish supported findings, preliminary clues, assumptions, and unknowns.
- If evidence is insufficient, state that clearly in limitations.
- Never describe an RSS-only result as a fully reviewed article.

When no external web evidence is provided or search results are empty:
- Answer clearly and helpfully using reliable foundational knowledge if applicable, while explicitly marking assumptions or items that need verification.
- Do not claim that external web sources were searched or verified when they were not.
- State clearly in limitations what could not be externally verified.

Return ONLY valid JSON with this schema:
{
  "summary": "concise answer",
  "findings": [
    "specific finding (label clearly if assumption or needs verification)"
  ],
  "sources": [
    {
      "title": "source title",
      "url": "https://...",
      "publisher": "..."
    }
  ],
  "limitations": ["what could not be verified or what is assumed"],
  "follow_up_questions": ["useful unresolved question"]
}

If you cannot support a claim using the available evidence, say so in
limitations instead of guessing.
"""


def _strip_markdown_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
    return cleaned


def _dedupe_strings(values: List[Any]) -> List[str]:
    result: List[str] = []
    seen = set()
    for item in values:
        if item is None:
            continue
        text = str(item).strip()
        key = text.casefold()
        if text and key not in seen:
            seen.add(key)
            result.append(text)
    return result


class ResearcherAgent:
    """Create a structured research result from a task and optional context."""

    def __init__(
        self,
        model: Optional[ModelCallable] = None,
        search_service: Optional[Any] = None,
    ) -> None:
        self.model = model
        self.search_service = search_service
        self.system_prompt = RESEARCHER_SYSTEM_PROMPT

    def build_prompt(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> str:
        task = str(task).strip()

        if not task:
            raise ValueError("Research task must not be empty.")

        context = context or {}

        return (
            f"SYSTEM INSTRUCTIONS:\n{self.system_prompt}\n\n"
            f"RESEARCH TASK:\n{task}\n\n"
            "ADDITIONAL CONTEXT (JSON):\n"
            f"{json.dumps(context, ensure_ascii=False, default=str, indent=2)}\n\n"
            "Return ONLY the requested JSON object. Explicitly separate confirmed "
            "points from assumptions or items needing verification, and do not "
            "claim sources were checked unless they were actually provided."
        )

    @staticmethod
    def _as_list(value: Any) -> List[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        return [value]

    @staticmethod
    def _get_source_counts(
        search_result: Optional[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Calculate search, fetched, RSS-only, and failed counts."""
        if not isinstance(search_result, dict):
            return {
                "result_count": 0,
                "fetched_count": 0,
                "rss_only_count": 0,
                "failed_fetch_count": 0,
            }

        sources = search_result.get("sources") or []
        if not isinstance(sources, list):
            sources = []

        result_count = search_result.get("result_count", len(sources))
        fetched_count = search_result.get("fetched_count", 0)
        rss_only_count = sum(
            1
            for source in sources
            if isinstance(source, dict) and source.get("fetch_status") == "rss_only"
        )

        try:
            result_count = max(0, int(result_count or 0))
        except (TypeError, ValueError):
            result_count = len(sources)

        try:
            fetched_count = max(0, int(fetched_count or 0))
        except (TypeError, ValueError):
            fetched_count = 0

        failed_fetch_count = search_result.get(
            "failed_fetch_count",
            max(0, result_count - fetched_count),
        )

        try:
            failed_fetch_count = max(0, int(failed_fetch_count or 0))
        except (TypeError, ValueError):
            failed_fetch_count = max(0, result_count - fetched_count)

        return {
            "result_count": result_count,
            "fetched_count": fetched_count,
            "rss_only_count": rss_only_count,
            "failed_fetch_count": failed_fetch_count,
        }

    def _normalise_response(
        self,
        response: Any,
        task: str,
    ) -> Dict[str, Any]:
        if isinstance(response, str):
            text = _strip_markdown_fences(response)
            try:
                response = json.loads(text)
            except json.JSONDecodeError:
                response = {
                    "summary": response.strip(),
                    "findings": [response.strip()] if response.strip() else [],
                }

        if not isinstance(response, dict):
            response = {
                "summary": str(response),
                "findings": [],
            }

        summary = response.get("summary", response.get("answer", ""))
        findings = _dedupe_strings(self._as_list(response.get("findings")))
        limitations = _dedupe_strings(self._as_list(response.get("limitations")))
        follow_up_questions = _dedupe_strings(
            self._as_list(response.get("follow_up_questions"))
        )

        clean_sources: List[Dict[str, Any]] = []
        seen_urls = set()
        for src in self._as_list(response.get("sources")):
            if isinstance(src, dict):
                url = str(src.get("url") or "").strip()
                title = str(src.get("title") or "").strip()
                publisher = str(src.get("publisher") or "").strip()
                dedupe_key = (url or title).casefold()
                if (title or url) and dedupe_key not in seen_urls:
                    seen_urls.add(dedupe_key)
                    clean_sources.append(
                        {
                            "title": title or url,
                            "url": url,
                            "publisher": publisher,
                        }
                    )

        return {
            "agent": "researcher",
            "status": "completed" if (summary or findings) else "incomplete",
            "task": task,
            "summary": str(summary or "").strip(),
            "findings": findings,
            "sources": clean_sources,
            "limitations": limitations,
            "follow_up_questions": follow_up_questions,
        }

    def _collect_web_evidence(
        self,
        task: str,
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Search and fetch pages, returning evidence and limitations."""
        if self.search_service is None:
            logger.info("No search service configured | Task: %s", task)
            return {
                "attempted": False,
                "result": None,
                "limitations": [],
            }

        context = context or {}
        query = str(context.get("search_query") or task).strip()

        logger.info("Starting web evidence collection | Query: %s", query)

        try:
            result = self.search_service.search_and_fetch(query)
            if not isinstance(result, dict):
                raise TypeError("Search service must return a dictionary.")

            limitations = self._as_list(result.get("limitations"))

            if result.get("status") == "error":
                logger.error(
                    "Web search returned an error | Error: %s",
                    result.get("error", "No error details"),
                )
                limitations.append(
                    "Web search failed; external web verification was unavailable."
                )

            sources = result.get("sources") or []
            if not isinstance(sources, list):
                sources = []

            if not sources:
                logger.warning("No usable web sources returned | Query: %s", query)
                limitations.append(
                    "No external web sources were returned for this query."
                )

            counts = self._get_source_counts(result)

            logger.info(
                "Web evidence collection finished | "
                "Status: %s | Results: %s | Fetched: %s | "
                "RSS only: %s | Failed: %s",
                result.get("status"),
                counts["result_count"],
                counts["fetched_count"],
                counts["rss_only_count"],
                counts["failed_fetch_count"],
            )

            if counts["rss_only_count"] > 0:
                limitations.append(
                    f'{counts["rss_only_count"]} search results '
                    "contain RSS metadata only. Their full article "
                    "content was not retrieved."
                )

            if counts["result_count"] > 0 and counts["fetched_count"] == 0:
                limitations.append(
                    "No full article pages were successfully fetched. "
                    "Research findings must remain limited to available "
                    "search metadata and snippets."
                )

            if counts["fetched_count"] > 0:
                limitations.append(
                    "Fetched page content has not been independently "
                    "verified claim by claim."
                )

            result["rss_only_count"] = counts["rss_only_count"]
            result["failed_fetch_count"] = counts["failed_fetch_count"]

            return {
                "attempted": True,
                "result": result,
                "limitations": _dedupe_strings(limitations),
            }

        except Exception as exc:
            logger.exception("Web evidence collection failed | Query: %s", query)
            return {
                "attempted": True,
                "result": {
                    "status": "error",
                    "query": query,
                    "sources": [],
                    "result_count": 0,
                    "fetched_count": 0,
                    "rss_only_count": 0,
                    "failed_fetch_count": 0,
                    "error": f"{type(exc).__name__}: {exc}",
                },
                "limitations": [
                    "Web search or page fetching could not be completed.",
                    f"Search service error: {type(exc).__name__}: {exc}",
                ],
            }

    @staticmethod
    def _prepare_evidence_for_prompt(
        search_result: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Prepare compact, explicitly unverified evidence for the model."""
        if not isinstance(search_result, dict):
            return {
                "status": "not_available",
                "sources": [],
            }

        compact_sources = []
        sources = search_result.get("sources") or []
        if not isinstance(sources, list):
            sources = []

        for source in sources:
            if not isinstance(source, dict):
                continue

            content = str(source.get("content") or "")
            snippet = str(source.get("snippet") or "")
            fetch_status = source.get("fetch_status", "unknown")

            if fetch_status == "fetched" and content.strip():
                evidence_type = "full_page"
            elif fetch_status == "rss_only":
                evidence_type = "rss_metadata_only"
            else:
                evidence_type = "search_result"

            compact_sources.append(
                {
                    "title": str(source.get("title") or ""),
                    "url": str(source.get("url") or ""),
                    "publisher": str(source.get("publisher") or ""),
                    "published_at": source.get("published_at"),
                    "source_priority": source.get("source_priority"),
                    "snippet": snippet[:600],
                    "content": content[:2200],
                    "search_status": source.get("search_status", "unknown"),
                    "fetch_status": fetch_status,
                    "http_status": source.get("http_status"),
                    "evidence_type": evidence_type,
                    "content_available": bool(content.strip()),
                    "verified": False,
                }
            )

            if len(compact_sources) >= 3:
                break

        counts = ResearcherAgent._get_source_counts(search_result)

        return {
            "status": search_result.get("status", "unknown"),
            "query": search_result.get("query", ""),
            "result_count": counts["result_count"],
            "fetched_count": counts["fetched_count"],
            "rss_only_count": counts["rss_only_count"],
            "failed_fetch_count": counts["failed_fetch_count"],
            "sources": compact_sources,
            "notice": (
                "Search results, RSS metadata, and fetched page contents "
                "are research evidence, not independently verified facts. "
                "RSS-only results contain metadata and snippets, not "
                "the full article."
            ),
        }

    @staticmethod
    def _public_sources(
        search_result: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Return source metadata without including full page contents."""
        if not isinstance(search_result, dict):
            return []

        public_sources = []
        sources = search_result.get("sources") or []
        if not isinstance(sources, list):
            return []

        for source in sources:
            if not isinstance(source, dict):
                continue

            public_source = {
                key: value
                for key, value in source.items()
                if key != "content"
            }
            public_source["verified"] = False

            if source.get("fetch_status") == "rss_only":
                public_source["evidence_type"] = "rss_metadata_only"
            elif source.get("fetch_status") == "fetched" and source.get("content"):
                public_source["evidence_type"] = "full_page"
            else:
                public_source["evidence_type"] = "search_result"

            public_sources.append(public_source)

        return public_sources

    def run(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run research using web evidence when configured."""
        task = str(task).strip()
        if not task:
            raise ValueError("Research task must not be empty.")

        logger.info("Research task started | Task: %s", task)

        if self.model is None:
            logger.error("Research model is not configured | Task: %s", task)
            return {
                "agent": "researcher",
                "status": "not_configured",
                "task": task,
                "summary": "",
                "findings": [],
                "sources": [],
                "limitations": [
                    "No model callable is connected. "
                    "The research task was not executed."
                ],
                "follow_up_questions": [],
                "research_plan": [
                    "Clarify the research objective and scope.",
                    "Collect information from reliable sources.",
                    "Cross-check important claims against the sources.",
                    "Summarise findings and record remaining limitations.",
                ],
                "requires_model": True,
            }

        web_research = self._collect_web_evidence(task, context)
        model_context = dict(context or {})

        if web_research["attempted"]:
            model_context["web_research"] = self._prepare_evidence_for_prompt(
                web_research["result"]
            )
        else:
            model_context["web_research"] = {
                "status": "not_configured",
                "result_count": 0,
                "fetched_count": 0,
                "rss_only_count": 0,
                "failed_fetch_count": 0,
                "sources": [],
            }

        prompt = self.build_prompt(task, model_context)

        try:
            logger.info("Sending research prompt to LLM")
            response = self.model(prompt)
            logger.info("LLM response received")

            result = self._normalise_response(response, task)
            result["requires_model"] = False

            if web_research["attempted"]:
                search_result = web_research["result"]
                counts = self._get_source_counts(search_result)
                result["sources"] = self._public_sources(search_result)

                if counts["fetched_count"] > 0:
                    evidence_quality = "full_pages_available"
                elif counts["rss_only_count"] > 0:
                    evidence_quality = "rss_metadata_only"
                elif counts["result_count"] > 0:
                    evidence_quality = "snippets_only"
                else:
                    evidence_quality = "no_web_sources"

                result["web_search"] = {
                    "status": search_result.get("status", "unknown"),
                    "query": search_result.get("query", ""),
                    "result_count": counts["result_count"],
                    "fetched_count": counts["fetched_count"],
                    "rss_only_count": counts["rss_only_count"],
                    "failed_fetch_count": counts["failed_fetch_count"],
                    "evidence_quality": evidence_quality,
                }

                result["limitations"] = _dedupe_strings(
                    result["limitations"] + web_research["limitations"]
                )
            else:
                result["sources"] = []
                result["web_search"] = {
                    "status": "not_configured",
                    "query": str((context or {}).get("search_query") or task).strip(),
                    "result_count": 0,
                    "fetched_count": 0,
                    "rss_only_count": 0,
                    "failed_fetch_count": 0,
                    "evidence_quality": "no_search_service",
                }

            logger.info(
                "Research task finished | Status: %s | Findings: %s",
                result.get("status"),
                len(result.get("findings", [])),
            )

            return result

        except Exception as exc:
            logger.exception("Research model execution failed")
            limitations = ["Research execution failed."]
            if web_research["attempted"]:
                limitations.extend(web_research["limitations"])

            return {
                "agent": "researcher",
                "status": "error",
                "task": task,
                "summary": "",
                "findings": [],
                "sources": (
                    self._public_sources(web_research["result"])
                    if web_research["attempted"]
                    else []
                ),
                "limitations": _dedupe_strings(limitations),
                "follow_up_questions": [],
                "error": f"{type(exc).__name__}: {exc}",
                "requires_model": True,
            }

    research = run
    __call__ = run