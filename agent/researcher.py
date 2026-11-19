"""Researcher agent for ORBITX.

The agent accepts an optional model callable so the project's existing LLM
client can be connected without hard-coding a provider or changing the
repository architecture. The callable receives one prompt and returns text
or a dictionary.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

ModelCallable = Callable[[str], Any]

RESEARCHER_SYSTEM_PROMPT = """You are the Researcher Agent in ORBITX.
Research the user's task carefully and return evidence-based findings.
Do not invent facts, statistics, quotations, or sources. Clearly distinguish
verified information from assumptions and unknowns. Prefer primary and
reliable sources. Return ONLY valid JSON with this schema:
{
  "summary": "concise answer",
  "findings": ["specific finding"],
  "sources": [{"title": "source title", "url": "https://...", "publisher": "..."}],
  "limitations": ["what could not be verified"],
  "follow_up_questions": ["useful unresolved question"]
}
If you cannot verify a claim, say so in limitations instead of guessing.
"""


class ResearcherAgent:
    """Create a structured research result from a task and optional context."""

    def __init__(self, model: Optional[ModelCallable] = None) -> None:
        self.model = model
        self.system_prompt = RESEARCHER_SYSTEM_PROMPT

    def build_prompt(self, task: str, context: Optional[Dict[str, Any]] = None) -> str:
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

    def _normalise_response(self, response: Any, task: str) -> Dict[str, Any]:
        if isinstance(response, str):
            text = response.strip()
            try:
                response = json.loads(text)
            except json.JSONDecodeError:
                response = {"summary": text, "findings": [text] if text else []}
        if not isinstance(response, dict):
            response = {"summary": str(response), "findings": []}

        summary = response.get("summary", response.get("answer", ""))
        return {
            "agent": "researcher",
            "status": "completed" if (summary or response.get("findings")) else "incomplete",
            "task": task,
            "summary": str(summary or "").strip(),
            "findings": self._as_list(response.get("findings")),
            "sources": self._as_list(response.get("sources")),
            "limitations": self._as_list(response.get("limitations")),
            "follow_up_questions": self._as_list(response.get("follow_up_questions")),
        }

    def run(self, task: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run research; without a model, return an honest unexecuted plan."""
        prompt = self.build_prompt(task, context)
        if self.model is None:
            return {
                "agent": "researcher",
                "status": "not_configured",
                "task": task.strip(),
                "summary": "",
                "findings": [],
                "sources": [],
                "limitations": [
                    "No model callable is connected. The research task was not executed."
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
        try:
            response = self.model(prompt)
            result = self._normalise_response(response, task.strip())
            result["requires_model"] = False
            return result
        except Exception as exc:  # Keep failures visible to the orchestrator/tests.
            return {
                "agent": "researcher",
                "status": "error",
                "task": task.strip(),
                "summary": "",
                "findings": [],
                "sources": [],
                "limitations": ["Research execution failed."],
                "follow_up_questions": [],
                "error": f"{type(exc).__name__}: {exc}",
                "requires_model": True,
            }

    # Convenient aliases for callers that use task-oriented naming.
    research = run
    __call__ = run
