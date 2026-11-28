"""Unit tests for the ORBTIX Database."""

from pathlib import Path
import tempfile
import unittest

from backend.database import Database


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_orbitx.db"
        self.db = Database(str(self.db_path))

    def tearDown(self):
        self.db = None
        self.temp_dir.cleanup()

    def test_database_is_initialized(self):
        self.assertTrue(self.db_path.exists())

    def test_save_and_retrieve_run(self):
        sample = {
            "task": "Test database storage",
            "status": "completed",
            "final_report": {
                "summary": "Database works.",
            },
        }

        run_id = self.db.save_run(sample)
        saved = self.db.get_run(run_id)

        self.assertIsNotNone(saved)
        self.assertEqual(saved["task"], sample["task"])
        self.assertEqual(saved["status"], sample["status"])
        self.assertEqual(saved["result"], sample)

    def test_unicode_data_is_preserved(self):
        sample = {
            "task": "اختبار قاعدة البيانات",
            "status": "completed",
            "message": "تم حفظ البيانات بنجاح",
        }

        run_id = self.db.save_run(sample)
        saved = self.db.get_run(run_id)

        self.assertEqual(saved["result"], sample)

    def test_save_non_dictionary_raises_type_error(self):
        with self.assertRaises(TypeError):
            self.db.save_run("invalid result")

    def test_save_without_valid_task_raises_value_error(self):
        invalid_results = [
            {},
            {"task": ""},
            {"task": "   "},
        ]

        for result in invalid_results:
            with self.subTest(result=result):
                with self.assertRaises(ValueError):
                    self.db.save_run(result)

    def test_non_string_status_raises_value_error(self):
        sample = {
            "task": "Test task",
            "status": 123,
        }

        with self.assertRaises(ValueError):
            self.db.save_run(sample)

    def test_missing_run_returns_none(self):
        result = self.db.get_run(9999)
        self.assertIsNone(result)

    def test_invalid_run_id_raises_value_error(self):
        for bad_id in [0, -1, True]:
            with self.subTest(run_id=bad_id):
                with self.assertRaises(ValueError):
                    self.db.get_run(bad_id)

    def test_get_recent_runs_returns_newest_first(self):
        first = {"task": "First task", "status": "completed"}
        second = {"task": "Second task", "status": "completed"}
        third = {"task": "Third task", "status": "incomplete"}

        self.db.save_run(first)
        self.db.save_run(second)
        self.db.save_run(third)

        recent = self.db.get_recent_runs(limit=2)

        self.assertEqual(len(recent), 2)
        self.assertEqual(recent[0]["task"], "Third task")
        self.assertEqual(recent[1]["task"], "Second task")

    def test_invalid_limit_raises_value_error(self):
        invalid_limits = [0, -1, 1.5, True]

        for limit in invalid_limits:
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    self.db.get_recent_runs(limit=limit)

    def test_delete_existing_run(self):
        sample = {"task": "Task to delete", "status": "completed"}

        run_id = self.db.save_run(sample)

        self.assertTrue(self.db.delete_run(run_id))
        self.assertIsNone(self.db.get_run(run_id))

    def test_delete_non_existing_run_returns_false(self):
        self.assertFalse(self.db.delete_run(9999))


if __name__ == "__main__":
    unittest.main()