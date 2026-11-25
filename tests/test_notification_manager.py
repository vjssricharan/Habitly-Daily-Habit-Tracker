"""
tests/test_notification_manager.py
----------------------------------
Unit tests for core/notification_manager.py (NotificationManager).
Tests time normalization, deduplication pruning, timer drift handling,
milestone notification triggers, and non-blocking fallbacks.
"""

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from storage.json_manager import JSONManager
from core.notification_manager import NotificationManager, normalize_time


class TestNotificationManager(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp_dir.name)
        self.db = JSONManager(data_dir=self.data_dir)
        # Initialize NotificationManager with root=None (headless)
        self.nm = NotificationManager(self.db, root=None)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_normalize_time(self):
        """normalize_time strictly validates and normalizes 24-hour HH:MM strings."""
        self.assertEqual(normalize_time("7:05"), "07:05")
        self.assertEqual(normalize_time("07:05"), "07:05")
        self.assertEqual(normalize_time("12:00"), "12:00")
        self.assertEqual(normalize_time("23:59"), "23:59")
        self.assertEqual(normalize_time("00:00"), "00:00")
        self.assertEqual(normalize_time("24:00"), "")
        self.assertEqual(normalize_time("12:60"), "")
        self.assertEqual(normalize_time(""), "")
        self.assertEqual(normalize_time(None), "")
        self.assertEqual(normalize_time("abc"), "")

    def test_prune_notified_today_cleans_past_dates(self):
        """Past-date notification keys in settings are pruned to prevent unbounded file growth."""
        today_str = date.today().isoformat()
        stale_data = {
            f"h1_2020-01-01_08:00": True,
            f"h2_2025-12-31_19:00": True,
            f"h3_{today_str}_09:30": True,
        }
        self.db.set_setting("notified_today", stale_data)

        # Trigger pruning
        self.nm._prune_notified_today()

        notified = self.db.get_setting("notified_today", {})
        self.assertEqual(len(notified), 1)
        self.assertIn(f"h3_{today_str}_09:30", notified)
        self.assertNotIn("h1_2020-01-01_08:00", notified)

    def test_milestone_notification_trigger(self):
        """Milestones (3, 7, 15, 30, 60, 100) trigger milestone notifications."""
        notifications_sent = []

        def fake_notify(title, message, **kwargs):
            notifications_sent.append((title, message))

        self.nm.send_desktop_notification = fake_notify

        # 3-day milestone should fire
        fired_3 = self.nm.check_and_notify_milestone("Meditation", 3)
        self.assertTrue(fired_3)
        self.assertEqual(len(notifications_sent), 1)
        self.assertIn("3-Day", notifications_sent[0][1])

        # 4-day (non-milestone) should not fire
        fired_4 = self.nm.check_and_notify_milestone("Meditation", 4)
        self.assertFalse(fired_4)
        self.assertEqual(len(notifications_sent), 1)

        # 7-day milestone should fire
        fired_7 = self.nm.check_and_notify_milestone("Meditation", 7)
        self.assertTrue(fired_7)
        self.assertEqual(len(notifications_sent), 2)

    def test_notify_completion_all_done(self):
        """notify_completion sends special congratulations when all habits are complete."""
        notifications_sent = []

        def fake_notify(title, message, **kwargs):
            notifications_sent.append((title, message))

        self.nm.send_desktop_notification = fake_notify

        self.nm.notify_completion("Reading", all_done=True, streak=5)
        self.assertEqual(len(notifications_sent), 1)
        self.assertIn("All Done", notifications_sent[0][0])

    def test_manual_test_notification(self):
        """test_notification triggers a test toast without crashing."""
        notifications_sent = []

        def fake_notify(title, message, modal_fallback=False):
            notifications_sent.append((title, message))

        self.nm.send_desktop_notification = fake_notify
        self.nm.test_notification()
        self.assertEqual(len(notifications_sent), 1)
        self.assertIn("Test", notifications_sent[0][0])

    def test_audio_disabled_silences_playback(self):
        """When sounds_enabled is False, play_sound exits immediately."""
        self.db.set_setting("sounds_enabled", False)
        # Should not raise exception
        self.nm.play_sound("complete")
        self.nm.play_sound("reminder")
        self.nm.play_sound("achievement")


if __name__ == "__main__":
    unittest.main()
