"""
gui/notifications_view.py
-------------------------
The Reminders & Notifications management page.
"""

from datetime import date
import customtkinter as ctk

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, TEXT_MAIN, TEXT_MUTED,
    TEXT_FAINT, TEXT_WHITE, COLOR_SUCCESS_BG, COLOR_SUCCESS_TEXT,
    PILL_BG_SUBTLE, PILL_BG_MUTED
)


class NotificationsFrame(ctk.CTkFrame):
    """The Reminders & Notifications management page."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_body()
        self.refresh()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=68,
                           border_width=1, border_color=CARD_BORDER)
        hdr.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(hdr, text="Reminders & Notifications",
                     font=ctk.CTkFont("Segoe UI", 22, "bold"),
                     text_color=TEXT_MAIN).pack(side="left", padx=28, pady=16)

    def _build_body(self):
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self.scroll_frame.grid(row=1, column=0, sticky="nsew", padx=28, pady=20)
        self.scroll_frame.grid_columnconfigure(0, weight=1)
        self.content_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True)
        self._bind_smooth_scroll()

    def _bind_smooth_scroll(self):
        def _on_mousewheel(event):
            try:
                if hasattr(self.scroll_frame, "_parent_canvas") and self.scroll_frame._parent_canvas.winfo_exists():
                    y1, y2 = self.scroll_frame._parent_canvas.yview()
                    if y1 <= 0.0 and event.delta > 0:
                        return "break"
                    if y2 >= 1.0 and event.delta < 0:
                        return "break"
                    units = int(-1 * (event.delta / 60)) if event.delta else 0
                    if units != 0:
                        self.scroll_frame._parent_canvas.yview_scroll(units, "units")
                    return "break"
            except Exception:
                pass
        self.scroll_frame.bind("<MouseWheel>", _on_mousewheel)
        if hasattr(self.scroll_frame, "_parent_canvas"):
            self.scroll_frame._parent_canvas.bind("<MouseWheel>", _on_mousewheel)
        self.content_frame.bind("<MouseWheel>", _on_mousewheel)
        self._on_mousewheel_fn = _on_mousewheel

    def _bind_mousewheel_recursive(self, widget):
        if not hasattr(self, "_on_mousewheel_fn"):
            return
        try:
            widget.bind("<MouseWheel>", self._on_mousewheel_fn, add="+")
        except Exception:
            pass
        for child in widget.winfo_children():
            self._bind_mousewheel_recursive(child)

    def refresh(self):
        for w in self.content_frame.winfo_children():
            w.destroy()

        settings = self.app.db.load_settings()
        self._build_toggles(settings)
        self._build_reminder_list()
        self._build_test_button()
        self._build_limitation_note()
        self._bind_mousewheel_recursive(self.content_frame)

    def _build_toggles(self, settings: dict):
        card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(card, text="Notification Preferences",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=20, pady=(16, 10))

        primary = theme.get_primary_color()

        notif_var = ctk.BooleanVar(value=settings.get("notifications_enabled", True))
        row1 = ctk.CTkFrame(card, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=8)
        ctk.CTkLabel(row1, text="Desktop Toast Notifications",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT_MAIN).pack(side="left")
        ctk.CTkSwitch(row1, text="", variable=notif_var, onvalue=True, offvalue=False,
                      progress_color=primary,
                      command=lambda: self.app.db.set_setting("notifications_enabled", notif_var.get())
                      ).pack(side="right")

        sound_var = ctk.BooleanVar(value=settings.get("sounds_enabled", True))
        row2 = ctk.CTkFrame(card, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=(8, 16))
        ctk.CTkLabel(row2, text="Audio Cues & Completion Chimes",
                     font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT_MAIN).pack(side="left")
        ctk.CTkSwitch(row2, text="", variable=sound_var, onvalue=True, offvalue=False,
                      progress_color=primary,
                      command=lambda: self.app.db.set_setting("sounds_enabled", sound_var.get())
                      ).pack(side="right")

    def _build_reminder_list(self):
        habits = self.app.habit_tracker.get_active_habits()
        reminders = [h for h in habits if h.get("reminder_time")]

        card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(card, text="Scheduled Habit Reminders",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=20, pady=(16, 10))

        if not reminders:
            ctk.CTkLabel(card,
                         text="No reminder times configured.\nEdit any habit to assign a daily reminder time.",
                         font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED,
                         justify="left").pack(anchor="w", padx=20, pady=(0, 16))
            return

        for h in reminders:
            today_name = date.today().strftime("%A")
            fires_today = today_name in h.get("scheduled_days", [])
            badge_bg = COLOR_SUCCESS_BG if fires_today else PILL_BG_MUTED
            badge_fg = COLOR_SUCCESS_TEXT if fires_today else TEXT_FAINT
            badge_text = "Fires Today" if fires_today else "Not today"

            row_f = ctk.CTkFrame(card, fg_color=PILL_BG_SUBTLE, corner_radius=12,
                                 border_width=1, border_color=CARD_BORDER)
            row_f.pack(fill="x", padx=16, pady=4)
            row_f.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(row_f, text="⏰", font=ctk.CTkFont(size=14)).grid(row=0, column=0, padx=(12, 8), pady=12)

            info = ctk.CTkFrame(row_f, fg_color="transparent")
            info.grid(row=0, column=1, sticky="w", pady=10)
            ctk.CTkLabel(info, text=f"{h['reminder_time']}  •  {h['name']}",
                         font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=TEXT_MAIN).pack(anchor="w")

            sched_days = h.get("scheduled_days", [])
            if len(sched_days) == 7:
                days_str = "Every day"
            elif len(sched_days) > 4:
                days_str = f"{', '.join([d[:3] for d in sched_days[:4]])}..."
            else:
                days_str = ", ".join([d[:3] for d in sched_days])

            ctk.CTkLabel(info, text=f"Days: {days_str}",
                         font=ctk.CTkFont("Segoe UI", 10), text_color=TEXT_MUTED).pack(anchor="w")

            pill = ctk.CTkFrame(row_f, fg_color=badge_bg, corner_radius=8)
            pill.grid(row=0, column=2, padx=14, pady=10)
            ctk.CTkLabel(pill, text=badge_text, font=ctk.CTkFont("Segoe UI", 9, "bold"),
                         text_color=badge_fg).pack(padx=8, pady=3)

        ctk.CTkFrame(card, height=10, fg_color="transparent").pack()

    def _build_test_button(self):
        card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(card, text="Diagnostics & Audio Test",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=20, pady=(16, 4))
        ctk.CTkLabel(card, text="Verify desktop banner and Pygame sound effects.",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", padx=20)

        ctk.CTkButton(card, text="🔔 Send Test Notification", width=180, height=36, corner_radius=18,
                      fg_color=theme.get_primary_color(), hover_color=theme.get_primary_hover(),
                      text_color=TEXT_WHITE, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                      command=self.app.notification_manager.test_notification
                      ).pack(anchor="w", padx=20, pady=(12, 16))

    def _build_limitation_note(self):
        card = ctk.CTkFrame(self.content_frame, fg_color=theme.get_primary_soft(), corner_radius=14)
        card.pack(fill="x", pady=(0, 20))
        ctk.CTkLabel(card,
                     text="ℹ️  Reminders are triggered locally while the desktop app is running in the background.",
                     font=ctk.CTkFont("Segoe UI", 11),
                     text_color=theme.get_primary_color(), justify="left").pack(padx=20, pady=14, anchor="w")
