"""
core/habit_tracker.py
---------------------
Central business-logic class for all habit CRUD operations.

Responsibilities:
  - Create, read, update, delete habits
  - Determine which habits are scheduled for a given day
  - Mark habits complete / incomplete for a date
  - Provide a consistent data model for the GUI layer
"""

import uuid
from datetime import date
from storage.json_manager import JSONManager
from core.streak_manager import StreakManager

# All valid week-day names used in scheduled_days lists
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Habit categories shown in the Add/Edit dialog
CATEGORIES = [
    "Health & Fitness",
    "Learning & Study",
    "Mindfulness",
    "Productivity",
    "Social",
    "Nutrition",
    "Sleep",
    "Personal Development",
    "Other",
]


def normalize_reminder_time(time_str: str) -> str:
    """Normalize a reminder time string to HH:MM (24-hour format). Returns '' if invalid."""
    if not time_str:
        return ""
    clean = time_str.strip()
    if not clean:
        return ""
    parts = clean.split(":")
    if len(parts) == 2:
        try:
            hour = int(parts[0])
            minute = int(parts[1])
            if 0 <= hour <= 23 and 0 <= minute <= 59:
                return f"{hour:02d}:{minute:02d}"
        except ValueError:
            pass
    return ""


def _is_habit_created_by(habit: dict, target_date: date) -> bool:
    """Return True if target_date is on or after the habit's created_date."""
    created_str = habit.get("created_date")
    if not created_str:
        return True
    try:
        return target_date >= date.fromisoformat(created_str)
    except (ValueError, TypeError):
        return True


