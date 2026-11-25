"""
storage/json_manager.py
-----------------------
Handles ALL reading and writing of JSON data files.
This is the only file that touches the disk — all other modules use this.

Three files managed:
  - data/habits.json   : habit definitions and schedules
  - data/history.json  : daily completion records
  - data/settings.json : user preferences
"""

import copy
import json
import shutil
import time
from pathlib import Path
from datetime import datetime
from typing import Any

# ── Path helpers ─────────────────────────────────────────────────────────────
# BASE_DIR points to the Daily_Habit_Tracker root folder regardless of where
# the script is run from.
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

HABITS_FILE   = DATA_DIR / "habits.json"
HISTORY_FILE  = DATA_DIR / "history.json"
SETTINGS_FILE = DATA_DIR / "settings.json"


# ── Canonical default content for each file when missing ──────────────────────
DEFAULT_HABITS   = {"habits": []}
DEFAULT_HISTORY  = {}
DEFAULT_SETTINGS = {
    "user_name": "Student",
    "theme": "light",
    "accent_key": "Emerald",
    "accent_color": "#0F4432",
    "notifications_enabled": True,
    "sounds_enabled": True,
    "notified_today": {},
    "first_run": True,
}


class JSONManager:
    """Central data-access object used by every core module and GUI page."""

    def __init__(self, data_dir: Path | str | None = None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.habits_file   = self.data_dir / "habits.json"
        self.history_file  = self.data_dir / "history.json"
        self.settings_file = self.data_dir / "settings.json"
        self._cache: dict[Path, Any] = {}

    def clear_cache(self):
        """Invalidate the in-memory cache to force re-reading from disk."""
        self._cache.clear()

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _ensure_data_dir(self):
        """Create the data/ directory if it doesn't exist yet."""
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def _safe_load(self, path: Path, default):
        """
        Load JSON from *path*. Returns *default* if the file is missing,
        empty, or contains invalid JSON — prevents crashes on first run.
        Uses in-memory cache to avoid repeated disk reads.
        """
        resolved = path.resolve()
        if resolved in self._cache:
            return copy.deepcopy(self._cache[resolved])

        self._ensure_data_dir()
        if not path.exists():
            self._safe_write(path, default)
            return copy.deepcopy(default)

        try:
            text = path.read_text(encoding="utf-8-sig").strip()
            if not text:
                self._safe_write(path, default)
                return copy.deepcopy(default)
            data = json.loads(text)
            self._cache[resolved] = copy.deepcopy(data)
            return data
        except (json.JSONDecodeError, OSError):
            # Back up the broken file once so the user doesn't lose data, then write safe defaults
            backup = path.with_suffix(f".corrupt_{datetime.now().strftime('%Y%m%d%H%M%S')}.json")
            try:
                shutil.move(str(path), str(backup))
            except OSError:
                pass
            self._safe_write(path, default)
            return copy.deepcopy(default)

    def _safe_write(self, path: Path, data) -> bool:
        """
        Write *data* to *path* atomically using a temp file.
        Includes retries for Windows file-locking quirks and updates the memory cache.
        """
        self._ensure_data_dir()
        tmp = path.with_suffix(".tmp")
        try:
            payload = json.dumps(data, indent=2, ensure_ascii=False)
            tmp.write_text(payload, encoding="utf-8")
            # Retry loop for Windows transient file locks (indexer, antivirus)
            for attempt in range(3):
                try:
                    tmp.replace(path)
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(0.05)
            self._cache[path.resolve()] = copy.deepcopy(data)
            return True
        except (TypeError, OSError) as e:
            print(f"[JSONManager] Write error for {path.name}: {e}")
            return False
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    # ── Habits ────────────────────────────────────────────────────────────────

    def load_habits(self) -> list:
        """Return the list of habit dicts from habits.json."""
        data = self._safe_load(self.habits_file, DEFAULT_HABITS)
        # Support both {"habits": [...]} wrapper and bare list
        if isinstance(data, dict):
            raw = data.get("habits", [])
        elif isinstance(data, list):
            raw = data
        else:
            raw = []
        return [dict(h) for h in raw if isinstance(h, dict)]

    def save_habits(self, habits: list):
        """Persist the full habits list to habits.json."""
        self._safe_write(self.habits_file, {"habits": habits})

    # ── History ───────────────────────────────────────────────────────────────

    def load_history(self) -> dict:
        """
        Return the history dict.
        Structure: { "YYYY-MM-DD": { habit_id: { completed, completed_at, scheduled } } }
        """
        data = self._safe_load(self.history_file, DEFAULT_HISTORY)
        return data if isinstance(data, dict) else {}

    def save_history(self, history: dict):
        """Persist the full history dict to history.json."""
        self._safe_write(self.history_file, history)

    def mark_habit_complete(self, habit_id: str, date_str: str, completed: bool):
        """
        Toggle a single habit's completion for *date_str* (format: YYYY-MM-DD).
        Saves immediately so no data is lost.
        """
        history = self.load_history()
        if not isinstance(history, dict):
            history = {}
        if not isinstance(history.get(date_str), dict):
            history[date_str] = {}
        if habit_id not in history[date_str] or not isinstance(history[date_str][habit_id], dict):
            history[date_str][habit_id] = {"completed": False, "completed_at": None, "scheduled": True}

        history[date_str][habit_id]["completed"] = completed
        if completed:
            history[date_str][habit_id]["completed_at"] = datetime.now().strftime("%H:%M")
        else:
            history[date_str][habit_id]["completed_at"] = None

        self.save_history(history)

    def get_day_record(self, date_str: str) -> dict:
        """Return all habit records for a single day, or {} if none."""
        history = self.load_history()
        if isinstance(history, dict) and isinstance(history.get(date_str), dict):
            return history[date_str]
        return {}

    def ensure_day_initialized(self, date_str: str, habit_ids: list):
        """
        Make sure every scheduled habit has a record for today (defaults to not completed).
        Call this on app startup so the history always has a slot for today's habits.
        """
        history = self.load_history()
        if not isinstance(history, dict):
            history = {}
        if not isinstance(history.get(date_str), dict):
            history[date_str] = {}
        changed = False
        for hid in habit_ids:
            if hid not in history[date_str] or not isinstance(history[date_str][hid], dict):
                history[date_str][hid] = {"completed": False, "completed_at": None, "scheduled": True}
                changed = True
        if changed:
            self.save_history(history)

    # ── Settings ──────────────────────────────────────────────────────────────

    def load_settings(self) -> dict:
        """Return the settings dict, merging any missing keys with defaults."""
        data = self._safe_load(self.settings_file, DEFAULT_SETTINGS)
        if not isinstance(data, dict):
            return dict(DEFAULT_SETTINGS)
        # Fill in any missing keys so old save files stay compatible
        merged = dict(DEFAULT_SETTINGS)
        merged.update(data)
        return merged

    def save_settings(self, settings: dict):
        """Persist the settings dict to settings.json."""
        self._safe_write(self.settings_file, settings)

    def get_setting(self, key: str, default=None):
        """Convenience: read a single setting key."""
        return self.load_settings().get(key, default)

    def set_setting(self, key: str, value):
        """Convenience: update a single setting key and save."""
        settings = self.load_settings()
        settings[key] = value
        self.save_settings(settings)

    # ── Backup / Export ───────────────────────────────────────────────────────

    def reset_database(self):
        """
        Wipe all habits, history, and settings back to a clean initial state.
        Allows starting over from scratch with the onboarding name dialog.
        """
        self.save_habits([])
        self.save_history({})
        self.save_settings(dict(DEFAULT_SETTINGS))

    def export_data(self, destination_dir: str) -> bool:
        """
        Copy all three JSON files to *destination_dir*.
        Returns True on success, False on failure.
        """
        dest = Path(destination_dir)
        try:
            dest.mkdir(parents=True, exist_ok=True)
            for src in (self.habits_file, self.history_file, self.settings_file):
                if src.exists():
                    shutil.copy2(src, dest / src.name)
            return True
        except OSError as e:
            print(f"[JSONManager] Export error: {e}")
            return False
