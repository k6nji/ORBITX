
"""
Manager Agent for ORBTIX.

Responsible for:
- Receiving and validating user tasks.
- Understanding the task objective.
- Creating an execution plan.
- Assigning tasks to specialized agents.
- Defining the execution order.
- Returning a structured plan to the Orchestrator.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class ManagerAgent:
    """Organize research tasks and 

coordinate agent assignments."""

    AGENTS = {
        "researcher": "Collect information and produce research findings.",
        "reviewer": "Evaluate research quality and identify weaknesses.",
        "analyst": "Analyze findings and generate conclusions and recommendations.",
    }

    def __init__(self) -> None:
        self.name = "manager"

    @staticmethod
    def _validate_task(task: str) -> str:
        """Validate and normalize the user's task."""

        if not isinstance(task, str):

            raise TypeError("Task must be a string.")

        task = task.strip()

        if not task:
            raise ValueError("Task must not be empty.")

        return task

    @staticmethod
    def _validate_context(
        context: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Validate additional task context."""

        if context is None:
            return {}

        if not isinstance(context, dict):

            raise TypeError("Context must be a dictionary.")

        return context

    def _create_plan(
        self,
        task: str,
        context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Create an ordered execution plan."""

        return [
            {
                "step": 1,
                "agent": "researcher",
                "objective": self.AGENTS["researcher"],
                "input": {
                    "task": task,
                    "context": context

                },
                "expected_output": "Structured research findings and sources."
            },
            {
                "step": 2,
                "agent": "reviewer",
                "objective": self.AGENTS["reviewer"],
                "input": "Researcher output",
                "expected_output": "Quality score, issues, and suggestions."
            },
            {
                "step": 3,
                "agent": "analyst",
                "objective": self.AGENTS["analyst"],
                "input": "Researcher output and Reviewer feedback",
                "expected_output": "Final analysis and recommendations."

            }
        ]

    def run(
        self,
        task: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Receive a task and return a structured execution plan.

        Note:
        This method creates the plan only.
        The Orchestrator is responsible for executing the agents.
        """

        task = self._validate_task(task)
        context = self._validate_context(context)


        plan = self._create_plan(task, context)

        return {
            "agent": self.name,
            "status": "planned",
            "task": task,
            "objective": "Complete the user's task through coordinated AI agents.",
            "execution_order": [
                step["agent"] for step in plan
            ],
            "plan": plan,
            "assigned_agents": list(self.AGENTS.keys()),
            "total_steps": len(plan),
            "context": context
        }

    plan_task = run
    __call__ = run
