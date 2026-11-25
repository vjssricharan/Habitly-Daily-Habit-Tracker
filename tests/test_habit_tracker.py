"""
tests/test_habit_tracker.py
---------------------------
Unit tests for core/habit_tracker.py (HabitTracker).
Covers CRUD lifecycle, input validation, whitespace trimming,
schedule day filtering, retrospective created_date filtering,
reminder time normalization, and streak updates.
"""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from storage.json_manager import JSONManager
from core.habit_tracker import HabitTracker, normalize_reminder_time, WEEKDAYS


class TestHabitTracker(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.db = JSONManager(data_dir=self.data_dir)
        self.ht = HabitTracker(self.db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_normalize_reminder_time(self):
        """normalize_reminder_time strictly formats to HH:MM."""
        self.assertEqual(normalize_reminder_time("7:30"), "07:30")
        self.assertEqual(normalize_reminder_time("07:30"), "07:30")
        self.assertEqual(normalize_reminder_time("0:0"), "00:00")
        self.assertEqual(normalize_reminder_time("23:59"), "23:59")
        self.assertEqual(normalize_reminder_time("24:00"), "")
        self.assertEqual(normalize_reminder_time("invalid"), "")
        self.assertEqual(normalize_reminder_time(""), "")
        self.assertEqual(normalize_reminder_time(None), "")

    def test_add_habit_success(self):
        """Adding a habit populates default fields and saves to disk."""
        habit = self.ht.add_habit(
            name="  Read 20 pages  ",
            description="Book reading",
            category="Learning & Study",
            reminder_time="8:00"
        )
        self.assertEqual(habit["name"], "Read 20 pages")
        self.assertEqual(habit["reminder_time"], "08:00")
        self.assertEqual(habit["category"], "Learning & Study")
        self.assertEqual(habit["scheduled_days"], WEEKDAYS)
        self.assertTrue(habit["is_active"])
        self.assertEqual(habit["created_date"], date.today().isoformat())

        # Verify disk persistence
        habits_on_disk = self.db.load_habits()
        self.assertEqual(len(habits_on_disk), 1)
        self.assertEqual(habits_on_disk[0]["id"], habit["id"])

    def test_add_habit_validation_failures(self):
        """Empty names or whitespace-only names raise ValueError."""
        with self.assertRaises(ValueError):
            self.ht.add_habit("   ")
        with self.assertRaises(ValueError):
            self.ht.add_habit("")

    def test_edit_habit_fields(self):
        """edit_habit updates specified fields and saves to disk."""
        habit = self.ht.add_habit("Exercise")
        hid = habit["id"]

        success = self.ht.edit_habit(
            hid,
            name="Evening Workout",
            category="Health & Fitness",
            scheduled_days=["Monday", "Wednesday", "Friday"],
            reminder_time="18:30",
            is_active=False
        )
        self.assertTrue(success)

        updated = self.ht.get_habit_by_id(hid)
        self.assertEqual(updated["name"], "Evening Workout")
        self.assertEqual(updated["category"], "Health & Fitness")
        self.assertEqual(updated["scheduled_days"], ["Monday", "Wednesday", "Friday"])
        self.assertEqual(updated["reminder_time"], "18:30")
        self.assertFalse(updated["is_active"])

    def test_edit_nonexistent_habit(self):
        """Editing an unknown habit id returns False."""
        self.assertFalse(self.ht.edit_habit("unknown-id", name="New Name"))

    def test_delete_habit(self):
        """Deleting a habit removes it from the list."""
        h1 = self.ht.add_habit("Habit 1")
        h2 = self.ht.add_habit("Habit 2")

        self.assertTrue(self.ht.delete_habit(h1["id"]))
        self.assertFalse(self.ht.delete_habit("unknown-id"))

        remaining = self.ht.get_all_habits()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["id"], h2["id"])

    def test_get_active_habits(self):
        """get_active_habits returns only habits where is_active is True."""
        h1 = self.ht.add_habit("Active Habit")
        h2 = self.ht.add_habit("Inactive Habit")
        self.ht.edit_habit(h2["id"], is_active=False)

        active = self.ht.get_active_habits()
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["id"], h1["id"])

    def test_get_habits_for_date_and_retrospective_filtering(self):
        """Habits are scheduled only on their active days AND not before created_date."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        day_of_week = today.strftime("%A")

        # Habit created today
        h_today = self.ht.add_habit("Today Habit", scheduled_days=[day_of_week])

        # For today: should be scheduled
        habits_today = self.ht.get_habits_for_date(today)
        self.assertIn(h_today["id"], [h["id"] for h in habits_today])

        # For yesterday: should NOT be scheduled because it was created today!
        habits_yesterday = self.ht.get_habits_for_date(yesterday)
        self.assertNotIn(h_today["id"], [h["id"] for h in habits_yesterday])

    def test_mark_complete_and_streak_update(self):
        """mark_complete updates history and recalculates streaks."""
        h = self.ht.add_habit("Daily Pushups")
        hid = h["id"]
        today = date.today()

        new_streak = self.ht.mark_complete(hid, today, True)
        self.assertEqual(new_streak, 1)

        updated = self.ht.get_habit_by_id(hid)
        self.assertEqual(updated["current_streak"], 1)
        self.assertEqual(updated["longest_streak"], 1)

        # Uncompleting when there are no other completions resets both to 0
        self.ht.mark_complete(hid, today, False)
        updated2 = self.ht.get_habit_by_id(hid)
        self.assertEqual(updated2["current_streak"], 0)
        self.assertEqual(updated2["longest_streak"], 0)

    def test_defensive_copying(self):
        """Mutating a returned habit dict does not corrupt in-memory cache."""
        h = self.ht.add_habit("Defensive Test")
        h["name"] = "Corrupted Name"

        loaded = self.ht.get_habit_by_id(h["id"])
        self.assertEqual(loaded["name"], "Defensive Test")


if __name__ == "__main__":
    unittest.main()
