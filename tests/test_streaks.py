"""
tests/test_streaks.py
----------------------
Automated unit tests for streak calculation logic.

Run with:
    python -m pytest tests/
  or:
    python -m unittest discover tests/
"""

import unittest
import sys
import os
from datetime import date, timedelta

# Add project root to path so imports work
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from storage.json_manager import JSONManager
from core.streak_manager import StreakManager


class FakeJSONManager:
    """
    A lightweight fake (mock) of JSONManager that stores data in memory only.
    This prevents tests from touching the real data files.
    """

    def __init__(self, habits=None, history=None):
        self._habits  = habits  or []
        self._history = history or {}

    def load_habits(self):
        return self._habits

    def load_history(self):
        return self._history

    def save_habits(self, habits):
        self._habits = habits

    def save_history(self, history):
        self._history = history

    # Unused by StreakManager but required by interface
    def load_settings(self): return {}
    def save_settings(self, s): pass
    def set_setting(self, k, v): pass
    def get_setting(self, k, default=None): return default


def _make_habit(habit_id="h1", scheduled_days=None):
    """Helper: create a minimal habit dict."""
    if scheduled_days is None:
        scheduled_days = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
    return {
        "id": habit_id,
        "name": "Test Habit",
        "scheduled_days": scheduled_days,
        "is_active": True,
        "current_streak": 0,
        "longest_streak": 0,
    }


def _history_with_completions(habit_id: str, completed_dates: list[date]) -> dict:
    """Helper: build a history dict marking a list of dates as complete."""
    history = {}
    for d in completed_dates:
        ds = d.isoformat()
        history[ds] = {habit_id: {"completed": True, "completed_at": "08:00", "scheduled": True}}
    return history


