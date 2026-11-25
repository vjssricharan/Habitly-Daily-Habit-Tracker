"""
core/notification_manager.py
-----------------------------
Schedules habit reminders and fires desktop notifications + sounds.

Design:
  - Uses tkinter root.after() to poll every 60 seconds (no extra threads).
  - Deduplicates notifications with a "notified_today" dict in settings.json.
  - Automatically cleans obsolete past-date entries on startup and date rollover.
  - Mitigates timer drift by checking missed minutes since last poll.
  - Sounds are played via pygame (falls back to winsound on Windows).
  - Desktop toasts use plyer (falls back to non-blocking logging in background).
"""

import os
import sys
from datetime import datetime, date, timedelta
from pathlib import Path
import tkinter as tk

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

# Optional sound support — gracefully degrade if pygame not installed
try:
    import pygame
    _PYGAME_OK = True
except ImportError:
    _PYGAME_OK = False

# Windows built-in sound fallback
_WINSOUND_OK = False
if sys.platform == "win32":
    try:
        import winsound
        _WINSOUND_OK = True
    except ImportError:
        pass

# Optional desktop notifications — gracefully degrade
try:
    from plyer import notification as _plyer_notify
    _PLYER_OK = True
except ImportError:
    _PLYER_OK = False

from storage.json_manager import JSONManager

BASE_DIR   = Path(__file__).resolve().parent.parent
SOUNDS_DIR = BASE_DIR / "assets" / "sounds"

SOUND_FILES = {
    "complete":    SOUNDS_DIR / "complete.wav",
    "reminder":    SOUNDS_DIR / "reminder.wav",
    "achievement": SOUNDS_DIR / "achievement.wav",
}

POLL_INTERVAL_MS = 60_000   # check reminders every 60 seconds


def normalize_time(time_str: str) -> str:
    """Normalize a time string to 'HH:MM' (24-hour). Returns '' if invalid."""
    if not time_str:
        return ""
    clean = time_str.strip()
    parts = clean.split(":")
    if len(parts) == 2:
        try:
            h = int(parts[0])
            m = int(parts[1])
            if 0 <= h <= 23 and 0 <= m <= 59:
                return f"{h:02d}:{m:02d}"
        except ValueError:
            pass
    return ""


