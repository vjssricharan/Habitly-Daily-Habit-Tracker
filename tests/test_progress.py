"""
tests/test_progress.py
-----------------------
Automated unit tests for daily completion percentage calculations.

Run with:
    python -m pytest tests/
  or:
    python -m unittest discover tests/
"""

import unittest
import sys
import os
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.progress_calculator import ProgressCalculator


class FakeJSONManager:
    """In-memory fake of JSONManager — no disk I/O during tests."""

    def __init__(self, habits=None, history=None, settings=None):
        self._habits   = habits   or []
        self._history  = history  or {}
        self._settings = settings or {}

    def load_habits(self):   return self._habits
    def load_history(self):  return self._history
    def load_settings(self): return self._settings
    def save_habits(self, h):   self._habits  = h
    def save_history(self, h):  self._history = h
    def save_settings(self, s): self._settings = s
    def set_setting(self, k, v): self._settings[k] = v
    def get_setting(self, k, default=None): return self._settings.get(k, default)


def _make_habit(habit_id="h1", name="Habit 1", scheduled_days=None):
    if scheduled_days is None:
        scheduled_days = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    return {
        "id": habit_id,
        "name": name,
        "category": "Other",
        "scheduled_days": scheduled_days,
        "is_active": True,
        "current_streak": 0,
        "longest_streak": 0,
        "reminder_time": "",
    }


def _history_complete(habit_ids: list, date_str: str) -> dict:
    """Mark all given habit ids as complete for a date."""
    return {
        date_str: {
            hid: {"completed": True, "completed_at": "08:00", "scheduled": True}
            for hid in habit_ids
        }
    }


