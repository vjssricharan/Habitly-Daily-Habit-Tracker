"""
gui/calendar_view.py
--------------------
Monthly calendar view with day-click detail panel.
"""

from datetime import date
import calendar
import customtkinter as ctk

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, TEXT_MAIN, TEXT_MUTED,
    TEXT_FAINT, COLOR_SUCCESS_BG, COLOR_SUCCESS_TEXT,
    COLOR_PENDING_BG, COLOR_PENDING_TEXT, COLOR_MISSED_BG, COLOR_MISSED_TEXT,
    PILL_BG_SUBTLE, PILL_BG_MUTED
)


def _pct_color(pct: float, has_habits: bool):
    if not has_habits:
        return PILL_BG_SUBTLE, TEXT_FAINT
    if pct >= 80:
        return COLOR_SUCCESS_BG, COLOR_SUCCESS_TEXT
    if pct >= 40:
        return COLOR_PENDING_BG, COLOR_PENDING_TEXT
    return COLOR_MISSED_BG, COLOR_MISSED_TEXT


class CalendarFrame(ctk.CTkFrame):
    """Monthly calendar view with day-click detail panel."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        today = date.today()
        self._year = today.year
        self._month = today.month
        self._selected: date | None = None

        self._build_header()
        self._build_body()
        self._draw_calendar()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=68,
                           border_width=1, border_color=CARD_BORDER)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_columnconfigure(1, weight=1)

        self.btn_prev = ctk.CTkButton(
            hdr, text="◀", width=36, height=36, corner_radius=18,
            fg_color=PILL_BG_SUBTLE, hover_color=PILL_BG_MUTED, text_color=TEXT_MAIN,
            border_width=1, border_color=CARD_BORDER,
            command=self._prev_month
        )
        self.btn_prev.grid(row=0, column=0, padx=(28, 12), pady=16)

        self.lbl_month = ctk.CTkLabel(
            hdr, text="", font=ctk.CTkFont("Segoe UI", 20, "bold"),
            text_color=TEXT_MAIN
        )
        self.lbl_month.grid(row=0, column=1)

        self.btn_next = ctk.CTkButton(
            hdr, text="▶", width=36, height=36, corner_radius=18,
            fg_color=PILL_BG_SUBTLE, hover_color=PILL_BG_MUTED, text_color=TEXT_MAIN,
            border_width=1, border_color=CARD_BORDER,
            command=self._next_month
        )
        self.btn_next.grid(row=0, column=2, padx=(12, 28), pady=16)

    def _prev_month(self):
        if self._month == 1:
            self._month, self._year = 12, self._year - 1
        else:
            self._month -= 1
        self._selected = None
        self._draw_calendar()
        self._show_detail_placeholder()

    def _next_month(self):
        today = date.today()
        if (self._year, self._month) >= (today.year, today.month):
            return
        if self._month == 12:
            self._month, self._year = 1, self._year + 1
        else:
            self._month += 1
        self._selected = None
        self._draw_calendar()
        self._show_detail_placeholder()

    def _build_body(self):
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew", padx=28, pady=20)
        self.body.grid_columnconfigure(0, weight=3)
        self.body.grid_columnconfigure(1, weight=2)
        self.body.grid_rowconfigure(0, weight=1)

        # Calendar grid card
        self.cal_frame = ctk.CTkFrame(self.body, fg_color=CARD_BG, corner_radius=18,
                                      border_width=1, border_color=CARD_BORDER)
        self.cal_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        # Detail panel card
        self.detail_frame = ctk.CTkScrollableFrame(self.body, fg_color=CARD_BG, corner_radius=18,
                                                   border_width=1, border_color=CARD_BORDER)
        self.detail_frame.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.detail_frame.grid_columnconfigure(0, weight=1)
        self.detail_container = ctk.CTkFrame(self.detail_frame, fg_color="transparent")
        self.detail_container.pack(fill="both", expand=True)
        self._bind_smooth_scroll()
        self._show_detail_placeholder()

    def _bind_smooth_scroll(self):
        def _on_mousewheel(event):
            try:
                if hasattr(self.detail_frame, "_parent_canvas") and self.detail_frame._parent_canvas.winfo_exists():
                    y1, y2 = self.detail_frame._parent_canvas.yview()
                    if y1 <= 0.0 and event.delta > 0:
                        return "break"
                    if y2 >= 1.0 and event.delta < 0:
                        return "break"
                    units = int(-1 * (event.delta / 60)) if event.delta else 0
                    if units != 0:
                        self.detail_frame._parent_canvas.yview_scroll(units, "units")
                    return "break"
            except Exception:
                pass
        self.detail_frame.bind("<MouseWheel>", _on_mousewheel)
        if hasattr(self.detail_frame, "_parent_canvas"):
            self.detail_frame._parent_canvas.bind("<MouseWheel>", _on_mousewheel)
        self.detail_container.bind("<MouseWheel>", _on_mousewheel)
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

    def _draw_calendar(self):
        for w in self.cal_frame.winfo_children():
            w.destroy()

        self.lbl_month.configure(
            text=f"{calendar.month_name[self._month]} {self._year}"
        )

        today = date.today()
        is_current_or_future = (self._year, self._month) >= (today.year, today.month)
        self.btn_next.configure(state="disabled" if is_current_or_future else "normal")

        monthly = self.app.progress_calculator.get_monthly_progress(self._year, self._month)
        prog_map = {d["date"]: d for d in monthly}

        # Weekday headers
        for col, day_abbr in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            ctk.CTkLabel(self.cal_frame, text=day_abbr,
                         font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=TEXT_MUTED, width=54).grid(
                row=0, column=col, padx=4, pady=(16, 8))

        first_day, num_days = calendar.monthrange(self._year, self._month)

        primary = theme.get_primary_color()
        primary_soft = theme.get_primary_soft()

        for day_num in range(1, num_days + 1):
            d = date(self._year, self._month, day_num)
            grid_col = (first_day + day_num - 1) % 7
            grid_row = (first_day + day_num - 1) // 7 + 1

            date_str = d.isoformat()
            day_data = prog_map.get(date_str)
            has_habits = day_data["scheduled"] > 0 if day_data else False
            pct = day_data["percentage"] if day_data else 0.0

            cell_bg, text_color = _pct_color(pct, has_habits)
            is_today = (d == today)
            is_future = (d > today)
            is_selected = (d == self._selected)

            if is_future:
                cell_bg = PILL_BG_SUBTLE
                text_color = TEXT_FAINT

            border_col = primary if (is_selected or is_today) else CARD_BORDER
            border_w = 2 if (is_selected or is_today) else 1

            btn = ctk.CTkButton(
                self.cal_frame, text=str(day_num), width=50, height=44,
                corner_radius=12, fg_color=cell_bg,
                hover_color=primary_soft if not is_future else PILL_BG_SUBTLE,
                text_color=text_color,
                border_width=border_w, border_color=border_col,
                font=ctk.CTkFont("Segoe UI", 12, "bold" if is_today else "normal"),
                command=(lambda d_=d: self._on_day_click(d_)) if not is_future else lambda: None
            )
            btn.grid(row=grid_row, column=grid_col, padx=4, pady=4)

        # Legend
        legend = ctk.CTkFrame(self.cal_frame, fg_color="transparent")
        legend.grid(row=8, column=0, columnspan=7, pady=(16, 16))
        for bg_col, label in [(COLOR_SUCCESS_BG, "≥80% Done"), (COLOR_PENDING_BG, "40-79%"), (COLOR_MISSED_BG, "<40%"), (PILL_BG_SUBTLE, "No habits")]:
            dot = ctk.CTkFrame(legend, fg_color=bg_col, width=12, height=12, corner_radius=6,
                               border_width=1, border_color=CARD_BORDER)
            dot.pack(side="left", padx=(12, 4))
            ctk.CTkLabel(legend, text=label, font=ctk.CTkFont("Segoe UI", 10),
                         text_color=TEXT_MUTED).pack(side="left", padx=(0, 6))

    def _on_day_click(self, d: date):
        self._selected = d
        self._draw_calendar()
        self._show_detail(d)

    def _show_detail_placeholder(self):
        for w in self.detail_container.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.detail_container,
                     text="👈 Select a calendar day\nto review past performance",
                     font=ctk.CTkFont("Segoe UI", 13), text_color=TEXT_MUTED,
                     justify="center").pack(expand=True, pady=80)

    def _show_detail(self, d: date):
        for w in self.detail_container.winfo_children():
            w.destroy()

        progress = self.app.progress_calculator.get_daily_progress(d)
        is_past = d < date.today()

        ctk.CTkLabel(self.detail_container, text=d.strftime("%A, %B %d, %Y"),
                     font=ctk.CTkFont("Segoe UI", 16, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w", padx=16, pady=(16, 4))

        pct = progress["percentage"]
        stat_text = f"🎯 {progress['completed']}/{progress['scheduled']} completed ({pct:.0f}%)"
        ctk.CTkLabel(self.detail_container, text=stat_text,
                     font=ctk.CTkFont("Segoe UI", 12, "bold"),
                     text_color=theme.get_primary_color()).pack(anchor="w", padx=16, pady=(0, 14))

        if not progress["habits"]:
            ctk.CTkLabel(self.detail_container, text="No habits were scheduled on this date.",
                         font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED
                         ).pack(anchor="w", padx=16, pady=6)
            return

        for h in progress["habits"]:
            if h["completed"]:
                icon, col, bg = "✓", COLOR_SUCCESS_TEXT, COLOR_SUCCESS_BG
                sub = f"Completed at {h.get('completed_at', 'today')}"
            elif is_past:
                icon, col, bg = "✕", COLOR_MISSED_TEXT, COLOR_MISSED_BG
                sub = "Missed"
            else:
                icon, col, bg = "○", TEXT_MUTED, PILL_BG_MUTED
                sub = "Pending"

            row_f = ctk.CTkFrame(self.detail_container, fg_color=bg, corner_radius=12)
            row_f.pack(fill="x", padx=12, pady=4)
            row_f.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(row_f, text=icon, font=ctk.CTkFont("Segoe UI", 14, "bold"),
                         text_color=col).grid(row=0, column=0, rowspan=2, padx=(12, 8), pady=8)

            ctk.CTkLabel(row_f, text=h["name"], font=ctk.CTkFont("Segoe UI", 12, "bold"),
                         text_color=TEXT_MAIN, anchor="w").grid(row=0, column=1, sticky="w", pady=(8, 0))

            ctk.CTkLabel(row_f, text=sub, font=ctk.CTkFont("Segoe UI", 10),
                         text_color=col, anchor="w").grid(row=1, column=1, sticky="w", pady=(0, 8))

        if is_past and progress["scheduled"] > 0:
            report = self.app.progress_calculator.get_end_of_day_report(d)
            v_frame = ctk.CTkFrame(self.detail_container, fg_color=theme.get_primary_soft(), corner_radius=12)
            v_frame.pack(fill="x", padx=12, pady=(14, 16))
            ctk.CTkLabel(v_frame, text=report["verdict"],
                         font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=theme.get_primary_color(), wraplength=230, justify="left"
                         ).pack(padx=14, pady=12)

        self._bind_mousewheel_recursive(self.detail_container)

    def refresh(self):
        self._draw_calendar()
        if self._selected:
            self._show_detail(self._selected)
        else:
            self._show_detail_placeholder()
