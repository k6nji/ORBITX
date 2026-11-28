"""Unit tests for the ORBITX ManagerAgent."""

import unittest

from agent.manager import ManagerAgent


class TestManagerAgent(unittest.TestCase):

    def setUp(self):
        self.manager = ManagerAgent()

    def test_manager_name(self):
        self.assertEqual(self.manager.name, "manager")

    def test_run_returns_planned_status(self):
        result = self.manager.run("Research AI")
        self.assertEqual(result["status"], "planned")

    def test_run_returns_correct_task(self):
        result = self.manager.run("Research AI")
        self.assertEqual(result["task"], "Research AI")

    def test_run_strips_task_whitespace(self):
        result = self.manager.run("  Research AI  ")
        self.assertEqual(result["task"], "Research AI")

    def test_empty_task_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.manager.run("")

    def test_whitespace_task_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.manager.run("   ")

    def test_non_string_task_raises_type_error(self):
        with self.assertRaises(TypeError):
            self.manager.run(123)

    def test_none_context_becomes_empty_dictionary(self):
        result = self.manager.run("Research AI")
        self.assertEqual(result["context"], {})

    def test_context_is_preserved_and_isolated(self):
        context = {"language": "Arabic", "level": "advanced"}
        result = self.manager.run("Research AI", context)
        self.assertEqual(result["context"], context)

        context["language"] = "English"
        self.assertEqual(result["context"]["language"], "Arabic")

    def test_invalid_context_raises_type_error(self):
        with self.assertRaises(TypeError):
            self.manager.run("Research AI", "invalid context")

    def test_execution_order(self):
        result = self.manager.run("Research AI")
        expected = ["researcher", "reviewer", "analyst"]
        self.assertEqual(result["execution_order"], expected)

    def test_plan_has_three_steps(self):
        result = self.manager.run("Research AI")
        self.assertEqual(len(result["plan"]), 3)
        self.assertEqual(result["total_steps"], 3)

    def test_plan_step_numbers(self):
        result = self.manager.run("Research AI")
        steps = [step["step"] for step in result["plan"]]
        self.assertEqual(steps, [1, 2, 3])

    def test_plan_contains_required_fields(self):
        result = self.manager.run("Research AI")
        required_fields = {
            "step",
            "agent",
            "objective",
            "input",
            "expected_output",
        }

        for step in result["plan"]:
            self.assertTrue(required_fields.issubset(step.keys()))

    def test_assigned_agents(self):
        result = self.manager.run("Research AI")
        expected = ["researcher", "reviewer", "analyst"]
        self.assertEqual(result["assigned_agents"], expected)

    def test_plan_task_alias(self):
        result = self.manager.plan_task("Research AI")
        self.assertEqual(result["status"], "planned")

    def test_call_alias(self):
        result = self.manager("Research AI")
        self.assertEqual(result["status"], "planned")

    def test_researcher_receives_task_and_context(self):
        context = {"language": "Arabic"}
        result = self.manager.run("Research AI", context)
        researcher_step = result["plan"][0]

        self.assertEqual(researcher_step["input"]["task"], "Research AI")
        self.assertEqual(researcher_step["input"]["context"], context)


if __name__ == "__main__":
    unittest.main()