class TestProgressCalculator(unittest.TestCase):

    # ── get_daily_progress ────────────────────────────────────────────────────

    def test_zero_habits_gives_zero_percent(self):
        """No habits scheduled → percentage = 0, no division error."""
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(date.today())
        self.assertEqual(result["scheduled"], 0)
        self.assertEqual(result["completed"], 0)
        self.assertEqual(result["percentage"], 0.0)

    def test_all_complete_gives_100_percent(self):
        """All 3 habits completed → 100%."""
        today = date.today()
        habits = [_make_habit(f"h{i}") for i in range(1, 4)]
        history = _history_complete(["h1", "h2", "h3"], today.isoformat())
        db = FakeJSONManager(habits=habits, history=history)
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(today)
        self.assertEqual(result["scheduled"], 3)
        self.assertEqual(result["completed"], 3)
        self.assertEqual(result["percentage"], 100.0)

    def test_partial_completion(self):
        """4 out of 5 completed → 80%."""
        today = date.today()
        habits = [_make_habit(f"h{i}") for i in range(1, 6)]
        # Only h1–h4 are complete; h5 is pending
        history = _history_complete(["h1", "h2", "h3", "h4"], today.isoformat())
        db = FakeJSONManager(habits=habits, history=history)
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(today)
        self.assertEqual(result["scheduled"], 5)
        self.assertEqual(result["completed"], 4)
        self.assertAlmostEqual(result["percentage"], 80.0, places=1)

    def test_none_complete_gives_zero_percent(self):
        """Habits scheduled but none completed → 0%."""
        today = date.today()
        habits = [_make_habit("h1"), _make_habit("h2")]
        db = FakeJSONManager(habits=habits, history={})
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(today)
        self.assertEqual(result["completed"], 0)
        self.assertEqual(result["percentage"], 0.0)

    def test_scheduled_days_filter(self):
        """
        A habit scheduled only on Monday should not appear on Tuesday.
        """
        # Find the most recent Monday and Tuesday in the past
        today = date.today()
        days_back = 1
        monday = tuesday = None
        for i in range(1, 15):
            d = today - timedelta(days=i)
            if d.weekday() == 0 and monday is None:   # Monday
                monday = d
            if d.weekday() == 1 and tuesday is None:  # Tuesday
                tuesday = d
            if monday and tuesday:
                break

        if not monday or not tuesday:
            self.skipTest("Could not find both a Monday and Tuesday in the past 14 days.")

        habit = _make_habit("h1", scheduled_days=["Monday"])
        db    = FakeJSONManager(habits=[habit], history={})
        pc    = ProgressCalculator(db)

        mon_result = pc.get_daily_progress(monday)
        tue_result = pc.get_daily_progress(tuesday)

        self.assertEqual(mon_result["scheduled"], 1,
                         "Habit should appear on Monday")
        self.assertEqual(tue_result["scheduled"], 0,
                         "Monday-only habit should NOT appear on Tuesday")

    def test_pending_count_today(self):
        """pending = scheduled - completed (for today only)."""
        today = date.today()
        habits = [_make_habit(f"h{i}") for i in range(1, 4)]
        history = _history_complete(["h1"], today.isoformat())
        db = FakeJSONManager(habits=habits, history=history)
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(today)
        self.assertEqual(result["pending"], 2)
        self.assertEqual(result["missed"],  0)   # today is not over

    def test_missed_count_past_day(self):
        """For past days, uncompleted habits count as missed (not pending)."""
        yesterday = date.today() - timedelta(days=1)
        habits = [_make_habit(f"h{i}") for i in range(1, 4)]
        history = _history_complete(["h1"], yesterday.isoformat())
        db = FakeJSONManager(habits=habits, history=history)
        pc = ProgressCalculator(db)
        result = pc.get_daily_progress(yesterday)
        self.assertEqual(result["missed"],  2)
        self.assertEqual(result["pending"], 0)

    # ── get_weekly_progress ───────────────────────────────────────────────────

    def test_weekly_progress_has_7_days(self):
        """get_weekly_progress should always return exactly 7 entries."""
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        result = pc.get_weekly_progress()
        self.assertEqual(len(result), 7)

    def test_weekly_progress_sorted_oldest_first(self):
        """The first entry should be 6 days ago; the last should be today."""
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        result = pc.get_weekly_progress()
        self.assertEqual(result[0]["date"],  (date.today() - timedelta(days=6)).isoformat())
        self.assertEqual(result[-1]["date"], date.today().isoformat())

    # ── get_end_of_day_report ─────────────────────────────────────────────────

    def test_eod_report_100_percent(self):
        """Perfect day → verdict should contain something positive."""
        today = date.today()
        habits  = [_make_habit("h1")]
        history = _history_complete(["h1"], today.isoformat())
        db = FakeJSONManager(habits=habits, history=history)
        pc = ProgressCalculator(db)
        report = pc.get_end_of_day_report(today)
        self.assertEqual(report["percentage"], 100.0)
        self.assertIn("h1" if False else "Perfect", report["verdict"])  # verdict has "Perfect"

    def test_eod_report_zero_habits(self):
        """No scheduled habits → percentage 0, no crash."""
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        report = pc.get_end_of_day_report(date.today())
        self.assertEqual(report["scheduled"], 0)
        self.assertEqual(report["percentage"], 0.0)

    def test_eod_missed_list(self):
        """Missed habits should appear in missed_habits list."""
        today   = date.today()
        habits  = [_make_habit("h1"), _make_habit("h2", name="Habit 2")]
        history = _history_complete(["h1"], today.isoformat())
        db      = FakeJSONManager(habits=habits, history=history)
        pc      = ProgressCalculator(db)
        report  = pc.get_end_of_day_report(today)
        self.assertIn("Habit 2", report["missed_habits"])
        self.assertIn("Habit 1", report["completed_habits"])

    # ── get_habit_completion_rates ────────────────────────────────────────────

    def test_completion_rate_sorted_best_first(self):
        """Higher completion rate habits should appear first."""
        today  = date.today()
        h1 = _make_habit("h1", name="High Performer")
        h2 = _make_habit("h2", name="Low Performer")
        # h1 done yesterday, h2 never done
        yesterday = today - timedelta(days=1)
        history = _history_complete(["h1"], yesterday.isoformat())
        db = FakeJSONManager(habits=[h1, h2], history=history)
        pc = ProgressCalculator(db)
        rates = pc.get_habit_completion_rates(days=7)
        if len(rates) >= 2:
            self.assertGreaterEqual(rates[0]["completion_rate"], rates[1]["completion_rate"])

    def test_completion_rate_range(self):
        """Completion rates should always be between 0 and 100."""
        db = FakeJSONManager(habits=[_make_habit("h1")], history={})
        pc = ProgressCalculator(db)
        rates = pc.get_habit_completion_rates(days=30)
        for r in rates:
            self.assertGreaterEqual(r["completion_rate"], 0.0)
            self.assertLessEqual(r["completion_rate"], 100.0)

    # ── Retrospective, Monthly & Overall Stats ─────────────────────────────────

    def test_retrospective_created_date_not_scheduled_in_past(self):
        """Habits created today are not retroactively scheduled or marked missed on past dates."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        h = _make_habit("h1")
        h["created_date"] = today.isoformat()

        db = FakeJSONManager(habits=[h], history={})
        pc = ProgressCalculator(db)

        # Yesterday's progress should have 0 scheduled
        yesterday_prog = pc.get_daily_progress(yesterday)
        self.assertEqual(yesterday_prog["scheduled"], 0)
        self.assertEqual(yesterday_prog["missed"], 0)

        # Today's progress should have 1 scheduled
        today_prog = pc.get_daily_progress(today)
        self.assertEqual(today_prog["scheduled"], 1)

    def test_eod_report_rest_day(self):
        """When 0 habits are scheduled, EOD report reports a positive Rest Day verdict."""
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        report = pc.get_end_of_day_report(date.today())
        self.assertEqual(report["scheduled"], 0)
        self.assertIn("Rest day", report["verdict"])

    def test_get_monthly_progress_past_month(self):
        """Monthly progress for a past month returns all days in that month."""
        # Test January 2026 (has 31 days)
        db = FakeJSONManager(habits=[], history={})
        pc = ProgressCalculator(db)
        monthly = pc.get_monthly_progress(year=2026, month=1)
        self.assertEqual(len(monthly), 31)
        self.assertEqual(monthly[0]["day"], 1)
        self.assertEqual(monthly[-1]["day"], 31)

    def test_get_overall_stats_structure(self):
        """get_overall_stats returns correctly shaped dictionary with averages and best streak."""
        h1 = _make_habit("h1")
        h1["longest_streak"] = 12
        db = FakeJSONManager(habits=[h1], history={})
        pc = ProgressCalculator(db)
        stats = pc.get_overall_stats()

        self.assertIn("weekly_avg", stats)
        self.assertIn("monthly_avg", stats)
        self.assertIn("total_habits", stats)
        self.assertIn("best_streak_ever", stats)
        self.assertEqual(stats["total_habits"], 1)
        self.assertEqual(stats["best_streak_ever"], 12)
        self.assertIn("today", stats)


if __name__ == "__main__":
    unittest.main(verbosity=2)
