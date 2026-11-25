"""
gui/dashboard.py
----------------
Modern executive dashboard matching the Donezo design aesthetic.
Optimized for high-performance rendering, zero-flicker in-place updates,
flattened widget hierarchy, and debounced canvas redraws.
"""

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, COLOR_SUCCESS_BG,
    COLOR_SUCCESS_TEXT, TEXT_MAIN, TEXT_MUTED,
    TEXT_FAINT, TEXT_WHITE, CATEGORY_COLORS,
    PILL_BG_SUBTLE, PILL_BG_MUTED, PILL_HOVER_MUTED,
    COLOR_PENDING_BG, COLOR_PENDING_TEXT, COLOR_MISSED_BG, COLOR_MISSED_TEXT
)


class DashboardFrame(ctk.CTkFrame):
    """Modern executive dashboard matching the Donezo design aesthetic."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app

        # Timer state
        self._timer_seconds = 25 * 60  # 25 min default
        self._timer_running = False
        self._timer_after_id = None

        # Redraw debouncing & caching state
        self._last_bar_geom = None
        self._bar_timer = None
        self._last_gauge_geom = None
        self._gauge_timer = None
        self._current_gauge_pct = 0
        self._last_accent = None
        self._last_theme_mode = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_top_nav()
        self._build_scroll_area()
        self._build_static_layout()
        self.bind("<Destroy>", self._on_destroy)

    def _focus_search(self):
        """Focus the top search bar entry."""
        if hasattr(self, "search_entry") and self.search_entry.winfo_exists():
            self.search_entry.focus_set()
            return "break"

    def _on_destroy(self, event=None):
        """Cancel running timer callbacks upon widget destruction."""
        if event is not None and getattr(event, "widget", None) != self:
            return
        if self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

        if self._bar_timer:
            try:
                self.after_cancel(self._bar_timer)
            except Exception:
                pass
            self._bar_timer = None

        if self._gauge_timer:
            try:
                self.after_cancel(self._gauge_timer)
            except Exception:
                pass
            self._gauge_timer = None

    # ── Top Navigation Bar ─────────────────────────────────────────────────────

    def _build_top_nav(self):
        self.top_bar = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=64)
        self.top_bar.grid(row=0, column=0, sticky="ew")
        self.top_bar.grid_propagate(False)
        self.top_bar.grid_columnconfigure(1, weight=1)

        # Search Bar Pill
        search_pill = ctk.CTkFrame(self.top_bar, fg_color=PILL_BG_SUBTLE, corner_radius=20,
                                   border_width=1, border_color=CARD_BORDER, height=40)
        search_pill.grid(row=0, column=0, padx=(24, 0), pady=12, sticky="w")
        search_pill.pack_propagate(False)

        ctk.CTkLabel(search_pill, text="🔍", font=ctk.CTkFont(size=13),
                     text_color=TEXT_MUTED).pack(side="left", padx=(12, 6))

        self.search_entry = ctk.CTkEntry(
            search_pill, placeholder_text="Search habit...",
            font=ctk.CTkFont("Segoe UI", 12),
            fg_color="transparent", border_width=0, text_color=TEXT_MAIN,
            width=220, height=36
        )
        self.search_entry.pack(side="left", fill="both", expand=True)
        self.search_entry.bind("<Return>", lambda e: self._on_search())

        shortcut_lbl = ctk.CTkFrame(search_pill, fg_color=PILL_BG_MUTED, corner_radius=6)
        shortcut_lbl.pack(side="right", padx=(0, 10), pady=7)
        ctk.CTkLabel(shortcut_lbl, text="Ctrl+F", font=ctk.CTkFont("Segoe UI", 10, "bold"),
                     text_color=TEXT_FAINT).pack(padx=6, pady=1)

        # Right Action Buttons & User Profile
        right_container = ctk.CTkFrame(self.top_bar, fg_color="transparent")
        right_container.grid(row=0, column=2, padx=(0, 24), pady=12, sticky="e")

        self.btn_bell = ctk.CTkButton(
            right_container, text="🔔 Reminders", width=120, height=38, corner_radius=19,
            fg_color=theme.get_primary_soft(), hover_color=PILL_HOVER_MUTED,
            border_width=1, border_color=CARD_BORDER,
            text_color=theme.get_primary_color(),
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=lambda: self.app.show_page("notifications")
        )
        self.btn_bell.pack(side="left", padx=(0, 12))

        # Profile Pill with Initials Avatar
        self.profile_pill = ctk.CTkFrame(
            right_container, fg_color=PILL_BG_SUBTLE, corner_radius=20,
            border_width=1, border_color=CARD_BORDER, height=44, cursor="hand2"
        )
        self.profile_pill.pack(side="left")

        self.avatar_frame = ctk.CTkFrame(self.profile_pill, width=34, height=34, corner_radius=17,
                                         fg_color=theme.get_primary_color(), cursor="hand2")
        self.avatar_frame.pack(side="left", padx=(5, 8), pady=4)
        self.avatar_frame.pack_propagate(False)

        self.lbl_avatar = ctk.CTkLabel(
            self.avatar_frame, text="JS",
            font=ctk.CTkFont("Segoe UI", 12, "bold"),
            text_color=TEXT_WHITE, cursor="hand2"
        )
        self.lbl_avatar.place(relx=0.5, rely=0.5, anchor="center")

        user_info = ctk.CTkFrame(self.profile_pill, fg_color="transparent", cursor="hand2")
        user_info.pack(side="left", padx=(0, 14), pady=4)

        self.lbl_user_name = ctk.CTkLabel(
            user_info, text="Student", font=ctk.CTkFont("Segoe UI", 12, "bold"),
            text_color=TEXT_MAIN, anchor="w", cursor="hand2"
        )
        self.lbl_user_name.pack(anchor="w")

        self.lbl_user_sub = ctk.CTkLabel(
            user_info, text="● Edit Profile & Theme ▾", font=ctk.CTkFont("Segoe UI", 9, "bold"),
            text_color="#059669", anchor="w", cursor="hand2"
        )
        self.lbl_user_sub.pack(anchor="w")

        for w in (self.profile_pill, self.avatar_frame, self.lbl_avatar, user_info, self.lbl_user_name, self.lbl_user_sub):
            w.bind("<Button-1>", lambda e: self._open_profile_appearance_dialog())

    # ── Scroll Area Setup ──────────────────────────────────────────────────────

    def _build_scroll_area(self):
        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self.scroll.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        self.scroll.grid_columnconfigure(0, weight=1)
        self.content_container = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.content_container.pack(fill="both", expand=True)

        self._bind_smooth_scroll()

    def _bind_smooth_scroll(self):
        """Improve scrolling smoothness and prevent mousewheel freeze over child widgets."""
        def _on_mousewheel(event):
            try:
                if hasattr(self.scroll, "_parent_canvas") and self.scroll._parent_canvas.winfo_exists():
                    y1, y2 = self.scroll._parent_canvas.yview()
                    if y1 <= 0.0 and event.delta > 0:
                        return "break"
                    if y2 >= 1.0 and event.delta < 0:
                        return "break"
                    units = int(-1 * (event.delta / 60)) if event.delta else 0
                    if units != 0:
                        self.scroll._parent_canvas.yview_scroll(units, "units")
                    return "break"
            except Exception:
                pass

        self.scroll.bind("<MouseWheel>", _on_mousewheel)
        if hasattr(self.scroll, "_parent_canvas"):
            self.scroll._parent_canvas.bind("<MouseWheel>", _on_mousewheel)
        self.content_container.bind("<MouseWheel>", _on_mousewheel)
        self._on_mousewheel_fn = _on_mousewheel

    def _bind_mousewheel_recursive(self, widget):
        """Ensure child cards and canvas elements propagate mousewheel smoothly."""
        if not hasattr(self, "_on_mousewheel_fn"):
            return
        try:
            widget.bind("<MouseWheel>", self._on_mousewheel_fn, add="+")
        except Exception:
            pass
        for child in widget.winfo_children():
            self._bind_mousewheel_recursive(child)

    # ── Static Persistent Layout (Created Once) ────────────────────────────────

    def _build_static_layout(self):
        """Construct the persistent dashboard layout once to eliminate recreation lag."""
        self._build_header_row()
        self._build_yesterday_banner()
        self._build_kpi_cards()
        self._build_middle_section()
        self._build_bottom_section()
        self._bind_mousewheel_recursive(self.content_container)

    # ── Header with Title and Action Buttons ───────────────────────────────────

    def _build_header_row(self):
        primary = theme.get_primary_color()
        primary_hover = theme.get_primary_hover()

        header_f = ctk.CTkFrame(self.content_container, fg_color="transparent")
        header_f.pack(fill="x", padx=28, pady=(24, 16))
        header_f.grid_columnconfigure(0, weight=1)

        self.lbl_welcome_title = ctk.CTkLabel(
            header_f, text="Welcome back! 👋",
            font=ctk.CTkFont("Segoe UI", 26, "bold"),
            text_color=TEXT_MAIN
        )
        self.lbl_welcome_title.grid(row=0, column=0, sticky="w")

        self.lbl_welcome_sub = ctk.CTkLabel(
            header_f, text="Plan, prioritize, and accomplish your habits with ease.",
            font=ctk.CTkFont("Segoe UI", 12),
            text_color=TEXT_MUTED
        )
        self.lbl_welcome_sub.grid(row=1, column=0, sticky="w", pady=(3, 0))

        btn_box = ctk.CTkFrame(header_f, fg_color="transparent")
        btn_box.grid(row=0, column=1, rowspan=2, sticky="e")

        self.btn_add = ctk.CTkButton(
            btn_box, text="+ Add Habit",
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            fg_color=primary, hover_color=primary_hover,
            text_color=TEXT_WHITE, corner_radius=20, height=40, width=130,
            command=self._on_add_habit
        )
        self.btn_add.pack(side="left", padx=(0, 10))

        self.btn_refresh = ctk.CTkButton(
            btn_box, text="↻ Refresh (Ctrl+R)",
            font=ctk.CTkFont("Segoe UI", 12, "bold"),
            fg_color=CARD_BG, hover_color=PILL_BG_SUBTLE,
            text_color=TEXT_MAIN, corner_radius=20, height=40, width=140,
            border_width=1, border_color=CARD_BORDER,
            command=self.refresh
        )
        self.btn_refresh.pack(side="left", padx=(0, 10))

        self.btn_clear = ctk.CTkButton(
            btn_box, text="🗑 Clear Data",
            font=ctk.CTkFont("Segoe UI", 12, "bold"),
            fg_color=COLOR_MISSED_BG, hover_color=COLOR_MISSED_BG,
            text_color=COLOR_MISSED_TEXT, corner_radius=20, height=40, width=110,
            command=self.app.reset_all_data
        )
        self.btn_clear.pack(side="left")

    # ── Yesterday Summary Banner ───────────────────────────────────────────────

    def _build_yesterday_banner(self):
        self.yesterday_card = ctk.CTkFrame(
            self.content_container, fg_color=CARD_BG, corner_radius=16,
            border_width=1, border_color=CARD_BORDER
        )
        # Flattened internal structure: grid directly into yesterday_card
        self.yesterday_card.grid_columnconfigure(0, weight=1)

        self.lbl_yesterday_title = ctk.CTkLabel(
            self.yesterday_card, text="📋 Yesterday's Summary",
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            text_color=theme.get_primary_color()
        )
        self.lbl_yesterday_title.grid(row=0, column=0, sticky="w", padx=20, pady=(14, 4))

        self.yesterday_badge = ctk.CTkFrame(self.yesterday_card, fg_color=COLOR_SUCCESS_BG, corner_radius=10)
        self.yesterday_badge.grid(row=0, column=1, sticky="e", padx=20, pady=(14, 4))

        self.lbl_yesterday_badge = ctk.CTkLabel(
            self.yesterday_badge, text="",
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            text_color=COLOR_SUCCESS_TEXT
        )
        self.lbl_yesterday_badge.pack(padx=10, pady=4)

        self.lbl_yesterday_verdict = ctk.CTkLabel(
            self.yesterday_card, text="",
            font=ctk.CTkFont("Segoe UI", 11),
            text_color=TEXT_MUTED
        )
        self.lbl_yesterday_verdict.grid(row=1, column=0, columnspan=2, sticky="w", padx=20, pady=(0, 14))

    def _update_yesterday_banner(self):
        yesterday = date.today() - timedelta(days=1)
        y_prog = self.app.progress_calculator.get_daily_progress(yesterday)
        if y_prog["scheduled"] == 0:
            if self.yesterday_card.winfo_ismapped():
                self.yesterday_card.pack_forget()
            return

        report = self.app.progress_calculator.get_end_of_day_report(yesterday)
        pct = report["percentage"]

        self.lbl_yesterday_title.configure(
            text=f"📋 Yesterday's Summary ({yesterday.strftime('%A, %B %d')})",
            text_color=theme.get_primary_color()
        )

        if pct >= 80:
            badge_bg, badge_fg = COLOR_SUCCESS_BG, COLOR_SUCCESS_TEXT
        elif pct >= 40:
            badge_bg, badge_fg = COLOR_PENDING_BG, COLOR_PENDING_TEXT
        else:
            badge_bg, badge_fg = COLOR_MISSED_BG, COLOR_MISSED_TEXT

        self.yesterday_badge.configure(fg_color=badge_bg)
        self.lbl_yesterday_badge.configure(
            text=f"Completed {report['completed']}/{report['scheduled']} habits ({pct:.0f}%)",
            text_color=badge_fg
        )
        self.lbl_yesterday_verdict.configure(text=f"{report['verdict']}")

        if not self.yesterday_card.winfo_ismapped():
            self.yesterday_card.pack(fill="x", padx=28, pady=(0, 16), before=self.cards_row)

    # ── Top 4 KPI Metrics Row (Flattened Hierarchy) ────────────────────────────

    def _build_kpi_cards(self):
        self.cards_row = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.cards_row.pack(fill="x", padx=28, pady=(0, 20))
        for i in range(4):
            self.cards_row.grid_columnconfigure(i, weight=1)

        # Card 1: Total Habits (Primary accent color)
        self.kpi_c1, self.kpi_c1_val, self.kpi_c1_badge_lbl, self.kpi_c1_title = self._make_kpi_card(
            self.cards_row, 0, "Total Habits", is_primary=True
        )

        # Card 2: Completed Today
        self.kpi_c2, self.kpi_c2_val, self.kpi_c2_badge_lbl, _ = self._make_kpi_card(
            self.cards_row, 1, "Completed Today", is_primary=False
        )

        # Card 3: Active Streaks
        self.kpi_c3, self.kpi_c3_val, self.kpi_c3_badge_lbl, _ = self._make_kpi_card(
            self.cards_row, 2, "Active Streaks", is_primary=False
        )

        # Card 4: Pending Habits
        self.kpi_c4, self.kpi_c4_val, self.kpi_c4_badge_lbl, _ = self._make_kpi_card(
            self.cards_row, 3, "Pending Habits", is_primary=False
        )

    def _make_kpi_card(self, parent, col, title, is_primary=False):
        """Create a flattened KPI card without intermediate transparent CTkFrames."""
        card = ctk.CTkFrame(
            parent,
            fg_color=theme.get_primary_color() if is_primary else CARD_BG,
            corner_radius=18,
            border_width=0 if is_primary else 1,
            border_color=CARD_BORDER,
            height=135
        )
        card.grid(row=0, column=col, sticky="ew", padx=(0, 8) if col == 0 else (8 if col < 3 else (8, 0)))
        card.grid_propagate(False)
        card.grid_columnconfigure(0, weight=1)

        title_col = theme.get_accent_mint() if is_primary else TEXT_MUTED
        lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont("Segoe UI", 12, "bold"),
                                 text_color=title_col)
        lbl_title.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 0))

        arrow = self._make_arrow_icon(card, is_dark=is_primary)
        arrow.grid(row=0, column=1, sticky="e", padx=16, pady=(14, 0))

        val_col = TEXT_WHITE if is_primary else TEXT_MAIN
        lbl_val = ctk.CTkLabel(card, text="0", font=ctk.CTkFont("Segoe UI", 34, "bold"),
                               text_color=val_col)
        lbl_val.grid(row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 4))

        badge_bg = ("#0A3325", "#061A13") if is_primary else PILL_BG_MUTED
        badge_f = ctk.CTkFrame(card, fg_color=badge_bg, corner_radius=12)
        badge_f.grid(row=2, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))

        badge_col = "#A7F3D0" if is_primary else TEXT_MUTED
        lbl_badge = ctk.CTkLabel(badge_f, text="", font=ctk.CTkFont("Segoe UI", 10),
                                 text_color=badge_col)
        lbl_badge.pack(padx=8, pady=3)

        return card, lbl_val, lbl_badge, lbl_title

    def _make_arrow_icon(self, parent, is_dark=False):
        f = ctk.CTkFrame(
            parent, width=26, height=26, corner_radius=13,
            fg_color="#0A3526" if is_dark else PILL_BG_MUTED,
            border_width=0 if is_dark else 1,
            border_color=CARD_BORDER
        )
        f.pack_propagate(False)
        ctk.CTkLabel(f, text="↗", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_WHITE if is_dark else TEXT_MAIN).place(relx=0.5, rely=0.5, anchor="center")
        return f

    def _update_kpi_cards(self, progress: dict):
        """Update KPI values in-place without widget teardown."""
        streaks = self.app.streak_manager.get_all_streaks()
        top_streak = streaks[0]["current_streak"] if streaks else 0
        all_habits = self.app.habit_tracker.get_all_habits()
        total_habits = len(all_habits)

        self.kpi_c1_val.configure(text=str(total_habits))
        self.kpi_c1_badge_lbl.configure(text=f"📊 {total_habits} active habit{'s' if total_habits != 1 else ''}")

        self.kpi_c2_val.configure(text=str(progress["completed"]))
        self.kpi_c2_badge_lbl.configure(text=f"🎯 {progress['percentage']:.0f}% daily success rate")

        self.kpi_c3_val.configure(text=str(top_streak))
        self.kpi_c3_badge_lbl.configure(text="🔥 Consecutive consistency")

        self.kpi_c4_val.configure(text=str(progress["pending"]))
        self.kpi_c4_badge_lbl.configure(text="⏳ On track for today")

    # ── Middle Row: Analytics + Reminders + Today's Habits ────────────────────

    def _build_middle_section(self):
        self.mid_row = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.mid_row.pack(fill="x", padx=28, pady=(0, 20))
        self.mid_row.grid_columnconfigure(0, weight=4)
        self.mid_row.grid_columnconfigure(1, weight=3)
        self.mid_row.grid_columnconfigure(2, weight=4)
        self.mid_row.grid_rowconfigure(0, weight=1)

        self._build_pill_bar_analytics(self.mid_row)
        self._build_reminder_card(self.mid_row)
        self._build_today_checklist(self.mid_row)

    # ── Pill-Shaped Weekly Bar Chart ───────────────────────────────────────────

    def _build_pill_bar_analytics(self, parent):
        self.bar_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=18,
                                     border_width=1, border_color=CARD_BORDER, height=270)
        self.bar_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.bar_card.pack_propagate(False)

        ctk.CTkLabel(self.bar_card, text="Habit Analytics",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=18, pady=(16, 8))

        is_dark = (ctk.get_appearance_mode().lower() == "dark")
        canvas_bg = "#1E293B" if is_dark else "#FFFFFF"
        self.canvas_bars = tk.Canvas(self.bar_card, bg=canvas_bg, highlightthickness=0, height=190)
        self.canvas_bars.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.canvas_bars.bind("<Configure>", self._on_bars_configure)

    def _on_bars_configure(self, event=None):
        """Debounce resize redraws so the canvas only redraws smoothly after resizing settles."""
        if event and (event.width <= 10 or event.height <= 10):
            return
        if self._bar_timer is not None:
            try:
                self.after_cancel(self._bar_timer)
            except Exception:
                pass
        self._bar_timer = self.after(30, lambda: self._draw_bars(force=False))

    def _draw_bars(self, force=False):
        """Draw weekly progress capsules with geometry debouncing and data caching."""
        try:
            if not hasattr(self, "canvas_bars") or not self.canvas_bars.winfo_exists():
                return
        except Exception:
            return

        w = self.canvas_bars.winfo_width()
        h = self.canvas_bars.winfo_height()
        if w <= 10 or h <= 10:
            self.after_idle(lambda: self._draw_bars(force=True))
            return

        is_dark_now = (ctk.get_appearance_mode().lower() == "dark")
        current_accent = theme.get_active_accent_key()

        # Check if redraw is genuinely necessary
        if not force and self._last_bar_geom == (w, h, is_dark_now, current_accent):
            return

        self._last_bar_geom = (w, h, is_dark_now, current_accent)

        target_bg = "#1E293B" if is_dark_now else "#FFFFFF"
        try:
            if self.canvas_bars.cget("bg") != target_bg:
                self.canvas_bars.configure(bg=target_bg)
        except Exception:
            pass

        try:
            self.canvas_bars.delete("all")
        except Exception:
            return

        weekly = getattr(self, "_cached_weekly", None)
        if not weekly:
            weekly = self.app.progress_calculator.get_weekly_progress()
            self._cached_weekly = weekly
        primary = theme.get_primary_color()
        accent = theme.get_accent_mint()

        bar_count = len(weekly)
        bar_w = min(36, max(24, int((w - 60) / 10)))
        spacing = max(10, min(24, int((w - bar_count * bar_w) / (bar_count + 1))))
        total_group_w = bar_count * bar_w + (bar_count - 1) * spacing
        start_x = max(10, int((w - total_group_w) / 2))

        bottom_y = h - 26
        max_bar_h = max(30, h - 55)

        track_fill = "#334155" if is_dark_now else "#F3F4F6"
        hatch_line = "#475569" if is_dark_now else "#E5E7EB"

        for i, d in enumerate(weekly):
            pct = d["percentage"]
            x = start_x + i * (bar_w + spacing)
            bar_h = max(18, int((pct / 100.0) * max_bar_h)) if pct > 0 else 18
            top_y = bottom_y - bar_h

            is_today = (i == (bar_count - 1))
            has_activity = (pct > 0)

            self._draw_capsule(self.canvas_bars, x, bottom_y - max_bar_h, x + bar_w, bottom_y,
                               fill=track_fill, outline="")

            if has_activity:
                fill_col = primary if is_today else accent
                self._draw_capsule(self.canvas_bars, x, top_y, x + bar_w, bottom_y,
                                   fill=fill_col, outline="")

                if is_today or pct >= 70:
                    tip_y = max(4, top_y - 18)
                    tip_bg = "#334155" if is_dark_now else "#F3F4F6"
                    tip_bdr = "#475569" if is_dark_now else "#E5E7EB"
                    tip_txt = "#F8FAFC" if is_dark_now else "#374151"
                    self.canvas_bars.create_rectangle(x - 4, tip_y, x + bar_w + 4, tip_y + 14,
                                                     fill=tip_bg, outline=tip_bdr, width=1)
                    self.canvas_bars.create_text(x + bar_w / 2, tip_y + 7,
                                                 text=f"{pct:.0f}%", fill=tip_txt,
                                                 font=("Segoe UI", 7, "bold"))
            else:
                for line_y in range(int(bottom_y - max_bar_h), int(bottom_y), 6):
                    self.canvas_bars.create_line(x + 4, line_y, x + bar_w - 4, line_y + 4,
                                                 fill=hatch_line, width=1)

            lbl_color = primary if is_today else ("#94A3B8" if is_dark_now else "#9CA3AF")
            lbl_font = ("Segoe UI", 9, "bold" if is_today else "normal")
            self.canvas_bars.create_text(x + bar_w / 2, bottom_y + 14,
                                         text=d["day_label"][:1], fill=lbl_color, font=lbl_font)

    def _draw_capsule(self, canvas, x1, y1, x2, y2, fill, outline=""):
        r = (x2 - x1) / 2
        if (y2 - y1) <= 2 * r:
            canvas.create_oval(x1, y1, x2, y2, fill=fill, outline=outline)
            return
        canvas.create_oval(x1, y1, x2, y1 + 2 * r, fill=fill, outline=outline)
        canvas.create_oval(x1, y2 - 2 * r, x2, y2, fill=fill, outline=outline)
        canvas.create_rectangle(x1, y1 + r, x2, y2 - r, fill=fill, outline=outline)

    # ── Reminders Card ────────────────────────────────────────────────────────

    def _build_reminder_card(self, parent):
        self.remind_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=18,
                                        border_width=1, border_color=CARD_BORDER, height=270)
        self.remind_card.grid(row=0, column=1, sticky="nsew", padx=8)
        self.remind_card.pack_propagate(False)

        ctk.CTkLabel(self.remind_card, text="Reminders", font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=18, pady=(16, 4))

        self.lbl_remind_name = ctk.CTkLabel(
            self.remind_card, text="",
            font=ctk.CTkFont("Segoe UI", 16, "bold"),
            text_color=TEXT_MAIN, wraplength=210, justify="left"
        )
        self.lbl_remind_name.pack(anchor="w", padx=18, pady=(18, 2))

        self.lbl_remind_time = ctk.CTkLabel(
            self.remind_card, text="",
            font=ctk.CTkFont("Segoe UI", 11),
            text_color=TEXT_MUTED
        )
        self.lbl_remind_time.pack(anchor="w", padx=18, pady=(0, 24))

        self.btn_remind_action = ctk.CTkButton(
            self.remind_card, text="✓ Mark as Complete", font=ctk.CTkFont("Segoe UI", 12, "bold"),
            corner_radius=20, height=44
        )
        self.btn_remind_action.pack(fill="x", padx=18, pady=(0, 16), side="bottom")

        self.lbl_remind_empty = ctk.CTkLabel(
            self.remind_card, text="No habits scheduled.",
            font=ctk.CTkFont("Segoe UI", 12),
            text_color=TEXT_MUTED
        )

    def _update_reminders_card(self, progress: dict):
        pending_habits = [h for h in progress["habits"] if not h["completed"]]
        target_habit = None
        for h in pending_habits:
            if h.get("reminder_time"):
                target_habit = h
                break
        if not target_habit and pending_habits:
            target_habit = pending_habits[0]
        elif not target_habit and progress["habits"]:
            target_habit = progress["habits"][0]

        if target_habit:
            if self.lbl_remind_empty.winfo_ismapped():
                self.lbl_remind_empty.pack_forget()

            name = target_habit["name"]
            r_time = target_habit.get("reminder_time", "07:00")
            is_done = target_habit["completed"]

            self.lbl_remind_name.configure(text=name)
            self.lbl_remind_time.configure(text=f"Time: {r_time} • {target_habit.get('category', 'Daily')}")

            if not self.lbl_remind_name.winfo_ismapped():
                self.lbl_remind_name.pack(anchor="w", padx=18, pady=(18, 2))
                self.lbl_remind_time.pack(anchor="w", padx=18, pady=(0, 24))
                self.btn_remind_action.pack(fill="x", padx=18, pady=(0, 16), side="bottom")

            btn_text = "✓ Completed Today" if is_done else "✓ Mark as Complete"
            primary = theme.get_primary_color()
            primary_hover = theme.get_primary_hover()
            btn_bg = PILL_BG_MUTED if is_done else primary
            btn_fg = TEXT_MUTED if is_done else TEXT_WHITE
            btn_hover = PILL_HOVER_MUTED if is_done else primary_hover

            self.btn_remind_action.configure(
                text=btn_text, fg_color=btn_bg, hover_color=btn_hover, text_color=btn_fg,
                command=lambda hid=target_habit["id"], done=not is_done: self._toggle_habit(hid, done)
            )
        else:
            if self.lbl_remind_name.winfo_ismapped():
                self.lbl_remind_name.pack_forget()
                self.lbl_remind_time.pack_forget()
                self.btn_remind_action.pack_forget()
            if not self.lbl_remind_empty.winfo_ismapped():
                self.lbl_remind_empty.pack(expand=True)

    # ── Today's Habits Checklist ──────────────────────────────────────────────

    def _build_today_checklist(self, parent):
        self.today_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=18,
                                       border_width=1, border_color=CARD_BORDER, height=270)
        self.today_card.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        self.today_card.pack_propagate(False)

        top = ctk.CTkFrame(self.today_card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 8))

        ctk.CTkLabel(top, text="Today's Habits", font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        btn_new = ctk.CTkButton(
            top, text="+ New", font=ctk.CTkFont("Segoe UI", 11, "bold"),
            fg_color=PILL_BG_SUBTLE, hover_color=PILL_BG_MUTED, text_color=TEXT_MAIN,
            corner_radius=12, height=26, width=54,
            border_width=1, border_color=CARD_BORDER,
            command=self._on_add_habit
        )
        btn_new.pack(side="right")

        self.today_list_f = ctk.CTkFrame(self.today_card, fg_color="transparent")
        self.today_list_f.pack(fill="both", expand=True, padx=8, pady=(0, 10))

    def _update_today_checklist(self, progress: dict):
        """Re-render only the 5 mini habit rows without disturbing the parent frame."""
        for w in self.today_list_f.winfo_children():
            w.destroy()

        habits = progress["habits"]
        if not habits:
            ctk.CTkLabel(self.today_list_f, text="No habits for today!\nClick + New to add one.",
                         font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED
                         ).pack(pady=40)
            return

        for h in habits[:5]:
            self._make_mini_habit_row(self.today_list_f, h)
        self._bind_mousewheel_recursive(self.today_list_f)

    def _make_mini_habit_row(self, parent, habit: dict):
        """Flattened habit row: grid labels directly into row frame without 'info' CTkFrame."""
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4, padx=4)
        row.grid_columnconfigure(1, weight=1)

        cat = habit.get("category", "Other")
        cat_info = CATEGORY_COLORS.get(cat, CATEGORY_COLORS["Other"])
        done = habit["completed"]

        icon_f = ctk.CTkFrame(row, width=32, height=32, corner_radius=8, fg_color=cat_info["bg"])
        icon_f.grid(row=0, column=0, rowspan=2, padx=(0, 8), pady=2)
        icon_f.pack_propagate(False)
        ctk.CTkLabel(icon_f, text=cat_info["icon"], font=ctk.CTkFont(size=14)).place(relx=0.5, rely=0.5, anchor="center")

        name_text = habit["name"][:22]
        ctk.CTkLabel(row, text=name_text,
                     font=ctk.CTkFont("Segoe UI", 11, "bold" if not done else "normal"),
                     text_color=TEXT_MAIN if not done else TEXT_FAINT).grid(row=0, column=1, sticky="w")

        due_text = f"Due: Today • {habit.get('reminder_time', 'Anytime')}"
        ctk.CTkLabel(row, text=due_text, font=ctk.CTkFont("Segoe UI", 9),
                     text_color=TEXT_FAINT).grid(row=1, column=1, sticky="w")

        primary = theme.get_primary_color()
        toggle_btn = ctk.CTkButton(
            row, text="✓" if done else "○", width=28, height=28, corner_radius=14,
            fg_color=theme.get_accent_bg() if done else PILL_BG_MUTED,
            hover_color=theme.get_primary_soft(),
            text_color=primary if done else TEXT_MUTED,
            font=ctk.CTkFont("Segoe UI", 12, "bold"),
            command=lambda hid=habit["id"], d=not done: self._toggle_habit(hid, d)
        )
        toggle_btn.grid(row=0, column=2, rowspan=2, padx=(4, 0))

    # ── Bottom Section: Milestones + Arc Progress + Focus Timer ─────────────────

    def _build_bottom_section(self):
        self.bot_row = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.bot_row.pack(fill="x", padx=28, pady=(0, 24))
        self.bot_row.grid_columnconfigure(0, weight=4)
        self.bot_row.grid_columnconfigure(1, weight=3)
        self.bot_row.grid_columnconfigure(2, weight=4)
        self.bot_row.grid_rowconfigure(0, weight=1)

        self._build_streak_milestones(self.bot_row)
        self._build_arc_gauge(self.bot_row)
        self._build_focus_timer(self.bot_row)

    # ── Streak Milestones & Achievements (Persistent Rows) ────────────────────

    def _build_streak_milestones(self, parent):
        self.ms_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=18,
                                    border_width=1, border_color=CARD_BORDER, height=270)
        self.ms_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.ms_card.pack_propagate(False)

        top = ctk.CTkFrame(self.ms_card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkLabel(top, text="🏆 Streak Milestones", font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        self.ms_badge_f = ctk.CTkFrame(top, fg_color=theme.get_primary_soft(), corner_radius=10)
        self.ms_badge_f.pack(side="right")
        self.lbl_ms_badge = ctk.CTkLabel(self.ms_badge_f, text="0/4 Badges", font=ctk.CTkFont("Segoe UI", 10, "bold"),
                                         text_color=theme.get_primary_color())
        self.lbl_ms_badge.pack(padx=8, pady=3)

        self.ms_banner = ctk.CTkFrame(self.ms_card, fg_color=PILL_BG_SUBTLE, corner_radius=10, height=36)
        self.ms_banner.pack(fill="x", padx=14, pady=(0, 8))
        self.ms_banner.pack_propagate(False)

        self.lbl_ms_banner = ctk.CTkLabel(
            self.ms_banner, text="🔥 Current Streak: 0 Days   •   ⭐ Best Streak: 0 Days",
            font=ctk.CTkFont("Segoe UI", 10, "bold"), text_color=TEXT_MAIN
        )
        self.lbl_ms_banner.place(relx=0.5, rely=0.5, anchor="center")

        self.ms_list_f = ctk.CTkFrame(self.ms_card, fg_color="transparent")
        self.ms_list_f.pack(fill="both", expand=True, padx=8, pady=(0, 10))

        # Pre-build the 4 milestone rows to eliminate destruction & reconstruction
        self._milestone_defs = [
            (3,  "🥉", "3-Day Starter",    "Habit Kickstart"),
            (7,  "🥈", "7-Day Consistent", "Consistency Champ"),
            (15, "🥇", "15-Day Builder",   "Routine Master"),
            (30, "👑", "30-Day Legend",    "Unstoppable")
        ]
        self._milestone_widgets = []

        for target_days, icon, title, desc in self._milestone_defs:
            m_row = ctk.CTkFrame(self.ms_list_f, fg_color="transparent")
            m_row.pack(fill="x", pady=3, padx=4)
            m_row.grid_columnconfigure(1, weight=1)

            icon_f = ctk.CTkFrame(m_row, width=32, height=32, corner_radius=16, fg_color=PILL_BG_MUTED)
            icon_f.grid(row=0, column=0, rowspan=2, padx=(0, 8))
            icon_f.pack_propagate(False)
            ctk.CTkLabel(icon_f, text=icon, font=ctk.CTkFont(size=14)).place(relx=0.5, rely=0.5, anchor="center")

            lbl_title = ctk.CTkLabel(m_row, text=title, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                                     text_color=TEXT_MUTED)
            lbl_title.grid(row=0, column=1, sticky="w")

            ctk.CTkLabel(m_row, text=desc, font=ctk.CTkFont("Segoe UI", 9),
                         text_color=TEXT_FAINT).grid(row=1, column=1, sticky="w")

            status_f = ctk.CTkFrame(m_row, fg_color=PILL_BG_MUTED, corner_radius=10)
            status_f.grid(row=0, column=2, rowspan=2, padx=(4, 0))

            status_lbl = ctk.CTkLabel(status_f, text="0d", font=ctk.CTkFont("Segoe UI", 9, "bold"),
                                      text_color=TEXT_FAINT)
            status_lbl.pack(padx=8, pady=3)

            self._milestone_widgets.append({
                "target_days": target_days,
                "icon_f": icon_f,
                "title_lbl": lbl_title,
                "status_f": status_f,
                "status_lbl": status_lbl
            })

    def _update_milestones(self, progress: dict):
        """Update milestone completion statuses in-place."""
        all_streaks = self.app.streak_manager.get_all_streaks()
        best_streak = all_streaks[0]["current_streak"] if all_streaks else 0
        longest_streak = max([s.get("longest_streak", 0) for s in all_streaks] or [0])
        effective_best = max(best_streak, longest_streak)

        unlocked_count = sum(1 for m in self._milestone_defs if effective_best >= m[0])
        self.lbl_ms_badge.configure(text=f"{unlocked_count}/4 Badges")
        self.lbl_ms_banner.configure(
            text=f"🔥 Current Streak: {best_streak} Days   •   ⭐ Best Streak: {effective_best} Days"
        )

        for mw in self._milestone_widgets:
            target_days = mw["target_days"]
            is_unlocked = (effective_best >= target_days)
            if is_unlocked:
                mw["icon_f"].configure(fg_color=COLOR_SUCCESS_BG)
                mw["title_lbl"].configure(text_color=TEXT_MAIN)
                mw["status_f"].configure(fg_color=COLOR_SUCCESS_BG)
                mw["status_lbl"].configure(text="✓ Unlocked", text_color=COLOR_SUCCESS_TEXT)
            else:
                pct = int((effective_best / target_days) * 100) if target_days else 0
                mw["icon_f"].configure(fg_color=PILL_BG_MUTED)
                mw["title_lbl"].configure(text_color=TEXT_MUTED)
                mw["status_f"].configure(fg_color=PILL_BG_MUTED)
                mw["status_lbl"].configure(text=f"{effective_best}/{target_days}d ({pct}%)", text_color=TEXT_FAINT)

    # ── Semi-Circular Arc Progress Gauge ───────────────────────────────────────

    def _build_arc_gauge(self, parent):
        self.gauge_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=18,
                                       border_width=1, border_color=CARD_BORDER, height=270)
        self.gauge_card.grid(row=0, column=1, sticky="nsew", padx=8)
        self.gauge_card.pack_propagate(False)

        ctk.CTkLabel(self.gauge_card, text="Habit Progress", font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=18, pady=(14, 0))

        is_dark = (ctk.get_appearance_mode().lower() == "dark")
        canvas_bg = "#1E293B" if is_dark else "#FFFFFF"
        self.canvas_gauge = tk.Canvas(self.gauge_card, bg=canvas_bg, highlightthickness=0, height=160)
        self.canvas_gauge.pack(fill="x", padx=14, pady=(6, 0))

        self.canvas_gauge.bind("<Configure>", self._on_gauge_configure)

        # Legend with bullet dots instead of heavy CTkFrames
        self.legend_f = ctk.CTkFrame(self.gauge_card, fg_color="transparent")
        self.legend_f.pack(fill="x", padx=12, pady=(0, 10))

        primary = theme.get_primary_color()
        for color, lbl in [(primary, "Done"), (theme.get_accent_mint(), "Active"), (("#94A3B8", "#475569"), "Pending")]:
            ctk.CTkLabel(self.legend_f, text="●", font=ctk.CTkFont(size=12), text_color=color).pack(side="left", padx=(8, 2))
            ctk.CTkLabel(self.legend_f, text=lbl, font=ctk.CTkFont("Segoe UI", 9),
                         text_color=TEXT_MUTED).pack(side="left", padx=(0, 4))

    def _on_gauge_configure(self, event=None):
        """Debounce gauge redraws during resize events."""
        if event and (event.width <= 10 or event.height <= 10):
            return
        if self._gauge_timer is not None:
            try:
                self.after_cancel(self._gauge_timer)
            except Exception:
                pass
        self._gauge_timer = self.after(30, lambda: self._draw_gauge(force=False))

    def _draw_gauge(self, pct=None, force=False):
        """Draw semi-circular gauge arc with geometry and data debouncing."""
        try:
            if not hasattr(self, "canvas_gauge") or not self.canvas_gauge.winfo_exists():
                return
        except Exception:
            return

        w = self.canvas_gauge.winfo_width()
        h = self.canvas_gauge.winfo_height()
        if w <= 10 or h <= 10:
            self.after_idle(lambda: self._draw_gauge(force=True))
            return

        if pct is None:
            pct = self._current_gauge_pct
        else:
            self._current_gauge_pct = pct

        is_dark_now = (ctk.get_appearance_mode().lower() == "dark")
        current_accent = theme.get_active_accent_key()

        if not force and self._last_gauge_geom == (w, h, is_dark_now, current_accent, pct):
            return

        self._last_gauge_geom = (w, h, is_dark_now, current_accent, pct)

        target_bg = "#1E293B" if is_dark_now else "#FFFFFF"
        try:
            if self.canvas_gauge.cget("bg") != target_bg:
                self.canvas_gauge.configure(bg=target_bg)
        except Exception:
            pass

        try:
            self.canvas_gauge.delete("all")
        except Exception:
            return

        primary = theme.get_primary_color()
        cx = w / 2
        cy = h - 18
        radius = min(int(w / 2) - 24, int(h) - 40, 72)
        thickness = 18

        bbox = (cx - radius, cy - radius, cx + radius, cy + radius)
        self.canvas_gauge.create_arc(bbox, start=0, extent=180, style="arc",
                                     outline="#334155" if is_dark_now else "#E5E7EB", width=thickness)

        extent_val = max(4, int((pct / 100.0) * 180)) if pct > 0 else 0
        if extent_val > 0:
            self.canvas_gauge.create_arc(bbox, start=180, extent=-extent_val, style="arc",
                                         outline=primary, width=thickness)

        val_text_col = "#F8FAFC" if is_dark_now else "#111827"
        sub_text_col = "#94A3B8" if is_dark_now else "#6B7280"
        self.canvas_gauge.create_text(cx, cy - 24, text=f"{pct:.0f}%",
                                      font=("Segoe UI", 22, "bold"), fill=val_text_col)
        self.canvas_gauge.create_text(cx, cy - 6, text="Daily Goal",
                                      font=("Segoe UI", 9), fill=sub_text_col)

    # ── Focus Timer Widget ────────────────────────────────────────────────────

    def _build_focus_timer(self, parent):
        tile_bg = theme.get_tile_bg()
        self.timer_card = ctk.CTkFrame(parent, fg_color=tile_bg, corner_radius=18, height=270)
        self.timer_card.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        self.timer_card.pack_propagate(False)

        top = ctk.CTkFrame(self.timer_card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 0))
        ctk.CTkLabel(top, text="Time Tracker", font=ctk.CTkFont("Segoe UI", 13, "bold"),
                     text_color="#A7F3D0").pack(side="left")

        # Digital Clock
        mins, secs = divmod(self._timer_seconds, 60)
        hours, mins = divmod(mins, 60)
        time_str = f"{hours:02d}:{mins:02d}:{secs:02d}"

        self.lbl_timer = ctk.CTkLabel(
            self.timer_card, text=time_str, font=ctk.CTkFont("Segoe UI", 28, "bold"),
            text_color=TEXT_WHITE
        )
        self.lbl_timer.pack(pady=(24, 14))

        controls = ctk.CTkFrame(self.timer_card, fg_color="transparent")
        controls.pack(pady=(0, 16))

        primary = theme.get_primary_color()
        self.btn_timer_toggle = ctk.CTkButton(
            controls, text="⏸" if self._timer_running else "▶",
            width=42, height=42, corner_radius=21,
            fg_color=TEXT_WHITE, hover_color="#E5E7EB", text_color=primary,
            font=ctk.CTkFont("Segoe UI", 16, "bold"),
            command=self._toggle_timer
        )
        self.btn_timer_toggle.pack(side="left", padx=6)

        self.btn_reset = ctk.CTkButton(
            controls, text="⏹", width=42, height=42, corner_radius=21,
            fg_color=primary, hover_color=theme.get_primary_hover(), text_color=TEXT_WHITE,
            font=ctk.CTkFont("Segoe UI", 14),
            command=self._reset_timer
        )
        self.btn_reset.pack(side="left", padx=6)

    def _toggle_timer(self):
        self._timer_running = not self._timer_running
        if hasattr(self, "btn_timer_toggle") and self.btn_timer_toggle.winfo_exists():
            self.btn_timer_toggle.configure(text="⏸" if self._timer_running else "▶")
        if self._timer_running:
            self._timer_tick()
        elif self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

    def _timer_tick(self):
        if not self._timer_running:
            return
        if self._timer_seconds > 0:
            self._timer_seconds -= 1
            mins, secs = divmod(self._timer_seconds, 60)
            hours, mins = divmod(mins, 60)
            if hasattr(self, "lbl_timer") and self.lbl_timer.winfo_exists():
                self.lbl_timer.configure(text=f"{hours:02d}:{mins:02d}:{secs:02d}")
            self._timer_after_id = self.after(1000, self._timer_tick)
        else:
            self._timer_running = False
            if hasattr(self, "btn_timer_toggle") and self.btn_timer_toggle.winfo_exists():
                self.btn_timer_toggle.configure(text="▶")
            messagebox.showinfo("Focus Session Complete", "Great job! Your focus session has ended.")

    def _reset_timer(self):
        self._timer_running = False
        if self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None
        self._timer_seconds = 25 * 60
        if hasattr(self, "lbl_timer") and self.lbl_timer.winfo_exists():
            self.lbl_timer.configure(text="00:25:00")
        if hasattr(self, "btn_timer_toggle") and self.btn_timer_toggle.winfo_exists():
            self.btn_timer_toggle.configure(text="▶")

    # ── Theme & Accent Synchronization ────────────────────────────────────────

    def _apply_theme_colors(self):
        """Update dynamic colors across persistent dashboard elements when accent changes."""
        primary = theme.get_primary_color()
        primary_hover = theme.get_primary_hover()
        primary_soft = theme.get_primary_soft()
        accent_mint = theme.get_accent_mint()
        tile_bg = theme.get_tile_bg()

        self.btn_bell.configure(fg_color=primary_soft, text_color=primary)
        self.avatar_frame.configure(fg_color=primary)
        self.btn_add.configure(fg_color=primary, hover_color=primary_hover)
        self.lbl_yesterday_title.configure(text_color=primary)
        self.kpi_c1.configure(fg_color=primary)
        self.kpi_c1_title.configure(text_color=accent_mint)
        self.ms_badge_f.configure(fg_color=primary_soft)
        self.lbl_ms_badge.configure(text_color=primary)
        self.timer_card.configure(fg_color=tile_bg)
        self.btn_reset.configure(fg_color=primary, hover_color=primary_hover)
        if hasattr(self, "btn_timer_toggle") and self.btn_timer_toggle.winfo_exists():
            self.btn_timer_toggle.configure(text_color=primary)

    # ── Master In-Place Refresh ────────────────────────────────────────────────

    def refresh(self):
        """High-performance in-place refresh without destroying persistent frames."""
        today = date.today()
        progress = self.app.progress_calculator.get_daily_progress(today)
        settings = self.app.db.load_settings()

        # Check for accent or theme mode change
        current_accent = theme.get_active_accent_key()
        current_theme_mode = ctk.get_appearance_mode().lower()
        if current_accent != self._last_accent or current_theme_mode != self._last_theme_mode:
            self._last_accent = current_accent
            self._last_theme_mode = current_theme_mode
            self._apply_theme_colors()

        # Update Top Nav User Info
        name = settings.get("user_name", "Student")
        self.lbl_user_name.configure(text=name)

        # Compute Initials for Avatar
        parts = name.strip().split()
        if len(parts) >= 2:
            initials = f"{parts[0][0]}{parts[1][0]}".upper()
        elif parts and len(parts[0]) >= 2:
            initials = parts[0][:2].upper()
        elif parts:
            initials = parts[0][0].upper()
        else:
            initials = "ME"

        self.lbl_avatar.configure(text=initials)
        self.lbl_user_sub.configure(text="● Active Today")

        # Update Header Row
        self.lbl_welcome_title.configure(text=f"Welcome back, {name}! 👋")
        self.lbl_welcome_sub.configure(
            text=f"Plan, prioritize, and accomplish your habits with ease. • {today.strftime('%A, %B %d')}"
        )

        # Update Yesterday Summary
        self._update_yesterday_banner()

        # Update KPI Cards
        self._update_kpi_cards(progress)

        # Update Middle Section
        self._cached_weekly = self.app.progress_calculator.get_weekly_progress()
        self._draw_bars(force=True)
        self._update_reminders_card(progress)
        self._update_today_checklist(progress)

        # Update Bottom Section
        self._update_milestones(progress)
        self._draw_gauge(pct=progress["percentage"], force=True)

    # ── User Actions ───────────────────────────────────────────────────────────

    def _toggle_habit(self, habit_id: str, complete: bool):
        habit = self.app.habit_tracker._find(habit_id)
        habit_name = habit.get("name", "") if habit else ""
        self.app.habit_tracker.mark_complete(habit_id, date.today(), complete)
        if complete:
            progress = self.app.progress_calculator.get_daily_progress(date.today())
            all_done = (progress["scheduled"] > 0 and progress["completed"] == progress["scheduled"])
            self.app.notification_manager.notify_completion(habit_name, all_done=all_done)
        self.refresh()

    def _on_add_habit(self):
        self.app.show_page("habits")
        habit_page = self.app._pages.get("habits")
        if habit_page and hasattr(habit_page, "open_add_form"):
            habit_page.open_add_form()

    def _on_search(self):
        q = self.search_entry.get().strip()
        if q:
            self.app.show_page("habits")
            habit_page = self.app._pages.get("habits")
            if habit_page and hasattr(habit_page, "search_var"):
                habit_page.search_var.set(q)

    def _open_profile_appearance_dialog(self):
        ProfileAppearanceDialog(self, app=self.app, on_saved=self.refresh)


# ─────────────────────────────────────────────────────────────────────────────
class ProfileAppearanceDialog(ctk.CTkToplevel):
    """
    Profile & Appearance Customizer:
    - Edit student/user name
    - Switch Theme Mode: Light Mode / Dark Mode
    - Select Dashboard Accent Color (6 designer themes)
    """

    def __init__(self, parent, app, on_saved=None):
        super().__init__(parent)
        self.app = app
        self.on_saved = on_saved

        self.title("Profile & Appearance Settings")
        self.geometry("480x560")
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
        self.geometry(f"+{max(10, px + (pw - w)//2)}+{max(10, py + (ph - h)//2)}")

    def _build(self):
        settings = self.app.db.load_settings()
        curr_name = settings.get("user_name", "Student")
        curr_theme = settings.get("theme", "light").capitalize()
        if curr_theme not in ["Light", "Dark"]:
            curr_theme = "Light"
        curr_accent = settings.get("accent_key", "Emerald")

        card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=20,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="both", expand=True, padx=20, pady=20)

        # Header Title
        ctk.CTkLabel(
            card, text="Profile & Appearance",
            font=ctk.CTkFont("Segoe UI", 20, "bold"),
            text_color=TEXT_MAIN
        ).pack(anchor="w", padx=24, pady=(20, 2))

        ctk.CTkLabel(
            card, text="Personalize your identity, theme mode, and dashboard color.",
            font=ctk.CTkFont("Segoe UI", 11),
            text_color=TEXT_MUTED
        ).pack(anchor="w", padx=24, pady=(0, 16))

        # ── 1. Profile Name ───────────────────────────────────────────────────
        ctk.CTkLabel(
            card, text="YOUR PROFILE NAME",
            font=ctk.CTkFont("Segoe UI", 10, "bold"),
            text_color=TEXT_FAINT
        ).pack(anchor="w", padx=24, pady=(0, 4))

        self.name_entry = ctk.CTkEntry(
            card, placeholder_text="Enter student/user name...",
            height=40, corner_radius=12,
            font=ctk.CTkFont("Segoe UI", 12),
            fg_color=PILL_BG_SUBTLE, border_color=CARD_BORDER,
            text_color=TEXT_MAIN
        )
        self.name_entry.insert(0, curr_name)
        self.name_entry.pack(fill="x", padx=24, pady=(0, 16))

        # ── 2. Dark / Light Mode ──────────────────────────────────────────────
        ctk.CTkLabel(
            card, text="INTERFACE THEME",
            font=ctk.CTkFont("Segoe UI", 10, "bold"),
            text_color=TEXT_FAINT
        ).pack(anchor="w", padx=24, pady=(0, 4))

        primary = theme.get_primary_color()
        self.theme_seg = ctk.CTkSegmentedButton(
            card, values=["☀️ Light Mode", "🌙 Dark Mode"],
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            height=36, corner_radius=12,
            selected_color=primary,
            command=self._on_theme_changed
        )
        self.theme_seg.set("☀️ Light Mode" if curr_theme == "Light" else "🌙 Dark Mode")
        self.theme_seg.pack(fill="x", padx=24, pady=(0, 16))

        # ── 3. Accent Palette Swatches ────────────────────────────────────────
        ctk.CTkLabel(
            card, text="DASHBOARD ACCENT COLOR",
            font=ctk.CTkFont("Segoe UI", 10, "bold"),
            text_color=TEXT_FAINT
        ).pack(anchor="w", padx=24, pady=(0, 6))

        swatch_frame = ctk.CTkFrame(card, fg_color="transparent")
        swatch_frame.pack(fill="x", padx=20, pady=(0, 16))

        from gui.theme import ACCENT_PRESETS
        self._active_accent = curr_accent
        self._swatch_buttons = {}

        cols = 3
        for idx, (k, preset) in enumerate(ACCENT_PRESETS.items()):
            r = idx // cols
            c = idx % cols
            swatch_frame.grid_columnconfigure(c, weight=1)

            btn = ctk.CTkButton(
                swatch_frame,
                text=f"✓ {preset['name']}" if k == curr_accent else preset['name'],
                fg_color=preset['primary'],
                hover_color=preset['hover'],
                text_color="#FFFFFF",
                font=ctk.CTkFont("Segoe UI", 10, "bold"),
                height=34, corner_radius=10,
                command=lambda key=k: self._on_accent_selected(key)
            )
            btn.grid(row=r, column=c, padx=3, pady=3, sticky="ew")
            self._swatch_buttons[k] = (btn, preset)

        # ── Bottom Action Buttons ─────────────────────────────────────────────
        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=24, pady=(10, 16), side="bottom")

        self.btn_save = ctk.CTkButton(
            btn_row, text="Save & Apply",
            height=40, corner_radius=20,
            fg_color=primary, hover_color=theme.get_primary_hover(),
            text_color=TEXT_WHITE, font=ctk.CTkFont("Segoe UI", 12, "bold"),
            command=self._save_and_close
        )
        self.btn_save.pack(side="right", padx=(8, 0))

        btn_cancel = ctk.CTkButton(
            btn_row, text="Cancel",
            height=40, width=80, corner_radius=20,
            fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED,
            text_color=TEXT_MAIN, font=ctk.CTkFont("Segoe UI", 12),
            command=self.destroy
        )
        btn_cancel.pack(side="right")

    def _on_theme_changed(self, choice: str):
        mode = "light" if "Light" in choice else "dark"
        self.app.apply_theme_and_accent(mode, self._active_accent)

    def _on_accent_selected(self, key: str):
        self._active_accent = key
        mode = "light" if "Light" in self.theme_seg.get() else "dark"
        self.app.apply_theme_and_accent(mode, key)

        for k, (btn, preset) in self._swatch_buttons.items():
            txt = f"✓ {preset['name']}" if k == key else preset['name']
            btn.configure(text=txt)

        self.btn_save.configure(fg_color=theme.get_primary_color(), hover_color=theme.get_primary_hover())
        self.theme_seg.configure(selected_color=theme.get_primary_color())

    def _save_and_close(self):
        new_name = self.name_entry.get().strip()
        if new_name:
            self.app.db.set_setting("user_name", new_name)
        mode = "light" if "Light" in self.theme_seg.get() else "dark"
        self.app.apply_theme_and_accent(mode, self._active_accent)
        if self.on_saved:
            self.on_saved()
        self.destroy()