class HabitTracker:
    """
    Main controller for habit data. Every GUI page talks to this class
    instead of reading JSON directly.
    """

    def __init__(self, json_manager: JSONManager):
        self.db = json_manager          # reference to the storage layer
        self._habits: list[dict] = []   # in-memory cache; call _load() first
        self._load()

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _load(self):
        """Reload habits from disk into the in-memory cache."""
        self._habits = self.db.load_habits()

    def _save(self):
        """Flush the in-memory cache back to disk."""
        self.db.save_habits(self._habits)

    def _find(self, habit_id: str) -> dict | None:
        """Return the habit dict with the given id, or None."""
        for h in self._habits:
            if h.get("id") == habit_id:
                return h
        return None

    # ── CRUD ──────────────────────────────────────────────────────────────────

    def add_habit(
        self,
        name: str,
        description: str = "",
        category: str = "Other",
        scheduled_days: list[str] | None = None,
        reminder_time: str = "",
    ) -> dict:
        """
        Create a new habit and persist it.
        Returns the new habit dict so the caller can display it immediately.
        """
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Habit name cannot be empty.")

        if scheduled_days is None:
            scheduled_days = list(WEEKDAYS)   # default: every day
        else:
            # Filter and preserve weekday order
            scheduled_days = [d for d in WEEKDAYS if d in scheduled_days]

        if category not in CATEGORIES:
            category = "Other"

        normalized_reminder = normalize_reminder_time(reminder_time)

        habit = {
            "id": str(uuid.uuid4()),
            "name": clean_name,
            "description": description.strip(),
            "category": category,
            "scheduled_days": scheduled_days,
            "reminder_time": normalized_reminder,
            "created_date": date.today().isoformat(),
            "is_active": True,
            "current_streak": 0,
            "longest_streak": 0,
        }
        self._habits.append(habit)
        self._save()
        return habit

    def edit_habit(self, habit_id: str, **kwargs) -> bool:
        """
        Update fields on an existing habit.
        Accepts any subset of: name, description, category,
        scheduled_days, reminder_time, is_active.
        Returns True if the habit was found and updated.
        """
        habit = self._find(habit_id)
        if habit is None:
            return False

        allowed = {"name", "description", "category", "scheduled_days", "reminder_time", "is_active"}
        days_changed = False

        for key, value in kwargs.items():
            if key not in allowed:
                continue
            if key == "name":
                val = str(value).strip()
                if val:
                    habit["name"] = val
            elif key == "description":
                habit["description"] = str(value).strip()
            elif key == "category":
                habit["category"] = value if value in CATEGORIES else "Other"
            elif key == "reminder_time":
                habit["reminder_time"] = normalize_reminder_time(str(value))
            elif key == "scheduled_days":
                if isinstance(value, list):
                    habit["scheduled_days"] = [d for d in WEEKDAYS if d in value]
                    days_changed = True
            elif key == "is_active":
                habit["is_active"] = bool(value)

        # If schedule days changed, recalculate streak
        if days_changed:
            sm = StreakManager(self.db)
            current, longest = sm.recalculate_streak(habit_id)
            habit["current_streak"] = current
            habit["longest_streak"] = longest

        self._save()
        return True

    def delete_habit(self, habit_id: str) -> bool:
        """
        Remove a habit from the list.
        History records are intentionally kept so past data is preserved.
        Returns True if removed.
        """
        before = len(self._habits)
        self._habits = [h for h in self._habits if h.get("id") != habit_id]
        if len(self._habits) < before:
            self._save()
            return True
        return False

    def get_all_habits(self) -> list[dict]:
        """Return a copy of all habits (active and inactive)."""
        self._load()          # always refresh from disk
        return [dict(h) for h in self._habits]

    def get_active_habits(self) -> list[dict]:
        """Return only habits where is_active == True."""
        self._load()
        return [dict(h) for h in self._habits if h.get("is_active", True)]

    def get_habit_by_id(self, habit_id: str) -> dict | None:
        """Return a single habit by id, or None."""
        self._load()
        habit = self._find(habit_id)
        return dict(habit) if habit else None

    # ── Scheduling ────────────────────────────────────────────────────────────

    def get_habits_for_date(self, target_date: date = None) -> list[dict]:
        """
        Return all active habits scheduled on *target_date*.
        Only includes habits that were created on or before *target_date*.
        Uses the weekday name (e.g. "Monday") stored in scheduled_days.
        """
        if target_date is None:
            target_date = date.today()

        day_name = target_date.strftime("%A")   # e.g. "Tuesday"
        self._load()
        return [
            dict(h) for h in self._habits
            if h.get("is_active", True)
            and day_name in h.get("scheduled_days", [])
            and _is_habit_created_by(h, target_date)
        ]

    def get_today_habits(self) -> list[dict]:
        """Shortcut: habits scheduled for today."""
        return self.get_habits_for_date(date.today())

    # ── Completion ────────────────────────────────────────────────────────────

    def mark_complete(self, habit_id: str, target_date: date = None, completed: bool = True) -> int:
        """
        Mark a habit complete (or un-complete) for a date.
        Updates history via JSONManager and recalculates the streak.
        Returns the updated streak count.
        """
        habit = self._find(habit_id)
        if habit is None:
            return 0

        if target_date is None:
            target_date = date.today()
        date_str = target_date.isoformat()

        self.db.mark_habit_complete(habit_id, date_str, completed)

        # Recalculate and persist the streak
        sm = StreakManager(self.db)
        new_streak, longest = sm.recalculate_streak(habit_id)

        habit["current_streak"] = new_streak
        habit["longest_streak"] = longest
        self._save()

        return new_streak

    def initialize_today(self):
        """
        Ensure today's history slots exist for all scheduled habits.
        Call once on app startup.
        """
        today_habits = self.get_today_habits()
        ids = [h["id"] for h in today_habits if "id" in h]
        self.db.ensure_day_initialized(date.today().isoformat(), ids)

    def update_streaks(self):
        """
        Recalculate and persist streaks for every active habit.
        Call on startup and after day changes.
        """
        sm = StreakManager(self.db)
        self._load()
        for habit in self._habits:
            if "id" in habit:
                streak, longest = sm.recalculate_streak(habit["id"])
                habit["current_streak"] = streak
                habit["longest_streak"] = longest
        self._save()
