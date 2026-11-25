"""
core/streak_manager.py
----------------------
Pure streak-calculation logic. No UI code here.

A "streak" = consecutive scheduled days on which a habit was completed.

Rules:
  1. Only scheduled days count. Unscheduled days are simply skipped.
  2. Today is NOT penalised if it hasn't ended yet.
  3. The streak breaks the moment a scheduled day has no completion record.
  4. Milestones: 3, 7, 15, 30, 60, 100 days.
"""

from datetime import date, timedelta
from storage.json_manager import JSONManager

# Milestone thresholds (days)
MILESTONES = [3, 7, 15, 30, 60, 100]

# Weekday name → Python weekday index (Monday = 0 … Sunday = 6)
_WEEKDAY_INDEX = {
    "Monday": 0, "Tuesday": 1, "Wednesday": 2,
    "Thursday": 3, "Friday": 4, "Saturday": 5, "Sunday": 6,
}


def _get_habit_record(history: dict | None, date_str: str, habit_id: str) -> dict:
    """Safely extract habit record without failing on null/corrupted entries."""
    if not isinstance(history, dict):
        return {}
    day_data = history.get(date_str)
    if isinstance(day_data, dict):
        rec = day_data.get(habit_id)
        if isinstance(rec, dict):
            return rec
    return {}


class StreakManager:
    """Calculates and validates habit streaks from stored history."""

    def __init__(self, json_manager: JSONManager):
        self.db = json_manager

    # ── Calculation Helpers ───────────────────────────────────────────────────

    def calculate_current_streak(
        self,
        habit_id: str,
        habit: dict | None = None,
        history: dict | None = None
    ) -> int:
        """
        Calculate current streak counting backward from today or yesterday.
        Unscheduled days are skipped. Stops at the first missed scheduled day.
        """
        if habit is None:
            habits = self.db.load_habits()
            habit = next((h for h in habits if h.get("id") == habit_id), None)
        if habit is None:
            return 0

        scheduled_days: list = habit.get("scheduled_days", [])
        scheduled_indices = {_WEEKDAY_INDEX[d] for d in scheduled_days if d in _WEEKDAY_INDEX}
        if not scheduled_indices:
            return 0

        if history is None:
            history = self.db.load_history()

        today = date.today()
        today_str = today.isoformat()

        # Check if today is complete; if so, start counting from today
        today_record = _get_habit_record(history, today_str, habit_id)
        today_complete = bool(today_record.get("completed", False))

        start_date = today if today_complete else today - timedelta(days=1)

        # Dynamic earliest limit: unbounded by arbitrary caps, guarded by 10-year limit
        earliest_limit = today - timedelta(days=3650)
        created_str = habit.get("created_date")
        if created_str:
            try:
                created_dt = date.fromisoformat(created_str)
                earliest_limit = max(earliest_limit, created_dt)
            except (ValueError, TypeError):
                pass
        if history:
            try:
                hist_dates = [date.fromisoformat(k) for k in history.keys() if len(k) == 10]
                if hist_dates:
                    earliest_limit = min(earliest_limit, min(hist_dates))
            except (ValueError, TypeError):
                pass

        current = start_date
        streak = 0
        while current >= earliest_limit:
            if current.weekday() in scheduled_indices:
                date_str = current.isoformat()
                record = _get_habit_record(history, date_str, habit_id)
                if record.get("completed", False):
                    streak += 1
                else:
                    break   # First missed scheduled day → streak broken
            current -= timedelta(days=1)

        return streak

    def calculate_longest_streak(
        self,
        habit_id: str,
        habit: dict | None = None,
        history: dict | None = None
    ) -> int:
        """
        Calculate the true historical longest streak across all recorded history.
        Evaluates chronological consecutive completed scheduled days.
        """
        if habit is None:
            habits = self.db.load_habits()
            habit = next((h for h in habits if h.get("id") == habit_id), None)
        if habit is None:
            return 0

        scheduled_days: list = habit.get("scheduled_days", [])
        scheduled_indices = {_WEEKDAY_INDEX[d] for d in scheduled_days if d in _WEEKDAY_INDEX}
        if not scheduled_indices:
            return 0

        if history is None:
            history = self.db.load_history()

        if not history:
            return 0

        # Find all dates where this habit was completed
        completed_dates: list[date] = []
        for d_str, day_data in history.items():
            if isinstance(day_data, dict):
                rec = day_data.get(habit_id)
                if isinstance(rec, dict) and rec.get("completed", False):
                    try:
                        completed_dates.append(date.fromisoformat(d_str))
                    except (ValueError, TypeError):
                        continue

        if not completed_dates:
            return 0

        start_date = min(completed_dates)
        end_date = max(max(completed_dates), date.today())

        max_streak = 0
        current_run = 0
        current = start_date

        while current <= end_date:
            if current.weekday() in scheduled_indices:
                rec = _get_habit_record(history, current.isoformat(), habit_id)
                if rec.get("completed", False):
                    current_run += 1
                    if current_run > max_streak:
                        max_streak = current_run
                else:
                    current_run = 0
            current += timedelta(days=1)

        stored_longest = habit.get("longest_streak", 0)
        return max(max_streak, stored_longest)

    # ── Public API ────────────────────────────────────────────────────────────

    def recalculate_streak(self, habit_id: str) -> tuple[int, int]:
        """
        Compute (current_streak, longest_streak) for *habit_id*.
        Both values are computed from historical data and verified.
        """
        habits = self.db.load_habits()
        habit = next((h for h in habits if h.get("id") == habit_id), None)
        if habit is None:
            return 0, 0

        history = self.db.load_history()
        current = self.calculate_current_streak(habit_id, habit=habit, history=history)
        longest = self.calculate_longest_streak(habit_id, habit=habit, history=history)
        longest = max(longest, current)

        return current, longest

    def check_milestone(self, streak: int) -> int | None:
        """
        Return the milestone value if *streak* exactly hits one, else None.
        Used to trigger achievement sounds and popup messages.
        """
        if streak in MILESTONES:
            return streak
        return None

    def get_milestone_message(self, streak: int) -> str:
        """Return a congratulatory string for a milestone streak."""
        messages = {
            3:   "🎉 3-Day Streak! Great start — keep going!",
            7:   "🔥 One week streak! You're building a habit!",
            15:  "💪 15 days strong! Halfway to a solid habit!",
            30:  "🏆 30-Day Streak! A full month of dedication!",
            60:  "🌟 60 Days! You are UNSTOPPABLE!",
            100: "👑 100-Day Streak! Legendary consistency!",
        }
        return messages.get(streak, f"🔥 {streak}-Day Streak!")

    def get_all_streaks(self) -> list[dict]:
        """
        Return a list of {id, name, current_streak, longest_streak} for all
        habits, sorted by current_streak descending.
        Uses in-memory cache to prevent N+1 file I/O operations.
        """
        habits = self.db.load_habits()
        history = self.db.load_history()
        result = []
        for h in habits:
            if not h.get("is_active", True):
                continue
            hid = h.get("id", "")
            current = self.calculate_current_streak(hid, habit=h, history=history)
            longest = self.calculate_longest_streak(hid, habit=h, history=history)
            result.append({
                "id": hid,
                "name": h.get("name", "Unnamed Habit"),
                "current_streak": current,
                "longest_streak": max(longest, current),
            })
        result.sort(key=lambda x: x["current_streak"], reverse=True)
        return result
