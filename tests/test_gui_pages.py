"""
tests/test_gui_pages.py
-----------------------
Headless UI tests verifying that all CustomTkinter frames, pages,
event callbacks, navigation, and theme changes initialize and execute
without unhandled exceptions or attribute errors.
"""

import os
import unittest
import tempfile
from pathlib import Path
from datetime import date

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from storage.json_manager import JSONManager
from main import App


class TestGUIPages(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.data_dir = Path(cls.temp_dir.name)

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def setUp(self):
        # Instantiate App with isolated temporary database
        self.app = App()
        self.app.withdraw()  # keep window hidden during automated testing
        self.app.db = JSONManager(data_dir=self.data_dir)
        self.app.habit_tracker.db = self.app.db
        self.app.streak_manager.db = self.app.db
        self.app.progress_calculator.db = self.app.db
        self.app.notification_manager.db = self.app.db
        self.app.update_idletasks()

    def tearDown(self):
        try:
            self.app.on_closing()
        except Exception:
            try:
                self.app.destroy()
            except Exception:
                pass

    def test_app_initialization(self):
        """App initializes with expected defaults and title."""
        self.assertIn("Habitly", self.app.title())
        self.assertIsNotNone(self.app.habit_tracker)
        self.assertIsNotNone(self.app.progress_calculator)

    def test_all_pages_switch_and_refresh(self):
        """Every page in the sidebar can be loaded and refreshed cleanly."""
        pages = ["dashboard", "habits", "calendar", "statistics", "notifications", "settings"]
        for p in pages:
            self.app.show_page(p)
            self.app.update_idletasks()
            self.assertEqual(self.app._active_page, p)
            # Verify the page frame exists and has a refresh method
            page_frame = self.app._pages.get(p)
            self.assertIsNotNone(page_frame)
            self.assertTrue(hasattr(page_frame, "refresh"))
            # Calling refresh should run without errors
            page_frame.refresh()
            self.app.update_idletasks()

    def test_theme_and_accent_switching(self):
        """Theme mode and accent switches apply cleanly to GUI."""
        self.app.apply_theme_and_accent("Dark", "Teal")
        self.app.update_idletasks()
        self.app.apply_theme_and_accent("Light", "Emerald")
        self.app.update_idletasks()

    def test_habit_manager_form_lifecycle(self):
        """Habit manager form can open and close cleanly."""
        self.app.show_page("habits")
        hm = self.app._pages.get("habits")
        self.assertIsNotNone(hm)
        hm.open_add_form()
        self.assertTrue(hm._form_visible)
        hm._close_form()
        self.assertFalse(hm._form_visible)

    def test_calendar_navigation(self):
        """Calendar view can navigate previous and next months."""
        self.app.show_page("calendar")
        cal = self.app._pages.get("calendar")
        self.assertIsNotNone(cal)
        cal._prev_month()
        self.app.update_idletasks()
        cal._next_month()
        self.app.update_idletasks()

    def test_statistics_rendering(self):
        """Statistics charts and summary cards render cleanly."""
        self.app.show_page("statistics")
        stats = self.app._pages.get("statistics")
        self.assertIsNotNone(stats)
        self.assertIn("today", stats._stat_value_labels)
        stats.refresh()
        self.app.update_idletasks()

    def test_global_shortcuts(self):
        """Keyboard shortcuts and search focus execute cleanly."""
        self.app.refresh_active_page()
        res = self.app._focus_dashboard_search()
        self.assertEqual(res, "break")


if __name__ == "__main__":
    unittest.main()