class TestStreakCalculation(unittest.TestCase):

    # ── Basic scenarios ───────────────────────────────────────────────────────

    def test_zero_streak_no_history(self):
        """No completions → streak should be 0."""
        db = FakeJSONManager(habits=[_make_habit()], history={})
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 0)

    def test_streak_of_one(self):
        """Only yesterday completed → streak = 1."""
        yesterday = date.today() - timedelta(days=1)
        db = FakeJSONManager(
            habits=[_make_habit()],
            history=_history_with_completions("h1", [yesterday])
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 1)

    def test_consecutive_streak(self):
        """5 consecutive days completed → streak = 5."""
        today = date.today()
        days = [today - timedelta(days=i) for i in range(1, 6)]
        db = FakeJSONManager(
            habits=[_make_habit()],
            history=_history_with_completions("h1", days)
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 5)

    def test_streak_broken_by_gap(self):
        """
        Completed Mon, Tue, Thu (missed Wed) with daily schedule.
        Walking back from Thu: Thu=✅(1), Wed=❌ → streak stops at 1.
        """
        today = date.today()
        thu = today - timedelta(days=1)
        tue = today - timedelta(days=3)
        mon = today - timedelta(days=4)
        db = FakeJSONManager(
            habits=[_make_habit()],
            history=_history_with_completions("h1", [thu, tue, mon])
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        # Only the most recent consecutive run counts
        self.assertLessEqual(streak, 1)

    def test_today_complete_counts(self):
        """If today is marked complete, it should be included in the streak."""
        today = date.today()
        yesterday = today - timedelta(days=1)
        db = FakeJSONManager(
            habits=[_make_habit()],
            history=_history_with_completions("h1", [today, yesterday])
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertGreaterEqual(streak, 2)

    def test_today_incomplete_does_not_break_streak(self):
        """
        Today is a scheduled day but not yet complete.
        The streak from yesterday should still be intact.
        """
        today = date.today()
        days  = [today - timedelta(days=i) for i in range(1, 4)]   # last 3 days
        db = FakeJSONManager(
            habits=[_make_habit()],
            history=_history_with_completions("h1", days)
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 3)

    # ── Weekly habit (Mon/Wed/Fri) ────────────────────────────────────────────

    def test_weekly_habit_skips_unscheduled_days(self):
        """
        Mon/Wed/Fri habit — missing Tuesday should NOT break the streak.
        3 scheduled days completed → streak = 3.
        """
        # Find the last Mon, Wed, Fri
        today = date.today()
        scheduled = ["Monday", "Wednesday", "Friday"]
        completed = []
        d = today - timedelta(days=1)
        count = 0
        for _ in range(30):
            if d.strftime("%A") in scheduled:
                completed.append(d)
                count += 1
                if count == 3:
                    break
            d -= timedelta(days=1)

        db = FakeJSONManager(
            habits=[_make_habit(scheduled_days=scheduled)],
            history=_history_with_completions("h1", completed)
        )
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 3)

    # ── Milestones ────────────────────────────────────────────────────────────

    def test_milestone_detection(self):
        """check_milestone should return the value for known milestones."""
        sm = StreakManager(FakeJSONManager())
        self.assertEqual(sm.check_milestone(7),   7)
        self.assertEqual(sm.check_milestone(30), 30)
        self.assertIsNone(sm.check_milestone(4))
        self.assertIsNone(sm.check_milestone(0))

    def test_milestone_messages_not_empty(self):
        """get_milestone_message should return a non-empty string."""
        sm = StreakManager(FakeJSONManager())
        for m in [3, 7, 15, 30, 60, 100]:
            msg = sm.get_milestone_message(m)
            self.assertIsInstance(msg, str)
            self.assertGreater(len(msg), 0)

    # ── Edge cases ────────────────────────────────────────────────────────────

    def test_nonexistent_habit_returns_zero(self):
        """Asking for the streak of an unknown habit id returns 0, not an error."""
        db = FakeJSONManager(habits=[], history={})
        sm = StreakManager(db)
        streak, longest = sm.recalculate_streak("does-not-exist")
        self.assertEqual(streak, 0)
        self.assertEqual(longest, 0)

    def test_no_scheduled_days_returns_zero(self):
        """A habit with an empty scheduled_days list should have streak 0."""
        db = FakeJSONManager(habits=[_make_habit(scheduled_days=[])], history={})
        sm = StreakManager(db)
        streak, _ = sm.recalculate_streak("h1")
        self.assertEqual(streak, 0)

    # ── Advanced & Historical Scenarios ───────────────────────────────────────

    def test_true_historical_longest_streak(self):
        """
        Habit had a 5-day streak in the past, followed by a gap, and currently has a 2-day streak.
        current_streak should be 2, longest_streak should be 5.
        """
        today = date.today()
        # Recent 2 days
        recent_days = [today - timedelta(days=1), today - timedelta(days=2)]
        # Older 5 days: 10 to 14 days ago
        older_days = [today - timedelta(days=i) for i in range(10, 15)]

        db = FakeJSONManager(
            habits=[_make_habit("h1")],
            history=_history_with_completions("h1", recent_days + older_days)
        )
        sm = StreakManager(db)
        current, longest = sm.recalculate_streak("h1")
        self.assertEqual(current, 2)
        self.assertEqual(longest, 5)

    def test_streak_crossing_year_boundary(self):
        """Streaks seamlessly cross Dec 31 to Jan 1 calendar boundaries."""
        today = date.today()
        # Mock completions from 2025-12-28 through 2026-01-03
        dates = [
            date(2025, 12, 28), date(2025, 12, 29), date(2025, 12, 30),
            date(2025, 12, 31), date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)
        ]
        history = _history_with_completions("h1", dates)
        habit = _make_habit("h1", scheduled_days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        db = FakeJSONManager(habits=[habit], history=history)
        sm = StreakManager(db)
        longest = sm.calculate_longest_streak("h1", habit=habit, history=history)
        self.assertEqual(longest, 7)

    def test_streak_crossing_leap_year(self):
        """Streaks handle leap days (Feb 29) accurately."""
        # 2024 is a leap year: Feb 28 -> Feb 29 -> Mar 1
        dates = [date(2024, 2, 28), date(2024, 2, 29), date(2024, 3, 1)]
        history = _history_with_completions("h1", dates)
        habit = _make_habit("h1")
        db = FakeJSONManager(habits=[habit], history=history)
        sm = StreakManager(db)
        longest = sm.calculate_longest_streak("h1", habit=habit, history=history)
        self.assertEqual(longest, 3)

    def test_get_all_streaks_sorted_and_filtered(self):
        """get_all_streaks filters out inactive habits and sorts by current_streak descending."""
        today = date.today()
        y1 = today - timedelta(days=1)
        y2 = today - timedelta(days=2)

        h_active_high = _make_habit("h1")
        h_active_high["name"] = "High Streak"
        h_active_low = _make_habit("h2")
        h_active_low["name"] = "Low Streak"
        h_inactive = _make_habit("h3")
        h_inactive["is_active"] = False

        history = {}
        for hid, dt_list in [("h1", [today, y1, y2]), ("h2", [today]), ("h3", [today, y1, y2])]:
            for d in dt_list:
                ds = d.isoformat()
                if ds not in history:
                    history[ds] = {}
                history[ds][hid] = {"completed": True, "completed_at": "08:00", "scheduled": True}

        db = FakeJSONManager(habits=[h_active_low, h_active_high, h_inactive], history=history)
        sm = StreakManager(db)
        all_streaks = sm.get_all_streaks()

        self.assertEqual(len(all_streaks), 2)  # Inactive habit filtered out
        self.assertEqual(all_streaks[0]["name"], "High Streak")
        self.assertEqual(all_streaks[1]["name"], "Low Streak")
        self.assertGreaterEqual(all_streaks[0]["current_streak"], all_streaks[1]["current_streak"])

    def test_multi_year_streak_beyond_730_days(self):
        """Streaks are not arbitrarily capped at 730 days; multi-year streaks are preserved."""
        today = date.today()
        days_800 = [today - timedelta(days=i) for i in range(1, 801)]
        history = _history_with_completions("h1", days_800)
        habit = _make_habit("h1")
        # Set habit created_date to 900 days ago
        habit["created_date"] = (today - timedelta(days=900)).isoformat()

        db = FakeJSONManager(habits=[habit], history=history)
        sm = StreakManager(db)
        current = sm.calculate_current_streak("h1", habit=habit, history=history)
        self.assertEqual(current, 800)

    def test_null_and_malformed_history_records_handled_safely(self):
        """StreakManager does not crash when history contains null day entries or null records."""
        today = date.today()
        history = {
            today.isoformat(): None,
            (today - timedelta(days=1)).isoformat(): {"h1": None},
            (today - timedelta(days=2)).isoformat(): "not-a-dict",
            (today - timedelta(days=3)).isoformat(): {"h1": {"completed": True}},
        }
        habit = _make_habit("h1")
        db = FakeJSONManager(habits=[habit], history=history)
        sm = StreakManager(db)
        # Should execute without throwing AttributeError
        current = sm.calculate_current_streak("h1", habit=habit, history=history)
        longest = sm.calculate_longest_streak("h1", habit=habit, history=history)
        self.assertIsInstance(current, int)
        self.assertIsInstance(longest, int)
        self.assertEqual(longest, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
