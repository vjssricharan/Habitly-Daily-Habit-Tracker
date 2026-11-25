"""
tests/test_storage.py
---------------------
Unit tests for storage/json_manager.py (JSONManager).
Tests file I/O safety, atomic writes, in-memory caching, corruption recovery,
schema defaults, and export functionality using isolated temporary directories.
"""

import json
import tempfile
import unittest
from pathlib import Path
from storage.json_manager import JSONManager, DEFAULT_SETTINGS, DEFAULT_HABITS, DEFAULT_HISTORY


class TestJSONManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.mgr = JSONManager(data_dir=self.data_dir)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_files_created_on_missing_load(self):
        """Loading missing files returns defaults and writes default files to disk."""
        habits = self.mgr.load_habits()
        self.assertEqual(habits, [])
        self.assertTrue((self.data_dir / "habits.json").exists())

        history = self.mgr.load_history()
        self.assertEqual(history, {})
        self.assertTrue((self.data_dir / "history.json").exists())

        settings = self.mgr.load_settings()
        self.assertEqual(settings.get("user_name"), "Student")
        self.assertEqual(settings.get("theme"), "light")
        self.assertEqual(settings.get("accent_key"), "Emerald")
        self.assertTrue((self.data_dir / "settings.json").exists())

    def test_save_and_load_habits(self):
        """Habits saved are persisted and returned accurately."""
        sample_habits = [
            {"id": "h1", "name": "Morning Walk", "category": "Health & Fitness", "is_active": True}
        ]
        self.mgr.save_habits(sample_habits)

        # Direct read from another manager instance pointing to the same folder
        mgr2 = JSONManager(data_dir=self.data_dir)
        loaded = mgr2.load_habits()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["name"], "Morning Walk")

    def test_in_memory_cache_and_invalidation(self):
        """In-memory cache prevents disk reads and is updated on write."""
        self.mgr.save_habits([{"id": "h1", "name": "Read"}])
        first_read = self.mgr.load_habits()
        self.assertEqual(first_read[0]["name"], "Read")

        # Mutate the file externally on disk
        habits_file = self.data_dir / "habits.json"
        habits_file.write_text(json.dumps({"habits": [{"id": "h1", "name": "External"}]}), encoding="utf-8")

        # Cached read should still return "Read"
        cached_read = self.mgr.load_habits()
        self.assertEqual(cached_read[0]["name"], "Read")

        # After clearing cache, it should reload from disk
        self.mgr.clear_cache()
        reloaded = self.mgr.load_habits()
        self.assertEqual(reloaded[0]["name"], "External")

    def test_corruption_recovery_and_storm_prevention(self):
        """Corrupted JSON files are backed up to .corrupt_*.json and fresh default data is written."""
        habits_file = self.data_dir / "habits.json"
        habits_file.write_text("{ malformed json !!! not valid", encoding="utf-8")

        # Load should not crash; it should restore default
        habits = self.mgr.load_habits()
        self.assertEqual(habits, [])

        # Corrupt file must have been moved
        corrupt_files = list(self.data_dir.glob("*.corrupt_*.json"))
        self.assertEqual(len(corrupt_files), 1)

        # Fresh file on disk must now be valid JSON
        re_read = json.loads(habits_file.read_text(encoding="utf-8"))
        self.assertEqual(re_read, {"habits": []})

        # Subsequent loads do NOT create additional corrupt backup files
        self.mgr.clear_cache()
        self.mgr.load_habits()
        corrupt_files_after = list(self.data_dir.glob("*.corrupt_*.json"))
        self.assertEqual(len(corrupt_files_after), 1)

    def test_utf8_bom_handling(self):
        """Files written with UTF-8 BOM (e.g. from Windows Notepad) are read without errors."""
        settings_file = self.data_dir / "settings.json"
        bom_content = "\ufeff" + json.dumps({"user_name": "BOM User", "theme": "dark"})
        settings_file.write_text(bom_content, encoding="utf-8")

        settings = self.mgr.load_settings()
        self.assertEqual(settings["user_name"], "BOM User")
        self.assertEqual(settings["theme"], "dark")

    def test_mark_habit_complete_toggle(self):
        """mark_habit_complete updates history and timestamp."""
        self.mgr.mark_habit_complete("h1", "2026-11-12", True)
        day = self.mgr.get_day_record("2026-11-12")
        self.assertTrue(day["h1"]["completed"])
        self.assertIsNotNone(day["h1"]["completed_at"])

        # Toggle back to False
        self.mgr.mark_habit_complete("h1", "2026-11-12", False)
        day_uncompleted = self.mgr.get_day_record("2026-11-12")
        self.assertFalse(day_uncompleted["h1"]["completed"])
        self.assertIsNone(day_uncompleted["h1"]["completed_at"])

    def test_ensure_day_initialized(self):
        """ensure_day_initialized populates missing habits with completed=False."""
        self.mgr.ensure_day_initialized("2026-11-12", ["h1", "h2"])
        day = self.mgr.get_day_record("2026-11-12")
        self.assertIn("h1", day)
        self.assertIn("h2", day)
        self.assertFalse(day["h1"]["completed"])
        self.assertFalse(day["h2"]["completed"])

        # Calling again does not overwrite existing completions
        self.mgr.mark_habit_complete("h1", "2026-11-12", True)
        self.mgr.ensure_day_initialized("2026-11-12", ["h1", "h2"])
        day_after = self.mgr.get_day_record("2026-11-12")
        self.assertTrue(day_after["h1"]["completed"])

    def test_settings_get_set(self):
        """get_setting and set_setting work correctly."""
        self.mgr.set_setting("accent_key", "Ocean Teal")
        self.assertEqual(self.mgr.get_setting("accent_key"), "Ocean Teal")
        self.assertEqual(self.mgr.get_setting("non_existent", default="Fallback"), "Fallback")

    def test_reset_database(self):
        """reset_database restores habits, history, and settings to clean initial state."""
        self.mgr.save_habits([{"id": "h1", "name": "Test"}])
        self.mgr.save_history({"2026-11-12": {"h1": {"completed": True}}})
        self.mgr.set_setting("user_name", "Custom User")

        self.mgr.reset_database()

        self.assertEqual(self.mgr.load_habits(), [])
        self.assertEqual(self.mgr.load_history(), {})
        settings = self.mgr.load_settings()
        self.assertEqual(settings["user_name"], "Student")
        self.assertEqual(settings["theme"], "light")
        self.assertEqual(settings["accent_key"], "Emerald")
        self.assertTrue(settings["first_run"])

    def test_export_data(self):
        """export_data copies all 3 files into the target folder."""
        self.mgr.save_habits([{"id": "h1", "name": "Exported"}])
        self.mgr.save_history({"2026-11-12": {"h1": {"completed": True}}})
        self.mgr.set_setting("user_name", "Exporter")

        with tempfile.TemporaryDirectory() as export_dir:
            success = self.mgr.export_data(export_dir)
            self.assertTrue(success)
            dest = Path(export_dir)
            self.assertTrue((dest / "habits.json").exists())
            self.assertTrue((dest / "history.json").exists())
            self.assertTrue((dest / "settings.json").exists())

            # Check exported contents
            exported_habits = json.loads((dest / "habits.json").read_text(encoding="utf-8"))
            self.assertEqual(exported_habits["habits"][0]["name"], "Exported")

    def test_corrupted_or_null_entries_handled_safely(self):
        """Non-dict items in habits or null day records in history do not cause crashes."""
        # Non-dict items in habits
        habits_file = self.data_dir / "habits.json"
        habits_file.write_text(json.dumps({"habits": ["bad_string", 42, None, {"id": "h1", "name": "Valid"}]}), encoding="utf-8")
        self.mgr.clear_cache()
        habits = self.mgr.load_habits()
        self.assertEqual(len(habits), 1)
        self.assertEqual(habits[0]["id"], "h1")

        # Null day in history
        history_file = self.data_dir / "history.json"
        history_file.write_text(json.dumps({"2026-11-12": None, "2026-11-13": {"h1": None}}), encoding="utf-8")
        self.mgr.clear_cache()
        # mark_habit_complete and get_day_record must not raise AttributeError
        self.assertEqual(self.mgr.get_day_record("2026-11-12"), {})
        self.mgr.mark_habit_complete("h1", "2026-11-12", True)
        self.assertTrue(self.mgr.get_day_record("2026-11-12")["h1"]["completed"])


if __name__ == "__main__":
    unittest.main()
