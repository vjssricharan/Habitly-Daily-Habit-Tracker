"""
core package
------------
Core business logic, scheduling, progress calculation, streak tracking,
and notification management for the Daily Habit Tracker.
"""

from core.habit_tracker import HabitTracker, CATEGORIES, WEEKDAYS
from core.streak_manager import StreakManager, MILESTONES
from core.progress_calculator import ProgressCalculator
from core.notification_manager import NotificationManager

__all__ = [
    "HabitTracker",
    "StreakManager",
    "ProgressCalculator",
    "NotificationManager",
    "CATEGORIES",
    "WEEKDAYS",
    "MILESTONES",
]
