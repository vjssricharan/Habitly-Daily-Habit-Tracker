"""
gui/statistics.py
-----------------
Habit analytics, weekly/monthly completion charts, and performance breakdown.
"""

from datetime import date
import customtkinter as ctk
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, TEXT_MAIN, TEXT_MUTED,
    TEXT_FAINT, TABLE_ROW_ALT, PILL_BG_SUBTLE, resolve_color
)


def _bar_colors(values: list[float]) -> list[str]:
    primary = theme.get_primary_color()
    accent = theme.get_accent_mint()
    colors = []
    for v in values:
        if v >= 80:
            colors.append(primary)
        elif v >= 40:
            colors.append(accent)
        else:
            colors.append("#F87171")
    return colors


class StatisticsFrame(ctk.CTkFrame):
    """Analytics & Reports page."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._build_body_structure()
        self.bind("<Destroy>", self._on_destroy)
        self.refresh()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=68,
                           border_width=1, border_color=CARD_BORDER)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(hdr, text="Habit Analytics",
                     font=ctk.CTkFont("Segoe UI", 22, "bold"),
                     text_color=TEXT_MAIN).grid(row=0, column=0, sticky="w", padx=28, pady=16)

        ctk.CTkButton(hdr, text="⟳ Refresh Data", width=120, height=36, corner_radius=18,
                      fg_color=CARD_BG, hover_color=PILL_BG_SUBTLE, text_color=TEXT_MAIN,
                      border_width=1, border_color=CARD_BORDER,
                      font=ctk.CTkFont("Segoe UI", 11, "bold"),
                      command=self.refresh).grid(row=0, column=2, padx=28, pady=16)

    def _build_body_structure(self):
        self._body = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self._body.grid(row=1, column=0, sticky="nsew", padx=28, pady=20)
        self._body.grid_columnconfigure(0, weight=1)

        self._content = ctk.CTkFrame(self._body, fg_color="transparent")
        self._content.pack(fill="both", expand=True)
        self._content.grid_columnconfigure(0, weight=1)

        self._bind_smooth_scroll()

        # 1. Summary Cards Row
        self._summary_row = ctk.CTkFrame(self._content, fg_color="transparent")
        self._summary_row.pack(fill="x", pady=(0, 16))
        for i in range(4):
            self._summary_row.grid_columnconfigure(i, weight=1)

        self._stat_value_labels = {}
        cards = [
            ("today", "Today's Rate", "🎯 Current session"),
            ("weekly", "Weekly Average", "📈 Last 7 days"),
            ("monthly", "Monthly Average", "📆 Current month"),
            ("streak", "Longest Streak", "🏆 All-time high"),
        ]
        for col, (key, label, sub) in enumerate(cards):
            card = ctk.CTkFrame(self._summary_row, fg_color=CARD_BG, corner_radius=18,
                                border_width=1, border_color=CARD_BORDER)
            card.grid(row=0, column=col, sticky="ew", padx=6 if 0 < col < 3 else (0 if col == 0 else 6))

            ctk.CTkLabel(card, text=label, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=TEXT_MUTED).pack(anchor="w", padx=16, pady=(14, 2))
            lbl_val = ctk.CTkLabel(card, text="0%", font=ctk.CTkFont("Segoe UI", 28, "bold"),
                                   text_color=theme.get_primary_color())
            lbl_val.pack(anchor="w", padx=16, pady=(0, 2))
            self._stat_value_labels[key] = lbl_val

            ctk.CTkLabel(card, text=sub, font=ctk.CTkFont("Segoe UI", 10),
                         text_color=TEXT_FAINT).pack(anchor="w", padx=16, pady=(0, 14))

        # 2. Weekly Chart Container
        self._weekly_section = ctk.CTkFrame(self._content, fg_color=CARD_BG, corner_radius=18,
                                            border_width=1, border_color=CARD_BORDER)
        self._weekly_section.pack(fill="x", pady=(0, 16))

        weekly_top = ctk.CTkFrame(self._weekly_section, fg_color="transparent")
        weekly_top.pack(fill="x", padx=18, pady=(16, 6))
        ctk.CTkLabel(weekly_top, text="Weekly Completion Rate (%)",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        self.weekly_fig = Figure(figsize=(8, 2.6), dpi=96)
        self.weekly_ax = self.weekly_fig.add_subplot(111)
        self.weekly_canvas = FigureCanvasTkAgg(self.weekly_fig, self._weekly_section)
        weekly_widget = self.weekly_canvas.get_tk_widget()
        weekly_widget.pack(fill="x", padx=16, pady=(0, 14))
        for ev in ("<Motion>", "<Key>", "<KeyRelease>"):
            try:
                weekly_widget.unbind(ev)
            except Exception:
                pass

        # 3. Monthly Chart Container
        self._monthly_section = ctk.CTkFrame(self._content, fg_color=CARD_BG, corner_radius=18,
                                             border_width=1, border_color=CARD_BORDER)
        self._monthly_section.pack(fill="x", pady=(0, 16))

        monthly_top = ctk.CTkFrame(self._monthly_section, fg_color="transparent")
        monthly_top.pack(fill="x", padx=18, pady=(16, 6))
        self._lbl_monthly_title = ctk.CTkLabel(
            monthly_top, text="Monthly Trend",
            font=ctk.CTkFont("Segoe UI", 14, "bold"),
            text_color=TEXT_MAIN
        )
        self._lbl_monthly_title.pack(side="left")

        self.monthly_fig = Figure(figsize=(8, 2.6), dpi=96)
        self.monthly_ax = self.monthly_fig.add_subplot(111)
        self.monthly_canvas = FigureCanvasTkAgg(self.monthly_fig, self._monthly_section)
        monthly_widget = self.monthly_canvas.get_tk_widget()
        monthly_widget.pack(fill="x", padx=16, pady=(0, 14))
        for ev in ("<Motion>", "<Key>", "<KeyRelease>"):
            try:
                monthly_widget.unbind(ev)
            except Exception:
                pass

        # 4. Habit Performance Table Container
        self._table_section = ctk.CTkFrame(self._content, fg_color=CARD_BG, corner_radius=18,
                                           border_width=1, border_color=CARD_BORDER)
        self._table_section.pack(fill="x", pady=(0, 20))
        self._table_section.grid_columnconfigure(0, weight=1)

        table_top = ctk.CTkFrame(self._table_section, fg_color="transparent")
        table_top.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
        ctk.CTkLabel(table_top, text="Habit Performance Breakdown (Last 30 Days)",
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        self._table_body = ctk.CTkFrame(self._table_section, fg_color="transparent")
        self._table_body.grid(row=1, column=0, sticky="ew")
        self._table_body.grid_columnconfigure(0, weight=1)

        self._bind_mousewheel_recursive(self._content)

    def _bind_smooth_scroll(self):
        def _on_mousewheel(event):
            try:
                if hasattr(self._body, "_parent_canvas") and self._body._parent_canvas.winfo_exists():
                    y1, y2 = self._body._parent_canvas.yview()
                    if y1 <= 0.0 and event.delta > 0:
                        return "break"
                    if y2 >= 1.0 and event.delta < 0:
                        return "break"
                    units = int(-1 * (event.delta / 60)) if event.delta else 0
                    if units != 0:
                        self._body._parent_canvas.yview_scroll(units, "units")
                    return "break"
            except Exception:
                pass
        self._body.bind("<MouseWheel>", _on_mousewheel)
        if hasattr(self._body, "_parent_canvas"):
            self._body._parent_canvas.bind("<MouseWheel>", _on_mousewheel)
        self._content.bind("<MouseWheel>", _on_mousewheel)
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
        """Update data on existing widgets without rebuilding DOM tree."""
        overall = self.app.progress_calculator.get_overall_stats()
        self._update_summary_cards(overall)
        self._update_weekly_chart()
        self._update_monthly_chart()
        self._update_habit_table()

    def _update_summary_cards(self, stats: dict):
        today = stats.get("today", {})
        primary = theme.get_primary_color()

        self._stat_value_labels["today"].configure(
            text=f"{today.get('percentage', 0):.0f}%", text_color=primary
        )
        self._stat_value_labels["weekly"].configure(
            text=f"{stats.get('weekly_avg', 0):.0f}%", text_color=primary
        )
        self._stat_value_labels["monthly"].configure(
            text=f"{stats.get('monthly_avg', 0):.0f}%", text_color=primary
        )
        self._stat_value_labels["streak"].configure(
            text=f"{stats.get('best_streak_ever', 0)}d", text_color=primary
        )

    def _chart_theme_colors(self) -> dict:
        is_dark = (ctk.get_appearance_mode().lower() == "dark")
        return {
            "bg": "#1E293B" if is_dark else "#FFFFFF",
            "fg": "#F8FAFC" if is_dark else "#374151",
            "spine": "#334155" if is_dark else "#E5E7EB",
            "grid": "#334155" if is_dark else "#F3F4F6",
        }

    def _update_weekly_chart(self):
        weekly = self.app.progress_calculator.get_weekly_progress()
        labels = [d["day_label"] for d in weekly]
        values = [d["percentage"] for d in weekly]

        c = self._chart_theme_colors()
        self.weekly_fig.patch.set_facecolor(c["bg"])
        self.weekly_ax.clear()
        self.weekly_ax.set_facecolor(c["bg"])

        bars = self.weekly_ax.bar(labels, values, color=_bar_colors(values), width=0.45, zorder=3)
        self.weekly_ax.set_ylim(0, 115)
        self.weekly_ax.tick_params(colors=c["fg"], labelsize=9)
        for spine in self.weekly_ax.spines.values():
            spine.set_edgecolor(c["spine"])
        self.weekly_ax.yaxis.grid(True, color=c["grid"], zorder=0)
        self.weekly_ax.set_axisbelow(True)

        for rect, v in zip(bars, values):
            if v > 0:
                self.weekly_ax.text(
                    rect.get_x() + rect.get_width() / 2, rect.get_height() + 2,
                    f"{v:.0f}%", ha="center", va="bottom",
                    color=resolve_color(TEXT_MUTED), fontsize=8, fontweight="bold"
                )

        self.weekly_fig.tight_layout(pad=0.8)
        self.weekly_canvas.draw_idle()

    def _update_monthly_chart(self):
        today_date = date.today()
        self._lbl_monthly_title.configure(text=f"{today_date.strftime('%B %Y')} — Daily Trend")

        monthly = self.app.progress_calculator.get_monthly_progress()
        days = [d["day"] for d in monthly]
        values = [d["percentage"] for d in monthly]

        c = self._chart_theme_colors()
        primary = theme.get_primary_color()
        accent = theme.get_accent_mint()

        self.monthly_fig.patch.set_facecolor(c["bg"])
        self.monthly_ax.clear()
        self.monthly_ax.set_facecolor(c["bg"])

        if days:
            self.monthly_ax.plot(days, values, color=primary, linewidth=2.5, marker="o",
                                 markersize=4, markerfacecolor=accent, zorder=3)
            self.monthly_ax.fill_between(days, values, alpha=0.15, color=primary)

        self.monthly_ax.set_ylim(0, 115)
        self.monthly_ax.set_xlabel("Day of Month", color=c["fg"], fontsize=9)
        self.monthly_ax.tick_params(colors=c["fg"], labelsize=9)
        for spine in self.monthly_ax.spines.values():
            spine.set_edgecolor(c["spine"])
        self.monthly_ax.yaxis.grid(True, color=c["grid"], zorder=0)
        self.monthly_ax.set_axisbelow(True)

        self.monthly_fig.tight_layout(pad=0.8)
        self.monthly_canvas.draw_idle()

    def _update_habit_table(self):
        for w in self._table_body.winfo_children():
            w.destroy()

        rates = self.app.progress_calculator.get_habit_completion_rates(days=30)
        if not rates:
            ctk.CTkLabel(self._table_body, text="No habit tracking data recorded yet.",
                         font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT_MUTED
                         ).pack(pady=20)
            return

        hdr = ctk.CTkFrame(self._table_body, fg_color=PILL_BG_SUBTLE, corner_radius=8,
                           border_width=1, border_color=CARD_BORDER)
        hdr.pack(fill="x", padx=16, pady=(0, 6))
        for col, (txt, w) in enumerate([("Habit", 220), ("Category", 150),
                                         ("Completion Rate", 130), ("Streak", 80), ("Best", 80)]):
            ctk.CTkLabel(hdr, text=txt, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                         text_color=TEXT_MUTED, width=w, anchor="w"
                         ).grid(row=0, column=col, padx=10, pady=8, sticky="w")

        primary = theme.get_primary_color()
        for i, h in enumerate(rates):
            rate = h["completion_rate"]
            row_bg = CARD_BG if i % 2 == 0 else TABLE_ROW_ALT
            row_f = ctk.CTkFrame(self._table_body, fg_color=row_bg, corner_radius=6)
            row_f.pack(fill="x", padx=16, pady=2)

            for col, (txt, w, color, bold) in enumerate([
                (h["name"][:28], 220, TEXT_MAIN, True),
                (h["category"][:18], 150, TEXT_MUTED, False),
                (f"{rate:.0f}%", 130, primary, True),
                (f"🔥 {h['current_streak']}d", 80, "#B45309", True),
                (f"{h['longest_streak']}d", 80, TEXT_FAINT, False),
            ]):
                ctk.CTkLabel(row_f, text=txt,
                             font=ctk.CTkFont("Segoe UI", 11, "bold" if bold else "normal"),
                             text_color=color, width=w, anchor="w"
                             ).grid(row=0, column=col, padx=10, pady=8, sticky="w")

    def _on_destroy(self, event=None):
        """Clean up matplotlib resources when widget is destroyed."""
        if event is not None and event.widget != self:
            return
        try:
            if hasattr(self, "weekly_canvas"):
                self.weekly_canvas.get_tk_widget().destroy()
            if hasattr(self, "monthly_canvas"):
                self.monthly_canvas.get_tk_widget().destroy()
            self.weekly_fig.clear()
            self.monthly_fig.clear()
        except Exception:
            pass
