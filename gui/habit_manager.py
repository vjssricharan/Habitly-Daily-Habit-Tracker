"""
gui/habit_manager.py
--------------------
The 'Tasks & Habits' management page with inline Add/Edit.
"""

from datetime import datetime as dt
import customtkinter as ctk
from tkinter import messagebox
from core.habit_tracker import CATEGORIES, WEEKDAYS
import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, TEXT_MAIN, TEXT_MUTED, TEXT_FAINT, TEXT_WHITE,
    CATEGORY_COLORS, COLOR_MISSED_BG, COLOR_MISSED_TEXT,
    PILL_BG_SUBTLE, PILL_BG_MUTED, PILL_HOVER_MUTED, ENTRY_BG,
    COLOR_PENDING_BG, COLOR_PENDING_TEXT
)

SHORT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class HabitManagerFrame(ctk.CTkFrame):
    """The 'Tasks & Habits' management page with inline Add/Edit."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app

        # Inline form state
        self._form_visible = False
        self._editing_habit_id = None
        self._selected_days = set(WEEKDAYS)
        self._search_timer = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_ui()
        self.bind("<Destroy>", self._on_destroy)
        self.refresh()

    def _on_destroy(self, event=None):
        if event is not None and event.widget != self:
            return
        if self._search_timer:
            try:
                self.after_cancel(self._search_timer)
            except Exception:
                pass
            self._search_timer = None

    def _build_ui(self):
        # Header Bar
        header = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=68,
                              border_width=1, border_color=CARD_BORDER)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.grid(row=0, column=0, sticky="w", padx=28, pady=14)

        ctk.CTkLabel(title_box, text="Tasks & Habits",
                     font=ctk.CTkFont("Segoe UI", 22, "bold"),
                     text_color=TEXT_MAIN).pack(anchor="w")

        # Search Bar with Debounced Filter
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._on_search_change())

        search_f = ctk.CTkFrame(header, fg_color=PILL_BG_SUBTLE, corner_radius=18,
                                border_width=1, border_color=CARD_BORDER, height=38)
        search_f.grid(row=0, column=1, padx=20, pady=15, sticky="e")
        search_f.pack_propagate(False)

        ctk.CTkLabel(search_f, text="🔍", font=ctk.CTkFont(size=12), text_color=TEXT_MUTED).pack(side="left", padx=(10, 4))
        search_entry = ctk.CTkEntry(search_f, textvariable=self.search_var,
                                    placeholder_text="Filter habits...",
                                    font=ctk.CTkFont("Segoe UI", 11),
                                    fg_color="transparent", border_width=0,
                                    text_color=TEXT_MAIN, width=170)
        search_entry.pack(side="left", fill="both", expand=True)

        primary = theme.get_primary_color()
        primary_hover = theme.get_primary_hover()

        # Toggle Add Habit Button
        self.btn_toggle_add = ctk.CTkButton(
            header, text="+ Add Habit", width=120, height=38,
            fg_color=primary, hover_color=primary_hover,
            font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=TEXT_WHITE,
            corner_radius=19, command=self.toggle_add_form
        )
        self.btn_toggle_add.grid(row=0, column=2, padx=(0, 28), pady=15)

        # Scrollable container
        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self.scroll_frame.grid(row=1, column=0, sticky="nsew", padx=28, pady=16)
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        # Inline Form Container
        self.form_card = ctk.CTkFrame(self.scroll_frame, fg_color=CARD_BG, corner_radius=18,
                                      border_width=1, border_color=CARD_BORDER)

        # Habits List Container
        self.list_container = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.list_container.pack(fill="x")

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
        self.list_container.bind("<MouseWheel>", _on_mousewheel)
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

    def _on_search_change(self):
        """Debounce search keystrokes to prevent excessive frame rebuilds."""
        if self._search_timer:
            try:
                self.after_cancel(self._search_timer)
            except Exception:
                pass
        self._search_timer = self.after(200, self.refresh)

    # ── Inline Add/Edit Form ───────────────────────────────────────────────────

    def toggle_add_form(self):
        if self._form_visible and self._editing_habit_id is None:
            self._close_form()
        else:
            self.open_add_form()

    def open_add_form(self):
        self._editing_habit_id = None
        self._selected_days = set(WEEKDAYS)
        self._render_form(title_text="Create New Habit", save_text="Save Habit")

    def open_edit_form(self, habit: dict):
        self._editing_habit_id = habit["id"]
        self._selected_days = set(habit.get("scheduled_days", WEEKDAYS))
        self._render_form(
            title_text=f"Edit: {habit['name']}",
            save_text="Update Habit",
            prefill=habit
        )

    def _render_form(self, title_text: str, save_text: str, prefill: dict = None):
        for w in self.form_card.winfo_children():
            w.destroy()

        self.form_card.pack_forget()
        self.form_card.pack(fill="x", pady=(0, 16), before=self.list_container)
        self._form_visible = True
        self.btn_toggle_add.configure(text="✕ Close Form", fg_color=PILL_BG_MUTED, text_color=TEXT_MAIN)

        top_f = ctk.CTkFrame(self.form_card, fg_color="transparent")
        top_f.pack(fill="x", padx=24, pady=(18, 12))

        ctk.CTkLabel(top_f, text=title_text, font=ctk.CTkFont("Segoe UI", 16, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        # Two Column Grid for inputs
        grid_f = ctk.CTkFrame(self.form_card, fg_color="transparent")
        grid_f.pack(fill="x", padx=24, pady=(0, 10))
        grid_f.grid_columnconfigure(0, weight=1)
        grid_f.grid_columnconfigure(1, weight=1)

        # Habit Name
        ctk.CTkLabel(grid_f, text="Habit Name *", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_MUTED).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.entry_name = ctk.CTkEntry(grid_f, placeholder_text="e.g. Read 20 pages",
                                       corner_radius=10, height=38, fg_color=ENTRY_BG,
                                       border_color=CARD_BORDER, text_color=TEXT_MAIN)
        self.entry_name.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(0, 12))

        # Category
        ctk.CTkLabel(grid_f, text="Category", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_MUTED).grid(row=0, column=1, sticky="w", pady=(0, 4))
        self.combo_cat = ctk.CTkComboBox(grid_f, values=CATEGORIES, corner_radius=10,
                                         height=38, fg_color=ENTRY_BG, border_color=CARD_BORDER,
                                         text_color=TEXT_MAIN)
        self.combo_cat.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(0, 12))
        self.combo_cat.set("Other")

        # Reminder Time
        ctk.CTkLabel(grid_f, text="Reminder Time (HH:MM optional)", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_MUTED).grid(row=2, column=0, sticky="w", pady=(0, 4))
        self.entry_time = ctk.CTkEntry(grid_f, placeholder_text="e.g. 07:30 or 19:00",
                                       corner_radius=10, height=38, fg_color=ENTRY_BG,
                                       border_color=CARD_BORDER, text_color=TEXT_MAIN)
        self.entry_time.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=(0, 12))

        # Description
        ctk.CTkLabel(grid_f, text="Description (optional)", font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_MUTED).grid(row=2, column=1, sticky="w", pady=(0, 4))
        self.entry_desc = ctk.CTkEntry(grid_f, placeholder_text="e.g. Daily morning routine",
                                       corner_radius=10, height=38, fg_color=ENTRY_BG,
                                       border_color=CARD_BORDER, text_color=TEXT_MAIN)
        self.entry_desc.grid(row=3, column=1, sticky="ew", padx=(10, 0), pady=(0, 12))

        # Scheduled Days Header
        days_header = ctk.CTkFrame(self.form_card, fg_color="transparent")
        days_header.pack(fill="x", padx=24, pady=(0, 6))

        ctk.CTkLabel(days_header, text="Scheduled Days (Select which days this habit repeats)",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"), text_color=TEXT_MUTED).pack(side="left")

        btn_preset_all = ctk.CTkButton(
            days_header, text="Select All", width=64, height=22, corner_radius=11,
            fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED, text_color=TEXT_MAIN,
            font=ctk.CTkFont("Segoe UI", 9, "bold"),
            command=self._select_all_days
        )
        btn_preset_all.pack(side="right")

        btn_preset_weekdays = ctk.CTkButton(
            days_header, text="Weekdays", width=68, height=22, corner_radius=11,
            fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED, text_color=TEXT_MAIN,
            font=ctk.CTkFont("Segoe UI", 9, "bold"),
            command=self._select_weekdays
        )
        btn_preset_weekdays.pack(side="right", padx=(0, 6))

        # 7-Day Pill Row
        self.days_pill_frame = ctk.CTkFrame(self.form_card, fg_color=PILL_BG_SUBTLE, corner_radius=12,
                                            border_width=1, border_color=CARD_BORDER)
        self.days_pill_frame.pack(fill="x", padx=24, pady=(0, 16))

        primary = theme.get_primary_color()
        primary_hover = theme.get_primary_hover()

        self._day_buttons = {}
        for idx, (day_full, day_short) in enumerate(zip(WEEKDAYS, SHORT_DAYS)):
            is_active = day_full in self._selected_days
            bg_col = primary if is_active else CARD_BG
            fg_col = TEXT_WHITE if is_active else TEXT_MUTED
            hover_col = primary_hover if is_active else PILL_BG_SUBTLE

            btn = ctk.CTkButton(
                self.days_pill_frame, text=day_short, width=54, height=36, corner_radius=18,
                fg_color=bg_col, hover_color=hover_col,
                text_color=fg_col, border_width=1, border_color=CARD_BORDER,
                font=ctk.CTkFont("Segoe UI", 11, "bold"),
                command=lambda d=day_full: self._toggle_day_pill(d)
            )
            btn.grid(row=0, column=idx, padx=6, pady=8)
            self._day_buttons[day_full] = btn

        # Bottom Action Buttons
        bot_bar = ctk.CTkFrame(self.form_card, fg_color="transparent")
        bot_bar.pack(fill="x", padx=24, pady=(0, 20))

        ctk.CTkButton(
            bot_bar, text="Cancel", width=90, height=38, corner_radius=19,
            fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED, text_color=TEXT_MAIN,
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=self._close_form
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            bot_bar, text=save_text, width=130, height=38, corner_radius=19,
            fg_color=primary, hover_color=primary_hover, text_color=TEXT_WHITE,
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=self._save_form
        ).pack(side="right")

        if prefill:
            self.entry_name.insert(0, prefill.get("name", ""))
            self.entry_desc.insert(0, prefill.get("description", ""))
            self.combo_cat.set(prefill.get("category", "Other"))
            self.entry_time.insert(0, prefill.get("reminder_time", ""))

    def _toggle_day_pill(self, day_full: str):
        if day_full in self._selected_days:
            if len(self._selected_days) > 1:
                self._selected_days.remove(day_full)
            else:
                messagebox.showwarning("Day Required", "A habit must be scheduled for at least one day.")
                return
        else:
            self._selected_days.add(day_full)

        self._refresh_day_pills()

    def _select_all_days(self):
        self._selected_days = set(WEEKDAYS)
        self._refresh_day_pills()

    def _select_weekdays(self):
        self._selected_days = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday"}
        self._refresh_day_pills()

    def _refresh_day_pills(self):
        primary = theme.get_primary_color()
        primary_hover = theme.get_primary_hover()
        for day_full, btn in self._day_buttons.items():
            is_active = day_full in self._selected_days
            btn.configure(
                fg_color=primary if is_active else CARD_BG,
                text_color=TEXT_WHITE if is_active else TEXT_MUTED,
                hover_color=primary_hover if is_active else PILL_BG_SUBTLE
            )

    def _close_form(self):
        self.form_card.pack_forget()
        self._form_visible = False
        self._editing_habit_id = None
        self.btn_toggle_add.configure(text="+ Add Habit", fg_color=theme.get_primary_color(), text_color=TEXT_WHITE)

    def _save_form(self):
        name = self.entry_name.get().strip()
        if not name:
            messagebox.showwarning("Name Required", "Please enter a habit name.")
            return

        time_str = self.entry_time.get().strip()
        if time_str:
            parsed = None
            for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p", "%H.%M"):
                try:
                    parsed = dt.strptime(time_str, fmt)
                    break
                except ValueError:
                    pass
            if parsed:
                time_str = parsed.strftime("%H:%M")
            else:
                messagebox.showwarning("Invalid Time", "Please enter time as HH:MM (e.g. 07:30 or 18:00).")
                return

        days_list = [d for d in WEEKDAYS if d in self._selected_days]
        if not days_list:
            messagebox.showwarning("Days Required", "Please select at least one scheduled day.")
            return

        cat = self.combo_cat.get()
        desc = self.entry_desc.get().strip()

        try:
            if self._editing_habit_id:
                self.app.habit_tracker.edit_habit(
                    self._editing_habit_id,
                    name=name,
                    description=desc,
                    category=cat,
                    scheduled_days=days_list,
                    reminder_time=time_str,
                )
            else:
                self.app.habit_tracker.add_habit(
                    name=name,
                    description=desc,
                    category=cat,
                    scheduled_days=days_list,
                    reminder_time=time_str,
                )
        except Exception as e:
            messagebox.showerror("Error Saving Habit", f"Could not save habit: {e}")
            return

        self._close_form()
        self.refresh()
        self.app.update_badges()
        if "dashboard" in self.app._pages:
            self.app._pages["dashboard"].refresh()

    # ── Master List ────────────────────────────────────────────────────────────

    def refresh(self):
        for w in self.list_container.winfo_children():
            w.destroy()

        query = self.search_var.get().lower().strip()
        habits = self.app.habit_tracker.get_all_habits()
        if query:
            habits = [h for h in habits if query in h["name"].lower() or query in h.get("category", "").lower()]

        if not habits:
            empty_card = ctk.CTkFrame(self.list_container, fg_color=CARD_BG, corner_radius=16,
                                      border_width=1, border_color=CARD_BORDER)
            empty_card.pack(fill="x", pady=40, padx=10)
            ctk.CTkLabel(empty_card,
                         text="✨ No habits found.\nClick '+ Add Habit' above to create a new habit!",
                         font=ctk.CTkFont("Segoe UI", 13), text_color=TEXT_MUTED,
                         justify="center").pack(pady=40)
            return

        for habit in habits:
            self._make_habit_card(habit)
        self._bind_mousewheel_recursive(self.list_container)

    def _make_habit_card(self, habit: dict):
        cat = habit.get("category", "Other")
        cat_meta = CATEGORY_COLORS.get(cat, CATEGORY_COLORS["Other"])
        streak = habit.get("current_streak", 0)
        days = ", ".join([d[:3] for d in habit.get("scheduled_days", [])])

        card = ctk.CTkFrame(self.list_container, fg_color=CARD_BG, corner_radius=16,
                            border_width=1, border_color=CARD_BORDER)
        card.pack(fill="x", pady=6)
        card.grid_columnconfigure(1, weight=1)

        # Icon box
        icon_f = ctk.CTkFrame(card, fg_color=cat_meta["bg"], width=44, height=44, corner_radius=12)
        icon_f.grid(row=0, column=0, padx=(16, 12), pady=14)
        icon_f.pack_propagate(False)
        ctk.CTkLabel(icon_f, text=cat_meta["icon"], font=ctk.CTkFont(size=18)).place(relx=0.5, rely=0.5, anchor="center")

        # Info
        info = ctk.CTkFrame(card, fg_color="transparent")
        info.grid(row=0, column=1, sticky="ew", padx=4, pady=12)
        info.grid_columnconfigure(0, weight=1)

        title_row = ctk.CTkFrame(info, fg_color="transparent")
        title_row.pack(anchor="w")

        ctk.CTkLabel(title_row, text=habit["name"],
                     font=ctk.CTkFont("Segoe UI", 14, "bold"),
                     text_color=TEXT_MAIN).pack(side="left")

        cat_pill = ctk.CTkFrame(title_row, fg_color=cat_meta["bg"], corner_radius=8)
        cat_pill.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(cat_pill, text=cat, font=ctk.CTkFont("Segoe UI", 9, "bold"),
                     text_color=cat_meta["text"]).pack(padx=6, pady=2)

        desc = habit.get("description", "")
        if desc:
            ctk.CTkLabel(info, text=desc,
                         font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED,
                         anchor="w").pack(anchor="w", pady=(2, 0))

        sub_parts = [f"📅 {days}" if days else "No schedule"]
        if habit.get("reminder_time"):
            sub_parts.append(f"⏰ {habit['reminder_time']}")
        ctk.CTkLabel(info, text="   •   ".join(sub_parts),
                     font=ctk.CTkFont("Segoe UI", 10), text_color=TEXT_FAINT,
                     anchor="w").pack(anchor="w", pady=(3, 0))

        # Streak pill
        streak_frame = ctk.CTkFrame(card, fg_color=COLOR_PENDING_BG, corner_radius=12)
        streak_frame.grid(row=0, column=2, padx=12, pady=14)
        ctk.CTkLabel(streak_frame, text=f"🔥 {streak} days",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=COLOR_PENDING_TEXT).pack(padx=10, pady=6)

        # Edit / Delete buttons
        btn_frame = ctk.CTkFrame(card, fg_color="transparent")
        btn_frame.grid(row=0, column=3, padx=(0, 16), pady=14)

        ctk.CTkButton(btn_frame, text="Edit", width=64, height=32,
                      fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED,
                      text_color=TEXT_MAIN, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                      corner_radius=16,
                      command=lambda h=habit: self.open_edit_form(h)
                      ).pack(side="left", padx=4)

        ctk.CTkButton(btn_frame, text="Delete", width=68, height=32,
                      fg_color=COLOR_MISSED_BG, hover_color=COLOR_MISSED_BG,
                      text_color=COLOR_MISSED_TEXT, font=ctk.CTkFont("Segoe UI", 11, "bold"),
                      corner_radius=16,
                      command=lambda hid=habit["id"], hname=habit["name"]: self._delete_habit(hid, hname)
                      ).pack(side="left", padx=4)

    def _delete_habit(self, habit_id: str, name: str):
        if messagebox.askyesno(
            "Delete Habit",
            f"Are you sure you want to delete '{name}'?\n\nYour completion history will be preserved.",
            icon="warning"
        ):
            if self._editing_habit_id == habit_id:
                self._close_form()
            self.app.habit_tracker.delete_habit(habit_id)
            self.refresh()
            self.app.update_badges()
            if "dashboard" in self.app._pages:
                self.app._pages["dashboard"].refresh()
