"""
core/progress_calculator.py
----------------------------
Calculates completion percentages and statistics.
No UI code — pure maths on JSON data.

Formulae:
  daily  %  = completed / scheduled × 100
  weekly %  = average of daily %s over last 7 days
  monthly % = average of daily %s over current calendar month
"""

from datetime import date, timedelta
from storage.json_manager import JSONManager


def _is_habit_created_by(habit: dict, target_date: date) -> bool:
    """Return True if target_date is on or after the habit's created_date."""
    created_str = habit.get("created_date")
    if not created_str:
        return True
    try:
        return target_date >= date.fromisoformat(created_str)
    except (ValueError, TypeError):
        return True


class ProgressCalculator:
    """Computes all progress metrics used by the dashboard and stats page."""

    def __init__(self, json_manager: JSONManager):
        self.db = json_manager

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _habits_scheduled_on(self, habits: list[dict], target_date: date) -> list[dict]:
        """
        Return the subset of *habits* that are scheduled on *target_date*.
        Filters out habits that were created after *target_date*.
        """
        day_name = target_date.strftime("%A")
        return [
            h for h in habits
            if day_name in h.get("scheduled_days", [])
            and _is_habit_created_by(h, target_date)
        ]

    # ── Daily ─────────────────────────────────────────────────────────────────

    def get_daily_progress(self, target_date: date = None) -> dict:
        """
        Returns a dict with:
          scheduled   : int — total habits scheduled for the day
          completed   : int — habits marked complete
          pending     : int — not yet complete (today only)
          missed      : int — not complete on a past day
          percentage  : float — 0.0–100.0
          habits      : list of {id, name, category, completed, completed_at, streak, longest_streak, reminder_time}
        """
        if target_date is None:
            target_date = date.today()

        date_str = target_date.isoformat()
        habits = self.db.load_habits()
        history = self.db.load_history()

        # Filter active habits scheduled for the target date (excluding future creations)
        active = [h for h in habits if h.get("is_active", True)]
        scheduled = self._habits_scheduled_on(active, target_date)
        day_history = history.get(date_str)
        if not isinstance(day_history, dict):
            day_history = {}
        today = date.today()

        habit_rows = []
        completed_count = 0
        for h in scheduled:
            hid = h.get("id", "")
            rec = day_history.get(hid)
            if not isinstance(rec, dict):
                rec = {}
            done = bool(rec.get("completed", False))
            if done:
                completed_count += 1
            habit_rows.append({
                "id": hid,
                "name": h.get("name", "Unnamed Habit"),
                "category": h.get("category", "Other"),
                "completed": done,
                "completed_at": rec.get("completed_at"),
                "streak": h.get("current_streak", 0),
                "longest_streak": h.get("longest_streak", 0),
                "reminder_time": h.get("reminder_time", ""),
            })

        total = len(scheduled)
        percentage = (completed_count / total * 100) if total > 0 else 0.0
        is_past = target_date < today

        return {
            "date": date_str,
            "scheduled": total,
            "completed": completed_count,
            "pending": max(0, total - completed_count) if not is_past else 0,
            "missed": max(0, total - completed_count) if is_past else 0,
            "percentage": round(percentage, 1),
            "habits": habit_rows,
        }

    # ── Weekly ────────────────────────────────────────────────────────────────

    def get_weekly_progress(self) -> list[dict]:
        """
        Return a list of 7 dicts (6 days ago … today) each with:
          date, day_label, percentage, completed, scheduled
        Used for the weekly bar chart.
        """
        today = date.today()
        result = []
        for i in range(6, -1, -1):          # 6 days ago … today
            d = today - timedelta(days=i)
            prog = self.get_daily_progress(d)
            result.append({
                "date": d.isoformat(),
                "day_label": d.strftime("%a"),    # Mon, Tue …
                "percentage": prog["percentage"],
                "completed": prog["completed"],
                "scheduled": prog["scheduled"],
            })
        return result

    # ── Monthly ───────────────────────────────────────────────────────────────

    def get_monthly_progress(self, year: int = None, month: int = None) -> list[dict]:
        """
        Return a list of dicts for every day of the given month up to today.
        Defaults to the current month.
        """
        today = date.today()
        if year is None:
            year = today.year
        if month is None:
            month = today.month

        # Validate month range
        if not (1 <= month <= 12):
            return []

        # Find the last day of the month
        if month == 12:
            last_day = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            last_day = date(year, month + 1, 1) - timedelta(days=1)

        result = []
        current = date(year, month, 1)
        while current <= last_day and current <= today:
            prog = self.get_daily_progress(current)
            result.append({
                "date": current.isoformat(),
                "day": current.day,
                "percentage": prog["percentage"],
                "completed": prog["completed"],
                "scheduled": prog["scheduled"],
            })
            current += timedelta(days=1)
        return result

    # ── Per-habit stats ───────────────────────────────────────────────────────

    def get_habit_completion_rates(self, days: int = 30) -> list[dict]:
        """
        For each habit return its overall completion rate over the last *days* days.
        Does not count days before the habit's creation.
        Result sorted best-to-worst.
        """
        today = date.today()
        habits = self.db.load_habits()
        history = self.db.load_history()
        active = [h for h in habits if h.get("is_active", True)]

        result = []
        for h in active:
            scheduled_count = 0
            completed_count = 0
            hid = h.get("id", "")
            for i in range(days):
                d = today - timedelta(days=i)
                # Ignore days prior to habit creation
                if not _is_habit_created_by(h, d):
                    continue
                day_name = d.strftime("%A")
                if day_name not in h.get("scheduled_days", []):
                    continue
                scheduled_count += 1
                day_entry = history.get(d.isoformat())
                if isinstance(day_entry, dict):
                    rec = day_entry.get(hid)
                    if isinstance(rec, dict) and rec.get("completed", False):
                        completed_count += 1

            rate = (completed_count / scheduled_count * 100) if scheduled_count > 0 else 0.0
            result.append({
                "id": hid,
                "name": h.get("name", "Unnamed Habit"),
                "category": h.get("category", "Other"),
                "completion_rate": round(rate, 1),
                "completed": completed_count,
                "scheduled": scheduled_count,
                "current_streak": h.get("current_streak", 0),
                "longest_streak": h.get("longest_streak", 0),
            })

        result.sort(key=lambda x: x["completion_rate"], reverse=True)
        return result

    # ── Overall summary ───────────────────────────────────────────────────────

    def get_overall_stats(self) -> dict:
        """
        High-level numbers shown at the top of the stats page.
        """
        weekly  = self.get_weekly_progress()
        monthly = self.get_monthly_progress()

        def avg(lst, key):
            vals = [x[key] for x in lst if x["scheduled"] > 0]
            return round(sum(vals) / len(vals), 1) if vals else 0.0

        habits = self.db.load_habits()
        active_count = sum(1 for h in habits if h.get("is_active", True))
        best_streak = max((h.get("longest_streak", 0) for h in habits), default=0)

        return {
            "weekly_avg": avg(weekly, "percentage"),
            "monthly_avg": avg(monthly, "percentage"),
            "total_habits": active_count,
            "best_streak_ever": best_streak,
            "today": self.get_daily_progress(),
        }

    # ── End-of-day report ─────────────────────────────────────────────────────

    def get_end_of_day_report(self, target_date: date = None) -> dict:
        """
        Generate (or regenerate) the end-of-day performance summary.
        Handles zero scheduled habits (rest days) gracefully.
        Safe to call after the app was closed at midnight — it uses history.
        """
        if target_date is None:
            target_date = date.today()

        prog = self.get_daily_progress(target_date)
        pct = prog["percentage"]
        scheduled = prog["scheduled"]

        if scheduled == 0:
            verdict = "🌴 Rest day! No habits were scheduled for today."
        elif pct == 100:
            verdict = "🏆 Perfect day! You completed everything!"
        elif pct >= 80:
            verdict = "🌟 Great work! Keep up the momentum tomorrow!"
        elif pct >= 50:
            verdict = "💪 Good effort! Push a little harder tomorrow!"
        elif pct > 0:
            verdict = "📈 Every step counts. Tomorrow is a new chance!"
        else:
            verdict = "🌱 A fresh start is just one day away!"

        completed_names = [h["name"] for h in prog["habits"] if h["completed"]]
        missed_names    = [h["name"] for h in prog["habits"] if not h["completed"]]

        return {
            "date": target_date.isoformat(),
            "scheduled": scheduled,
            "completed": prog["completed"],
            "missed": len(missed_names),
            "percentage": pct,
            "verdict": verdict,
            "completed_habits": completed_names,
            "missed_habits": missed_names,
        }