class NotificationManager:
    """Manages habit reminders and notification sounds."""

    def __init__(self, json_manager: JSONManager, root: tk.Misc | None = None):
        self.db   = json_manager
        self.root = root            # tkinter root window (for .after() calls)
        self._last_check_date = date.today().isoformat()
        self._last_check_datetime = None
        self._after_id = None

        # Clean any stale past-date notifications on startup
        self._prune_notified_today()

    def _prune_notified_today(self):
        """Remove records from past dates so settings.json does not grow indefinitely."""
        settings = self.db.load_settings()
        notified = settings.get("notified_today", {})
        if not isinstance(notified, dict):
            self.db.set_setting("notified_today", {})
            return

        today_str = date.today().isoformat()
        # Retain only entries matching today's date format '_YYYY-MM-DD_'
        pruned = {k: v for k, v in notified.items() if f"_{today_str}_" in k}
        if len(pruned) != len(notified):
            self.db.set_setting("notified_today", pruned)

    # ── Sound ─────────────────────────────────────────────────────────────────

    def play_sound(self, sound_key: str = "complete"):
        """
        Play a WAV file identified by *sound_key* (complete/reminder/achievement).
        Silently falls back to pygame synthesis or Windows system beep.
        """
        settings = self.db.load_settings()
        if not settings.get("sounds_enabled", True):
            return

        if not _PYGAME_OK:
            # Fallback for Windows without pygame
            if _WINSOUND_OK:
                try:
                    freq = {"complete": 880, "reminder": 660, "achievement": 1046}.get(sound_key, 880)
                    winsound.Beep(freq, 200)
                except Exception:
                    pass
            return

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        except Exception:
            pass

        path = SOUND_FILES.get(sound_key)
        if path is None or not path.exists():
            self._play_beep(sound_key)
            return

        try:
            sound = pygame.mixer.Sound(str(path))
            sound.play()
        except Exception:
            self._play_beep(sound_key)

    def _play_beep(self, sound_key: str):
        """Generate a short beep tone via pygame with no WAV file needed."""
        if not _PYGAME_OK:
            return
        try:
            import array, math
            freq = {"complete": 880, "reminder": 660, "achievement": 1046}.get(sound_key, 880)
            rate = 22050
            dur = 0.25        # seconds
            n = int(rate * dur)
            buf = array.array("h", [
                int(32767 * math.sin(2 * math.pi * freq * i / rate)) for i in range(n)
            ])
            sound = pygame.mixer.Sound(buffer=buf)
            sound.play()
        except Exception:
            pass

    # ── Desktop notifications ─────────────────────────────────────────────────

    def send_desktop_notification(self, title: str, message: str, modal_fallback: bool = False):
        """
        Send a native OS toast notification via plyer (if available).
        Uses non-blocking logging for background reminders to avoid UI freezing.
        """
        settings = self.db.load_settings()
        if not settings.get("notifications_enabled", True):
            return

        if _PLYER_OK:
            try:
                _plyer_notify.notify(
                    title=title,
                    message=message,
                    app_name="Daily Habit Tracker",
                    timeout=8,
                )
                return
            except Exception:
                pass

        if modal_fallback:
            try:
                import tkinter.messagebox as mb
                mb.showinfo(title, message)
                return
            except Exception:
                pass

        # Non-blocking background log fallback
        print(f"[Notification] {title}: {message}")

    # ── Reminder polling loop ─────────────────────────────────────────────────

    def start(self):
        """Begin the polling loop. Call once after the main window is ready."""
        if self._after_id is not None or self.root is None:
            return
        self._check_reminders()

    def stop(self):
        """Cancel the polling loop (call on app close)."""
        if self._after_id is not None:
            try:
                if self.root:
                    self.root.after_cancel(self._after_id)
            except Exception:
                pass
            finally:
                self._after_id = None

    def _check_reminders(self):
        """
        Called every POLL_INTERVAL_MS milliseconds by tkinter's event loop.
        Checks whether any habit reminder is due and fires it if so.
        Mitigates timer drift by tracking missed minutes since last poll.
        """
        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        current_time_str = now.strftime("%H:%M")

        # Midnight reset: clear the "already notified" set for a new day
        if today_str != self._last_check_date:
            self._last_check_date = today_str
            self.db.set_setting("notified_today", {})

        # Compute due minutes covering any small timer drift (up to 15 min window)
        due_minutes = {current_time_str}
        if self._last_check_datetime and self._last_check_datetime.date() == now.date():
            delta_sec = (now - self._last_check_datetime).total_seconds()
            if 60 < delta_sec <= 900:
                steps = int(delta_sec // 60)
                for step in range(1, steps + 1):
                    missed = self._last_check_datetime + timedelta(minutes=step)
                    due_minutes.add(missed.strftime("%H:%M"))

        self._last_check_datetime = now

        settings = self.db.load_settings()
        notified_today = settings.get("notified_today", {})
        if not isinstance(notified_today, dict):
            notified_today = {}

        habits = self.db.load_habits()
        day_name = now.strftime("%A")
        notifications_changed = False

        for habit in habits:
            if not habit.get("is_active", True):
                continue
            if day_name not in habit.get("scheduled_days", []):
                continue
            raw_reminder = habit.get("reminder_time", "")
            reminder = normalize_time(raw_reminder)
            if not reminder or reminder not in due_minutes:
                continue

            hid = habit.get("id", "")
            key = f"{hid}_{today_str}_{reminder}"
            if key in notified_today:
                continue

            # Fire the reminder
            habit_name = habit.get("name", "Habit")
            desc = habit.get("description", "")
            body = f"Time for: {habit_name}" + (f"\n{desc}" if desc else "")
            self.send_desktop_notification(
                title="⏰ Habit Reminder",
                message=body,
                modal_fallback=False
            )
            self.play_sound("reminder")

            notified_today[key] = True
            notifications_changed = True

        if notifications_changed:
            self.db.set_setting("notified_today", notified_today)

        # Schedule next poll if root exists
        if self.root is not None:
            self._after_id = self.root.after(POLL_INTERVAL_MS, self._check_reminders)

    # ── Manual trigger & Milestones ───────────────────────────────────────────

    def check_and_notify_milestone(self, habit_name: str, streak: int) -> bool:
        """
        Check if streak hits a milestone (3, 7, 15, 30, 60, 100) and notify.
        Returns True if a milestone was reached.
        """
        from core.streak_manager import StreakManager
        sm = StreakManager(self.db)
        milestone = sm.check_milestone(streak)
        if milestone:
            msg = sm.get_milestone_message(milestone)
            self.notify_milestone(habit_name, milestone, msg)
            return True
        return False

    def notify_completion(self, habit_name: str = "", all_done: bool = False, streak: int = 0):
        """Call this when a habit is marked complete."""
        milestone_hit = False
        if streak > 0 and habit_name:
            milestone_hit = self.check_and_notify_milestone(habit_name, streak)

        if all_done:
            self.send_desktop_notification(
                "🎉 All Done!",
                "You completed ALL your habits for today! Amazing work!",
                modal_fallback=False
            )
            self.play_sound("achievement")
        elif not milestone_hit:
            self.play_sound("complete")

    def notify_milestone(self, habit_name: str, streak: int, message: str):
        """Call this when a streak milestone is reached."""
        self.send_desktop_notification(
            f"🔥 Streak Milestone — {habit_name}",
            message,
            modal_fallback=False
        )
        self.play_sound("achievement")

    def test_notification(self):
        """Used by the Settings page to test that notifications are working."""
        self.send_desktop_notification(
            "✅ Test Notification",
            "Notifications are working correctly!",
            modal_fallback=True
        )
        self.play_sound("reminder")
