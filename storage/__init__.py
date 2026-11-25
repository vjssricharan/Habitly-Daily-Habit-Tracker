"""
storage package
---------------
Persistence and JSON file management for Daily Habit Tracker.
"""

from storage.json_manager import (
    JSONManager,
    DEFAULT_HABITS,
    DEFAULT_HISTORY,
    DEFAULT_SETTINGS,
    DATA_DIR,
    HABITS_FILE,
    HISTORY_FILE,
    SETTINGS_FILE,
)

__all__ = [
    "JSONManager",
    "DEFAULT_HABITS",
    "DEFAULT_HISTORY",
    "DEFAULT_SETTINGS",
    "DATA_DIR",
    "HABITS_FILE",
    "HISTORY_FILE",
    "SETTINGS_FILE",
]
