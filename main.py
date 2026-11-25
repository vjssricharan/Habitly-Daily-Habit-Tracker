import sys
import os
import ctypes
import traceback
import logging

# Suppress external library startup banners
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

# Ensure all sub-packages are importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Global Logging & Exception Handling ─────────────────────────────────────────
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_error.log")
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format="%(asctime)s [%(levelname)s] %(message)s"
)


def handle_global_exception(exc_type, exc_value, exc_traceback):
    """Log unhandled global exceptions and alert the user if possible."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    err_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    logging.error("Unhandled Exception:\n%s", err_msg)
    try:
        from tkinter import messagebox
        messagebox.showerror(
            "Unexpected Error",
            f"An unexpected error occurred:\n\n{exc_value}\n\nDetails have been logged to app_error.log."
        )
    except Exception:
        pass


sys.excepthook = handle_global_exception

print("[Habitly] Starting Daily Habit Tracker...")

import customtkinter as ctk
from datetime import date

# ── Core Managers ──────────────────────────────────────────────────────────────
from storage.json_manager import JSONManager
from core.habit_tracker import HabitTracker
from core.streak_manager import StreakManager
from core.progress_calculator import ProgressCalculator
from core.notification_manager import NotificationManager

# ── GUI Pages (Dashboard is loaded immediately; others lazy-loaded on demand) ───
from gui.dashboard import DashboardFrame

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, COLOR_PRIMARY, COLOR_PRIMARY_HOVER,
    COLOR_PRIMARY_SOFT, SIDEBAR_BG, SIDEBAR_BORDER, SIDEBAR_HOVER,
    SIDEBAR_ACTIVE_BG, SIDEBAR_ACTIVE_TEXT, TEXT_MAIN, TEXT_MUTED,
    TEXT_FAINT, TEXT_WHITE, set_active_accent
)

WINDOW_W = 1200
WINDOW_H = 780
MIN_W    = 1050
MIN_H    = 680


class _PageDict(dict):
    """Dictionary that lazily loads and instantiates GUI pages on first access."""

    def __init__(self, app, page_classes):
        super().__init__()
        self.app = app
        self.page_classes = page_classes

    def __getitem__(self, key):
        if key not in self and key in self.page_classes:
            self._instantiate_page(key)
        return super().__getitem__(key)

    def get(self, key, default=None):
        if key not in self and key in self.page_classes:
            self._instantiate_page(key)
        return super().get(key, default)

    def _instantiate_page(self, key):
        cls_or_loader = self.page_classes[key]
        if callable(cls_or_loader) and not isinstance(cls_or_loader, type):
            cls = cls_or_loader()
        else:
            cls = cls_or_loader
        frame = cls(self.app, app=self.app)
        frame.grid(row=0, column=1, sticky="nsew")
        frame.grid_remove()
        self[key] = frame


class App(ctk.CTk):
    """Root application window."""

    def __init__(self):
        super().__init__()

        # Log Tkinter event callback exceptions gracefully
        self.report_callback_exception = self._on_callback_exception

        # ── Database & Settings Initialisation ──────────────────────────────────
        self.db = JSONManager()
        settings = self.db.load_settings()

        saved_theme = settings.get("theme", "light")
        saved_accent = settings.get("accent_key", "Emerald")
        set_active_accent(saved_accent)
        ctk.set_appearance_mode(saved_theme)
        ctk.set_default_color_theme("green")

        self.title("Habitly — Daily Habit Tracker")
        self.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.minsize(MIN_W, MIN_H)
        self.configure(fg_color=BG_MAIN)

        self._midnight_after_id = None
        self.lbl_habits_badge = None

        try:
            icon_path = os.path.join(os.path.dirname(__file__), "assets", "icons", "app.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except Exception:
            pass

        # ── Core Managers ──────────────────────────────────────────────────────
        self.habit_tracker        = HabitTracker(self.db)
        self.streak_manager       = StreakManager(self.db)
        self.progress_calculator  = ProgressCalculator(self.db)
        self.notification_manager = NotificationManager(self.db, self)

        self._startup()

        self._build_layout()
        self._build_sidebar()
        self._build_pages()

        self._active_page = None
        self.show_page("dashboard")

        self.notification_manager.start()
        self._schedule_midnight_check()

        self._first_run_after_id = self.after(400, self._check_first_run)

        # Global Shortcuts (bound directly to root window; CTk disallows bind_all)
        for seq, callback in [
            ("<Control-r>", self.refresh_active_page),
            ("<Control-R>", self.refresh_active_page),
            ("<Control-f>", self._focus_dashboard_search),
            ("<Control-F>", self._focus_dashboard_search),
        ]:
            try:
                self.bind(seq, lambda e, cb=callback: cb())
            except Exception:
                pass

    def _focus_dashboard_search(self):
        """Focus the search bar on the dashboard page."""
        self.show_page("dashboard")
        dash = self._pages.get("dashboard")
        if dash and hasattr(dash, "_focus_search"):
            dash._focus_search()
        return "break"

    def _on_callback_exception(self, exc, val, tb):
        """Handle exceptions raised inside Tkinter event callbacks."""
        err_msg = "".join(traceback.format_exception(exc, val, tb))
        logging.error("Tkinter Callback Exception:\n%s", err_msg)
        try:
            from tkinter import messagebox
            messagebox.showerror(
                "Application Error",
                f"An error occurred during an operation:\n\n{val}\n\nDetails logged to app_error.log."
            )
        except Exception:
            pass

    def update_badges(self):
        """Update navigation badge counters dynamically (e.g. after adding/deleting habits)."""
        if self.lbl_habits_badge and self.lbl_habits_badge.winfo_exists():
            active_count = len(self.habit_tracker.get_active_habits())
            self.lbl_habits_badge.configure(text=str(active_count))

    def refresh_active_page(self):
        """Refresh whichever page is currently displayed."""
        self.update_badges()
        page = self._pages.get(self._active_page)
        if page and hasattr(page, "refresh"):
            page.refresh()

    def apply_theme_and_accent(self, theme_mode: str, accent_key: str):
        """Dynamically apply theme mode (Light/Dark) and accent color scheme."""
        theme.set_active_accent(accent_key)
        ctk.set_appearance_mode(theme_mode.lower())

        self.db.set_setting("theme", theme_mode.lower())
        self.db.set_setting("accent_key", accent_key)

        # Update sidebar brand logo text color
        if hasattr(self, "lbl_brand_name"):
            self.lbl_brand_name.configure(text_color=theme.COLOR_PRIMARY)

        # Refresh sidebar active button styling
        if self._active_page and self._active_page in self._nav_buttons:
            frame, btn = self._nav_buttons[self._active_page]
            frame.configure(fg_color=theme.SIDEBAR_ACTIVE_BG)
            btn.configure(text_color=theme.SIDEBAR_ACTIVE_TEXT)

        # Update habit badge color if it exists
        if hasattr(self, "lbl_habits_badge") and self.lbl_habits_badge and self.lbl_habits_badge.winfo_exists():
            self.lbl_habits_badge.configure(text_color=theme.COLOR_PRIMARY)
        if hasattr(self, "badge_f") and self.badge_f and self.badge_f.winfo_exists():
            self.badge_f.configure(fg_color=theme.COLOR_PRIMARY_SOFT)

        # Refresh current page
        self.refresh_active_page()

    def _startup(self):
        self.habit_tracker.update_streaks()
        self.habit_tracker.initialize_today()

    def _build_layout(self):
        self.grid_columnconfigure(0, weight=0)  # Sidebar
        self.grid_columnconfigure(1, weight=1)  # Main View
        self.grid_rowconfigure(0, weight=1)

    # ── Sidebar Navigation ─────────────────────────────────────────────────────

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self, fg_color=SIDEBAR_BG, corner_radius=0, width=224,
            border_width=1, border_color=CARD_BORDER
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.pack_propagate(False)

        # ── Brand Header (Modern Minimalist Donezo Style) ───────────────────────
        brand_f = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_f.pack(fill="x", padx=20, pady=(24, 18))

        brand_row = ctk.CTkFrame(brand_f, fg_color="transparent")
        brand_row.pack(anchor="w")

        ctk.CTkLabel(brand_row, text="🌱", font=ctk.CTkFont(size=22)).pack(side="left", padx=(0, 10))

        brand_text = ctk.CTkFrame(brand_row, fg_color="transparent")
        brand_text.pack(side="left")
        self.lbl_brand_name = ctk.CTkLabel(
            brand_text, text="Habitly", font=ctk.CTkFont("Segoe UI", 20, "bold"),
            text_color=theme.COLOR_PRIMARY
        )
        self.lbl_brand_name.pack(anchor="w")
        ctk.CTkLabel(
            brand_text, text="Daily Habit Tracker", font=ctk.CTkFont("Segoe UI", 9, "bold"),
            text_color=TEXT_MUTED
        ).pack(anchor="w")

        # ── Navigation Items ───────────────────────────────────────────────────
        self._nav_buttons = {}

        # Group 1: MENU
        self._add_sidebar_group_label("MENU")

        menu_items = [
            ("dashboard",     "⊞", "Dashboard", None),
            ("habits",        "☑", "Tasks & Habits", "badge"),
            ("calendar",      "📅", "Calendar", None),
            ("statistics",    "📊", "Analytics", None),
            ("notifications", "🔔", "Reminders", None),
        ]
        for key, icon, label, badge in menu_items:
            self._create_sidebar_btn(key, icon, label, badge)

        # Group 2: GENERAL
        self._add_sidebar_group_label("GENERAL")

        general_items = [
            ("settings", "⚙️", "Settings", None),
        ]
        for key, icon, label, badge in general_items:
            self._create_sidebar_btn(key, icon, label, badge)

        # ── Sidebar Bottom Footer ──────────────────────────────────────────────
        ctk.CTkLabel(
            self.sidebar, text="Habitly v1.0",
            font=ctk.CTkFont("Segoe UI", 9),
            text_color=TEXT_FAINT
        ).pack(side="bottom", pady=16)

    def _add_sidebar_group_label(self, title: str):
        ctk.CTkLabel(
            self.sidebar, text=title, font=ctk.CTkFont("Segoe UI", 10, "bold"),
            text_color=TEXT_FAINT, anchor="w"
        ).pack(fill="x", padx=22, pady=(14, 4))

    def _create_sidebar_btn(self, page_key: str, icon: str, label: str, badge_type=None):
        btn_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=42, corner_radius=12)
        btn_frame.pack(fill="x", padx=12, pady=2)
        btn_frame.pack_propagate(False)

        btn = ctk.CTkButton(
            btn_frame, text=f"  {icon}   {label}", anchor="w",
            font=ctk.CTkFont("Segoe UI", 12),
            fg_color="transparent", hover_color=SIDEBAR_HOVER,
            text_color=TEXT_MUTED, corner_radius=12, height=42,
            command=lambda k=page_key: self.show_page(k)
        )
        btn.pack(side="left", fill="both", expand=True)

        if badge_type == "badge":
            badge_f = ctk.CTkFrame(btn_frame, fg_color=COLOR_PRIMARY_SOFT, corner_radius=8, width=28, height=20)
            badge_f.pack(side="right", padx=(0, 8), pady=11)
            badge_f.pack_propagate(False)
            self.badge_f = badge_f
            all_h = len(self.habit_tracker.get_active_habits())
            self.lbl_habits_badge = ctk.CTkLabel(
                badge_f, text=str(all_h), font=ctk.CTkFont("Segoe UI", 9, "bold"), text_color=COLOR_PRIMARY
            )
            self.lbl_habits_badge.place(relx=0.5, rely=0.5, anchor="center")

        self._nav_buttons[page_key] = (btn_frame, btn)

    # ── Page Management ────────────────────────────────────────────────────────

    def _build_pages(self):
        page_classes = {
            "dashboard":     DashboardFrame,
            "habits":        lambda: __import__("gui.habit_manager", fromlist=["HabitManagerFrame"]).HabitManagerFrame,
            "statistics":    lambda: __import__("gui.statistics", fromlist=["StatisticsFrame"]).StatisticsFrame,
            "calendar":      lambda: __import__("gui.calendar_view", fromlist=["CalendarFrame"]).CalendarFrame,
            "notifications": lambda: __import__("gui.notifications_view", fromlist=["NotificationsFrame"]).NotificationsFrame,
            "settings":      lambda: __import__("gui.settings", fromlist=["SettingsFrame"]).SettingsFrame,
        }
        self._pages = _PageDict(self, page_classes)
        # Pre-instantiate the main dashboard page so it is immediately ready
        dash = DashboardFrame(self, app=self)
        dash.grid(row=0, column=1, sticky="nsew")
        self._pages["dashboard"] = dash

    def show_page(self, page_key: str):
        # Fast path if already on target page: simply refresh without geometry churn
        if self._active_page == page_key:
            page = self._pages.get(page_key)
            if page and hasattr(page, "refresh"):
                page.refresh()
            return
        for key, (frame, btn) in self._nav_buttons.items():
            if key == page_key:
                frame.configure(fg_color=SIDEBAR_ACTIVE_BG)
                btn.configure(
                    fg_color="transparent",
                    text_color=SIDEBAR_ACTIVE_TEXT,
                    font=ctk.CTkFont("Segoe UI", 12, "bold")
                )
            else:
                frame.configure(fg_color="transparent")
                btn.configure(
                    fg_color="transparent",
                    text_color=TEXT_MUTED,
                    font=ctk.CTkFont("Segoe UI", 12)
                )

        # Unmap inactive pages from geometry manager to eliminate resize lag
        for key, p in list(self._pages.items()):
            if key != page_key:
                p.grid_remove()

        page = self._pages.get(page_key)
        if page:
            page.grid(row=0, column=1, sticky="nsew")
            if hasattr(page, "refresh"):
                page.refresh()
            page.tkraise()

        self._active_page = page_key

    # ── Daily Polling & Shutdown ───────────────────────────────────────────────

    def _schedule_midnight_check(self):
        self._last_date = date.today().isoformat()
        self._midnight_poll()

    def _midnight_poll(self):
        today_str = date.today().isoformat()
        if today_str != self._last_date:
            self._last_date = today_str
            self.habit_tracker.update_streaks()
            self.habit_tracker.initialize_today()
            if self._active_page == "dashboard":
                self._pages["dashboard"].refresh()

        self._midnight_after_id = self.after(60_000, self._midnight_poll)

    def on_closing(self):
        if hasattr(self, "_first_run_after_id") and self._first_run_after_id is not None:
            try:
                self.after_cancel(self._first_run_after_id)
            except Exception:
                pass
            self._first_run_after_id = None
        if self._midnight_after_id is not None:
            try:
                self.after_cancel(self._midnight_after_id)
            except Exception:
                pass
        self.notification_manager.stop()
        self.destroy()

    def reset_all_data(self):
        """Reset all data to empty/new state and trigger onboarding name dialog."""
        from tkinter import messagebox
        if messagebox.askyesno(
            "Clear & Reset All Data",
            "Are you sure you want to reset all data?\n\n"
            "• All habits will be deleted.\n"
            "• All streak and progress history will be cleared.\n"
            "• Your username will be reset.\n\n"
            "The app will restart from the beginning with the onboarding setup.",
            icon="warning"
        ):
            self.db.reset_database()
            self.habit_tracker._load()
            self.update_badges()
            self.show_page("dashboard")
            self._check_first_run()

    # ── First-run Welcome Dialog ───────────────────────────────────────────────

    def _check_first_run(self):
        settings = self.db.load_settings()
        if settings.get("first_run", True):
            WelcomeDialog(self, self.db, on_complete=self._on_name_saved)

    def _on_name_saved(self, name: str):
        if "dashboard" in self._pages:
            self._pages["dashboard"].refresh()


# ─────────────────────────────────────────────────────────────────────────────
class WelcomeDialog(ctk.CTkToplevel):
    """Clean onboarding dialog matching the Donezo style."""

    def __init__(self, parent, db, on_complete):
        super().__init__(parent)
        self.db          = db
        self.on_complete = on_complete

        self.title("Welcome to Habitly")
        self.geometry("440x510")
        self.resizable(False, False)
        self.configure(fg_color=BG_MAIN)
        self.grab_set()
        self.transient(parent)

        self._build()
        self._center_on(parent)
        self.after(100, self.name_entry.focus)

    def _center_on(self, parent):
        self.update_idletasks()
        pw, ph = parent.winfo_width(), parent.winfo_height()
        px, py = parent.winfo_x(), parent.winfo_y()
        w,  h  = self.winfo_width(), self.winfo_height()
        self.geometry(f"+{px + (pw - w)//2}+{py + (ph - h)//2}")

    def _build(self):
        # White card body
        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=20,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="both", expand=True, padx=20, pady=20)

        # Brand Emblem
        ctk.CTkLabel(card, text="🌱", font=ctk.CTkFont(size=44)).pack(pady=(24, 8))

        ctk.CTkLabel(card, text="Welcome to Habitly", font=ctk.CTkFont("Segoe UI", 22, "bold"), text_color=TEXT_MAIN).pack()
        ctk.CTkLabel(card, text="Plan, prioritize, and accomplish your habits.", font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT_MUTED).pack(pady=(2, 24))

        ctk.CTkLabel(card, text="What should we call you?", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=TEXT_MAIN).pack(anchor="w", padx=32, pady=(0, 6))

        self.name_entry = ctk.CTkEntry(
            card, placeholder_text="Enter your full name...",
            width=320, height=44, corner_radius=12,
            font=ctk.CTkFont("Segoe UI", 13),
            border_color=CARD_BORDER, border_width=1, fg_color="#F9FAFB", text_color=TEXT_MAIN
        )
        self.name_entry.pack(padx=32, pady=(0, 20))
        self.name_entry.bind("<Return>", lambda e: self._submit())

        ctk.CTkButton(
            card, text="Get Started  →", width=320, height=44,
            fg_color=COLOR_PRIMARY, hover_color=COLOR_PRIMARY_HOVER,
            font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=TEXT_WHITE,
            corner_radius=22, command=self._submit
        ).pack(padx=32, pady=(0, 16))

        ctk.CTkLabel(card, text="You can customize your profile anytime in Settings", font=ctk.CTkFont("Segoe UI", 9), text_color=TEXT_FAINT).pack()

    def _submit(self):
        name = self.name_entry.get().strip()
        if not name:
            self.name_entry.configure(border_color="#EF4444")
            self.after(600, lambda: self.name_entry.configure(border_color=CARD_BORDER))
            return
        self.db.set_setting("user_name", name)
        self.db.set_setting("first_run", False)
        self.on_complete(name)
        self.destroy()


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
