"""Unit tests for the ORBITX Orchestrator."""

import unittest
from unittest.mock import Mock

from backend.orchestrator import Orchestrator


class TestOrchestrator(unittest.TestCase):

    def setUp(self):
        self.manager = Mock()
        self.researcher = Mock()
        self.reviewer = Mock()
        self.analyst = Mock()
        self.llm_client = Mock()

        self.manager.run.return_value = {
            "agent": "manager",
            "status": "planned",
            "task": "Research AI",
            "context": {},
            "execution_order": [
                "researcher",
                "reviewer",
                "analyst",
            ],
            "plan": [],
            "assigned_agents": [
                "researcher",
                "reviewer",
                "analyst",
            ],
            "total_steps": 3,
        }

        self.researcher.run.return_value = {
            "status": "completed",
            "task": "Research AI",
            "summary": "Research summary",
            "findings": ["Finding 1"],
            "sources": [
                {
                    "title": "Source",
                    "url": "https://example.com",
                }
            ],
            "limitations": [],
        }

        self.reviewer.run.return_value = {
            "status": "completed",
            "approved": True,
            "score": 100,
            "issues": [],
            "suggestions": [],
        }

        self.analyst.run.return_value = {
            "status": "completed",
            "executive_summary": "Final executive summary",
            "key_findings": ["Finding 1"],
            "recommendations": ["Recommendation 1"],
            "evidence_gaps": [],
            "confidence": "high",
        }

        self.orchestrator = Orchestrator(
            manager=self.manager,
            researcher=self.researcher,
            reviewer=self.reviewer,
            analyst=self.analyst,
            llm_client=self.llm_client,
        )

    def test_successful_workflow(self):
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["project"], "ORBITX")

    def test_manager_receives_task_and_context(self):
        context = {"language": "Arabic"}
        self.orchestrator.run("Research AI", context)
        self.manager.run.assert_called_once_with("Research AI", context)

    def test_researcher_receives_manager_output(self):
        self.orchestrator.run("Research AI")
        self.researcher.run.assert_called_once_with(
            task="Research AI",
            context={"language": "en"},
        )

    def test_reviewer_receives_research_result(self):
        self.orchestrator.run("Research AI")
        self.reviewer.run.assert_called_once_with(
            self.researcher.run.return_value
        )

    def test_analyst_receives_research_and_review(self):
        self.orchestrator.run("Research AI")
        self.analyst.run.assert_called_once_with(
            self.researcher.run.return_value,
            self.reviewer.run.return_value,
        )

    def test_manager_validation_error(self):
        self.manager.run.side_effect = ValueError("Invalid task")
        result = self.orchestrator.run("")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "manager")

    def test_researcher_exception(self):
        self.researcher.run.side_effect = RuntimeError("Research failed")
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "researcher")
        self.assertIn("Research failed", result["error"])

    def test_researcher_must_return_dictionary(self):
        self.researcher.run.return_value = "invalid"
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "researcher")

    def test_reviewer_exception(self):
        self.reviewer.run.side_effect = RuntimeError("Review failed")
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "reviewer")

    def test_reviewer_must_return_dictionary(self):
        self.reviewer.run.return_value = "invalid"
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "reviewer")

    def test_analyst_exception(self):
        self.analyst.run.side_effect = RuntimeError("Analysis failed")
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "analyst")

    def test_analyst_must_return_dictionary(self):
        self.analyst.run.return_value = "invalid"
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["stage"], "analyst")

    def test_incomplete_research_sets_incomplete_status(self):
        self.researcher.run.return_value = {
            **self.researcher.run.return_value,
            "status": "not_configured",
        }
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "incomplete")

    def test_incomplete_analysis_sets_incomplete_status(self):
        self.analyst.run.return_value = {
            **self.analyst.run.return_value,
            "status": "incomplete",
        }
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "incomplete")

    def test_unapproved_review_needs_attention(self):
        self.reviewer.run.return_value = {
            **self.reviewer.run.return_value,
            "approved": False,
            "score": 30,
        }
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "needs_attention")

    def test_evidence_gaps_set_needs_evidence_review(self):
        self.reviewer.run.return_value = {
            **self.reviewer.run.return_value,
            "approved": True,
            "evidence_review": {
                "assessments": [
                    {
                        "finding_index": 0,
                        "status": "weak_or_unmatched",
                    }
                ]
            },
        }
        result = self.orchestrator.run("Research AI")
        self.assertEqual(result["status"], "needs_evidence_review")
        self.assertEqual(
            result["evidence_review_status"],
            "needs_evidence_review",
        )

    def test_final_report_contains_analysis_fields(self):
        result = self.orchestrator.run("Research AI")
        report = result["final_report"]

        self.assertEqual(report["key_findings"], ["Finding 1"])
        self.assertEqual(report["recommendations"], ["Recommendation 1"])
        self.assertEqual(report["confidence"], "high")
        self.assertEqual(report["review_score"], 100)
        self.assertTrue(report["approved"])

    def test_final_report_contains_executive_summary(self):
        result = self.orchestrator.run("Research AI")
        self.assertEqual(
            result["final_report"]["summary"],
            "Final executive summary",
        )

    def test_call_alias(self):
        result = self.orchestrator("Research AI")
        self.assertEqual(result["status"], "completed")


if __name__ == "__main__":
    unittest.main()