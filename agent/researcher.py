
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

Research the user's task carefully and return evidence-based findings.

When web research evidence is provided:
- Base factual findings on the supplied search results and fetched page content.
- Prefer reliable and primary sources when the available evidence allows it.
- Cite only sources included in the supplied web research evidence.
- Do not invent facts, statistics, quotations, URLs, or sources.
- A search result is not proof that its claims are correct.
- A fetched page is not independent verification of every claim on that page.
- Clearly distinguish evidence, assumptions, and unknowns.
- If the available evidence is insufficient, explain this in limitations.

Return ONLY valid JSON with this schema:
{
  "summary": "concise answer",
  "findings": ["specific finding"],
  "sources": [
    {
      "title": "source title",
      "url": "https://...",
      "publisher": "..."
    }
  ],
  "limitations": ["what could not be verified"],
  "follow_up_questions": ["useful unresolved question"]
}

If you cannot support a claim using the available evidence, say so in
limitations instead of guessing.
"""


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
            "Return the requested JSON object. Do not claim that sources were"
            " checked unless you actually checked them."
        )

    @staticmethod
    def _as_list(value: Any) -> List[Any]:
        if value is None:
            return []
        if isinstance(value, list):
            return value
        return [value]

    def _normalise_response(
        self,
        response: Any,
        task: str,
    ) -> Dict[str, Any]:
        if isinstance(response, str):
            text = response.strip()
            try:
                response = json.loads(text)
            except json.JSONDecodeError:
                response = {
                    "summary": text,
                    "findings": [text] if text else [],
                }

        if not isinstance(response, dict):
            response = {
                "summary": str(response),
                "findings": [],
            }

        summary = response.get("summary", response.get("answer", ""))

        return {
            "agent": "researcher",
            "status": (
                "completed"
                if (summary or response.get("findings"))
                else "incomplete"
            ),
            "task": task,
            "summary": str(summary or "").strip(),
            "findings": self._as_list(response.get("findings")),
            "sources": self._as_list(response.get("sources")),
            "limitations": self._as_list(response.get("limitations")),
            "follow_up_questions": self._as_list(
                response.get("follow_up_questions")
            ),
        }

    def _collect_web_evidence(
        self,
        task: str,
        context: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Search and fetch pages, returning evidence and any limitations."""

        if self.search_service is None:
            logger.warning(
                "No search service configured | Task: %s",
                task,
            )

            return {
                "attempted": False,
                "result": None,
                "limitations": [],
            }

        context = context or {}
        query = str(context.get("search_query") or task).strip()

        logger.info(
            "Starting web evidence collection | Query: %s",
            query,
        )

        try:
            result = self.search_service.search_and_fetch(query)

            if not isinstance(result, dict):
                raise TypeError(
                    "Search service must return a dictionary."
                )

            limitations = self._as_list(result.get("limitations"))

            if result.get("status") == "error":
                logger.error(
                    "Web search returned an error | Error: %s",
                    result.get("error", "No error details"),
                )

                limitations.append(
                    "Web search failed. No web evidence was available."
                )

            elif not result.get("sources"):
                logger.warning(
                    "No usable web sources returned | Query: %s",
                    query,
                )

                limitations.append(
                    "No usable web sources were found for this query."
                )

            fetched_count = result.get("fetched_count", 0)
            result_count = result.get("result_count", 0)

            logger.info(
                "Web evidence collection finished | "
                "Status: %s | Results: %s | Fetched: %s",
                result.get("status"),
                result_count,
                fetched_count,
            )

            limitations.append(
                "Fetched page content has not been independently "
                "verified claim by claim."
            )

            return {
                "attempted": True,
                "result": result,
                "limitations": limitations,
            }

        except Exception as exc:
            logger.exception(
                "Web evidence collection failed | Query: %s",
                query,
            )

            return {
                "attempted": True,
                "result": {
                    "status": "error",
                    "query": query,
                    "sources": [],
                    "result_count": 0,
                    "fetched_count": 0,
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

        for source in search_result.get("sources", []):
            if not isinstance(source, dict):
                continue

            content = str(source.get("content") or "")
            snippet = str(source.get("snippet") or "")

            compact_sources.append({
                "title": str(source.get("title") or ""),
                "url": str(source.get("url") or ""),
                "publisher": str(source.get("publisher") or ""),
                "snippet": snippet[:500],
                "content": content[:1800],
                "search_status": source.get("search_status", "unknown"),
                "fetch_status": source.get("fetch_status", "unknown"),
                "http_status": source.get("http_status"),
                "verified": False,
            })

            if len(compact_sources) >= 3:
                break

        return {
            "status": search_result.get("status", "unknown"),
            "query": search_result.get("query", ""),
            "result_count": search_result.get("result_count", 0),
            "fetched_count": search_result.get("fetched_count", 0),
            "sources": compact_sources,
            "notice": (
                "Search results and fetched page contents are research "
                "evidence, not independently verified facts."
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

        for source in search_result.get("sources", []):
            if not isinstance(source, dict):
                continue

            public_source = {
                key: value
                for key, value in source.items()
                if key != "content"
            }
            public_source["verified"] = False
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
            logger.error(
                "Research model is not configured | Task: %s",
                task,
            )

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
            model_context["web_research"] = (
                self._prepare_evidence_for_prompt(
                    web_research["result"]
                )
            )

        prompt = self.build_prompt(task, model_context)

        try:
            logger.info("Sending research prompt to LLM")

            response = self.model(prompt)

            logger.info("LLM response received")

            result = self._normalise_response(response, task)
            result["requires_model"] = False

            if web_research["attempted"]:
                result["sources"] = self._public_sources(
                    web_research["result"]
                )

                result["web_search"] = {
                    "status": web_research["result"].get(
                        "status", "unknown"
                    ),
                    "query": web_research["result"].get("query", ""),
                    "result_count": web_research["result"].get(
                        "result_count", 0
                    ),
                    "fetched_count": web_research["result"].get(
                        "fetched_count", 0
                    ),
                }

                result["limitations"].extend(
                    web_research["limitations"]
                )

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
                "limitations": limitations,
                "follow_up_questions": [],
                "error": f"{type(exc).__name__}: {exc}",
                "requires_model": True,
            }

    research = run
    __call__ = run
