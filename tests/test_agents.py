"""Unit tests for ORBITX Researcher, Reviewer, and Analyst agents.

Run from the ORBITX project root:
    python -m unittest discover -s tests -v
"""

import unittest

from agent.analyst import AnalystAgent
from agent.researcher import ResearcherAgent
from agent.reviewer import ReviewerAgent


def _dict_model(prompt: str):
    return {
        "summary": "A concise comparison.",
        "findings": ["System A supports feature X."],
        "sources": [
            {
                "title": "Docs",
                "url": "https://example.com/docs",
            }
        ],
    }


def _json_string_model(prompt: str) -> str:
    return '{"summary":"Done","findings":["Finding 1"],"sources":[]}'


def _failing_model(prompt: str):
    raise RuntimeError("model unavailable")


class TestResearcherAgent(unittest.TestCase):

    def test_empty_task_is_rejected(self):
        with self.assertRaises(ValueError):
            ResearcherAgent().run("   ")

    def test_without_model_does_not_claim_research_was_done(self):
        result = ResearcherAgent().run("Compare two database systems")
        self.assertEqual(result["status"], "not_configured")
        self.assertTrue(result["requires_model"])
        self.assertEqual(result["sources"], [])

    def test_model_dictionary_response_is_normalised(self):
        result = ResearcherAgent(model=_dict_model).run("Compare systems")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["summary"], "A concise comparison.")
        self.assertEqual(result["findings"], ["System A supports feature X."])
        self.assertEqual(result["sources"], [])

    def test_model_json_string_response_is_parsed(self):
        result = ResearcherAgent(model=_json_string_model).run("Research a topic")
        self.assertEqual(result["summary"], "Done")
        self.assertEqual(result["findings"], ["Finding 1"])

    def test_model_failure_is_returned_as_error(self):
        result = ResearcherAgent(model=_failing_model).run("Research a topic")
        self.assertEqual(result["status"], "error")
        self.assertIn("RuntimeError", result["error"])


class TestReviewerAgent(unittest.TestCase):

    def test_complete_research_result_passes(self):
        research = {
            "task": "Explain database indexing",
            "summary": "Indexes can improve lookup performance.",
            "findings": ["Indexes add lookup structures."],
            "sources": [
                {
                    "title": "Database guide",
                    "url": "https://example.com/guide",
                }
            ],
            "limitations": ["Performance depends on workload."],
        }

        result = ReviewerAgent().run(research)
        self.assertTrue(result["approved"])
        self.assertEqual(result["score"], 88)

    def test_missing_sources_are_flagged(self):
        research = {
            "task": "Explain a topic",
            "summary": "A summary.",
            "findings": ["A finding."],
            "sources": [],
            "limitations": [],
        }

        result = ReviewerAgent().run(research)
        self.assertTrue(result["approved"])
        self.assertFalse(result["checks"]["sources_present"])
        self.assertEqual(result["score"], 70)

    def test_invalid_source_url_is_flagged(self):
        research = {
            "task": "Explain a topic",
            "summary": "A summary.",
            "findings": ["A finding."],
            "sources": [
                {
                    "title": "Source",
                    "url": "not-a-url",
                }
            ],
            "limitations": ["One limitation."],
        }

        result = ReviewerAgent().run(research)
        self.assertFalse(result["checks"]["source_urls_usable"])

    def test_non_dictionary_input_returns_error(self):
        result = ReviewerAgent().run("not a dictionary")
        self.assertEqual(result["status"], "error")
        self.assertFalse(result["approved"])

    def test_threshold_validation(self):
        with self.assertRaises(ValueError):
            ReviewerAgent(approval_threshold=101)


class TestAnalystAgent(unittest.TestCase):

    def test_analysis_combines_findings_and_review_feedback(self):
        research = {
            "task": "Assess a sample topic",
            "summary": "The topic has two notable aspects.",
            "findings": [
                "Aspect one",
                "Aspect two",
                "Aspect one",
            ],
            "limitations": ["The sample is limited."],
        }

        review = {
            "score": 80,
            "approved": True,
            "issues": ["The evidence scope is narrow."],
            "suggestions": ["Add another independent source."],
        }

        result = AnalystAgent().run(research, review)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["key_findings"], ["Aspect one", "Aspect two"])
        self.assertIn("The sample is limited.", result["evidence_gaps"])
        self.assertIn("Add another independent source.", result["recommendations"])
        self.assertEqual(result["review_score"], 80)

    def test_missing_research_returns_incomplete_analysis(self):
        result = AnalystAgent().run(
            {
                "task": "A task",
                "summary": "",
                "findings": [],
            }
        )

        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["confidence"], "low")
        self.assertTrue(result["recommendations"])

    def test_underspecified_query_sets_low_confidence(self):
        result = AnalystAgent().run(
            {
                "task": "ا",
                "summary": 'لا يمكن تحديد طلب المستخدم بناءً على النص "ا" وحده.',
                "findings": ["نتيجة أولية من خلاصة RSS."],
                "sources": [
                    {
                        "title": "RSS Item",
                        "url": "https://example.com/rss",
                        "fetch_status": "rss_only",
                    }
                ],
            },
            {
                "approved": False,
                "score": 68,
            },
        )

        self.assertEqual(result["confidence"], "low")
        self.assertIn("غير مكتمل المعالم", result["confidence_basis"])

    def test_gibberish_arabic_input_sets_low_confidence_and_arabic_recommendations(self):
        result = AnalystAgent().run(
            {
                "task": "تاتتلعننعللغ",
                "summary": 'The provided text "تاتتلعننعللغ" does not correspond to recognizable Arabic words.',
                "findings": ["Nonsensical or misspelled Arabic input."],
            },
            {
                "approved": True,
                "score": 80,
            },
        )

        self.assertEqual(result["confidence"], "low")
        self.assertFalse(result["review_approved"])
        self.assertTrue(any("حدّد الموضوع" in rec for rec in result["recommendations"]))

    def test_invalid_input_returns_error(self):
        result = AnalystAgent().run(None)
        self.assertEqual(result["status"], "error")

    def test_evidence_indexes_preserve_original_findings_positions(self):
        research_result = {
            "task": "Python research",
            "summary": "Python is a programming language.",
            "findings": [
                "Python is a programming language.",
                "",
                "Python is a programming language.",
                "Python supports multiple paradigms.",
            ],
        }

        review_result = {
            "approved": True,
            "score": 100,
            "evidence_review": {
                "assessments": [
                    {
                        "finding_index": 0,
                        "status": "potentially_supported",
                        "matched_sources": [],
                    },
                    {
                        "finding_index": 2,
                        "status": "weak_or_unmatched",
                        "matched_sources": [],
                    },
                    {
                        "finding_index": 3,
                        "status": "potentially_supported",
                        "matched_sources": [],
                    },
                ]
            },
        }

        result = AnalystAgent().run(research_result, review_result)

        self.assertEqual(len(result["key_findings"]), 2)

        supported_indexes = [
            item["finding_index"] for item in result["supported_findings"]
        ]
        review_indexes = [
            item["finding_index"] for item in result["findings_needing_evidence"]
        ]

        self.assertEqual(supported_indexes, [0, 3])
        self.assertEqual(review_indexes, [2])
        self.assertEqual(result["findings_not_assessed"], [])
        self.assertTrue(
            any(
                "Finding 3 needs additional evidence" in gap
                for gap in result["evidence_gaps"]
            )
        )


if __name__ == "__main__":
    unittest.main()