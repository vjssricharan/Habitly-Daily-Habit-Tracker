"""
gui package
-----------
GUI presentation components for the Daily Habit Tracker application.
"""

from gui.dashboard import DashboardFrame
from gui.habit_manager import HabitManagerFrame
from gui.statistics import StatisticsFrame
from gui.calendar_view import CalendarFrame
from gui.notifications_view import NotificationsFrame
from gui.settings import SettingsFrame

__all__ = [
    "DashboardFrame",
    "HabitManagerFrame",
    "StatisticsFrame",
    "CalendarFrame",
    "NotificationsFrame",
    "SettingsFrame",
]
