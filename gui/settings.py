"""
gui/settings.py
---------------
The Settings & Preferences page.
"""

import customtkinter as ctk
from tkinter import messagebox, filedialog

import gui.theme as theme
from gui.theme import (
    BG_MAIN, CARD_BG, CARD_BORDER, TEXT_MAIN, TEXT_MUTED, TEXT_WHITE,
    COLOR_MISSED_BG, COLOR_MISSED_TEXT, PILL_BG_SUBTLE, PILL_BG_MUTED,
    PILL_HOVER_MUTED, ENTRY_BG, ACCENT_PRESETS
)


class SettingsFrame(ctk.CTkFrame):
    """The Settings & Profile page."""

    def __init__(self, parent, app, **kwargs):
        super().__init__(parent, fg_color=BG_MAIN, corner_radius=0, **kwargs)
        self.app = app
        self._swatch_buttons = {}
        self._toggle_vars = {}

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_body()
        self.refresh()

    def _build_header(self):
        hdr = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=0, height=68,
                           border_width=1, border_color=CARD_BORDER)
        hdr.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(hdr, text="Settings & Preferences",
                     font=ctk.CTkFont("Segoe UI", 22, "bold"),
                     text_color=TEXT_MAIN).pack(side="left", padx=28, pady=16)

    def _build_body(self):
        self.body = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self.body.grid(row=1, column=0, sticky="nsew", padx=28, pady=20)
        self.body.grid_columnconfigure(0, weight=1)

        self.content_frame = ctk.CTkFrame(self.body, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True)
        self.content_frame.grid_columnconfigure(0, weight=1)

        self._bind_smooth_scroll()

        # ── Profile Card ──────────────────────────────────────────────────────
        self._section_title(self.content_frame, "User Profile")
        p_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                              border_width=1, border_color=CARD_BORDER)
        p_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(p_card, text="Display Name",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"),
                     text_color=TEXT_MUTED).pack(anchor="w", padx=20, pady=(16, 6))

        self.name_entry = ctk.CTkEntry(
            p_card, placeholder_text="Your name...",
            corner_radius=10, height=40, width=320,
            fg_color=ENTRY_BG, border_color=CARD_BORDER, text_color=TEXT_MAIN
        )
        self.name_entry.pack(anchor="w", padx=20, pady=(0, 12))

        self.btn_save_name = ctk.CTkButton(
            p_card, text="Save Name", width=110, height=36, corner_radius=18,
            fg_color=theme.get_primary_color(), hover_color=theme.get_primary_hover(), text_color=TEXT_WHITE,
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=self._save_name
        )
        self.btn_save_name.pack(anchor="w", padx=20, pady=(0, 16))

        # ── Dashboard Theme & Appearance Card ─────────────────────────────────
        self._section_title(self.content_frame, "Dashboard Theme & Colors")
        theme_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                                  border_width=1, border_color=CARD_BORDER)
        theme_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(theme_card, text="Interface Mode (Dark / Light Theme)",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"), text_color=TEXT_MUTED).pack(anchor="w", padx=20, pady=(16, 6))

        self.theme_seg = ctk.CTkSegmentedButton(
            theme_card, values=["☀️ Light Mode", "🌙 Dark Mode"],
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            height=36, corner_radius=12,
            selected_color=theme.get_primary_color(),
            command=self._on_theme_changed
        )
        self.theme_seg.pack(anchor="w", padx=20, pady=(0, 14))

        ctk.CTkLabel(theme_card, text="Dashboard Accent Color",
                     font=ctk.CTkFont("Segoe UI", 11, "bold"), text_color=TEXT_MUTED).pack(anchor="w", padx=20, pady=(0, 6))

        swatch_f = ctk.CTkFrame(theme_card, fg_color="transparent")
        swatch_f.pack(fill="x", padx=16, pady=(0, 16))

        self._curr_accent = "Emerald"
        cols = 3
        for idx, (k, preset) in enumerate(ACCENT_PRESETS.items()):
            r = idx // cols
            c = idx % cols
            swatch_f.grid_columnconfigure(c, weight=1)

            btn = ctk.CTkButton(
                swatch_f,
                text=preset['name'],
                fg_color=preset['primary'],
                hover_color=preset['hover'],
                text_color="#FFFFFF",
                font=ctk.CTkFont("Segoe UI", 10, "bold"),
                height=34, corner_radius=10,
                command=lambda key=k: self._on_accent_selected(key)
            )
            btn.grid(row=r, column=c, padx=4, pady=4, sticky="ew")
            self._swatch_buttons[k] = btn

        # ── Preferences Card ──────────────────────────────────────────────────
        self._section_title(self.content_frame, "System Preferences")
        pref_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                                 border_width=1, border_color=CARD_BORDER)
        pref_card.pack(fill="x", pady=(0, 16))

        self._toggle_row(pref_card, "Desktop Toast Notifications", True, "notifications_enabled")
        self._toggle_row(pref_card, "Sound Effects & Audio Feedback", True, "sounds_enabled")

        # ── Data & Backup Card ────────────────────────────────────────────────
        self._section_title(self.content_frame, "Data & Storage")
        data_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                                 border_width=1, border_color=CARD_BORDER)
        data_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(data_card, text="Local JSON Data Backup",
                     font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=TEXT_MAIN).pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(data_card, text="Export a timestamped snapshot of habits.json and history.json.",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", padx=20, pady=(0, 12))

        ctk.CTkButton(
            data_card, text="📂 Export JSON Backup", width=180, height=36, corner_radius=18,
            fg_color=PILL_BG_MUTED, hover_color=PILL_HOVER_MUTED, text_color=TEXT_MAIN,
            border_width=1, border_color=CARD_BORDER, font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=self._export_data
        ).pack(anchor="w", padx=20, pady=(0, 16))

        # ── Reset & Clear Data Card ───────────────────────────────────────────
        self._section_title(self.content_frame, "Reset & Clear Data")
        reset_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                                  border_width=1, border_color="#FCA5A5")
        reset_card.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(reset_card, text="Reset Application Data",
                     font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color="#991B1B").pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(reset_card, text="Permanently wipe all habits, daily tracking records, and username.\nRestarts onboarding from the beginning.",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED, justify="left").pack(anchor="w", padx=20, pady=(0, 12))

        ctk.CTkButton(
            reset_card, text="⚠️ Clear All Data & Reset", width=200, height=36, corner_radius=18,
            fg_color=COLOR_MISSED_BG, hover_color=COLOR_MISSED_BG, text_color=COLOR_MISSED_TEXT,
            font=ctk.CTkFont("Segoe UI", 11, "bold"),
            command=self.app.reset_all_data
        ).pack(anchor="w", padx=20, pady=(0, 16))

        # ── About Card ────────────────────────────────────────────────────────
        self._section_title(self.content_frame, "About")
        about_card = ctk.CTkFrame(self.content_frame, fg_color=CARD_BG, corner_radius=18,
                                  border_width=1, border_color=CARD_BORDER)
        about_card.pack(fill="x", pady=(0, 24))

        ctk.CTkLabel(about_card, text="Habitly • Daily Habit Tracker",
                     font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=TEXT_MAIN).pack(anchor="w", padx=20, pady=(16, 2))
        ctk.CTkLabel(about_card, text="Built with CustomTkinter, Matplotlib, Pygame.\nLocal JSON persistence with offline privacy.",
                     font=ctk.CTkFont("Segoe UI", 11), text_color=TEXT_MUTED, justify="left").pack(anchor="w", padx=20, pady=(0, 16))

        self._bind_mousewheel_recursive(self.content_frame)

    def _bind_smooth_scroll(self):
        def _on_mousewheel(event):
            try:
                if hasattr(self.body, "_parent_canvas") and self.body._parent_canvas.winfo_exists():
                    y1, y2 = self.body._parent_canvas.yview()
                    if y1 <= 0.0 and event.delta > 0:
                        return "break"
                    if y2 >= 1.0 and event.delta < 0:
                        return "break"
                    units = int(-1 * (event.delta / 60)) if event.delta else 0
                    if units != 0:
                        self.body._parent_canvas.yview_scroll(units, "units")
                    return "break"
            except Exception:
                pass
        self.body.bind("<MouseWheel>", _on_mousewheel)
        if hasattr(self.body, "_parent_canvas"):
            self.body._parent_canvas.bind("<MouseWheel>", _on_mousewheel)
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

    def _section_title(self, parent, text: str):
        ctk.CTkLabel(parent, text=text, font=ctk.CTkFont("Segoe UI", 13, "bold"),
                     text_color=TEXT_MUTED).pack(anchor="w", padx=4, pady=(8, 6))

    def _toggle_row(self, parent, label: str, value: bool, key: str):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(row, text=label, font=ctk.CTkFont("Segoe UI", 12), text_color=TEXT_MAIN).pack(side="left")
        var = ctk.BooleanVar(value=value)
        self._toggle_vars[key] = var
        ctk.CTkSwitch(row, text="", variable=var, onvalue=True, offvalue=False,
                      progress_color=theme.get_primary_color(),
                      command=lambda: self.app.db.set_setting(key, var.get())
                      ).pack(side="right")

    def _on_theme_changed(self, choice: str):
        mode = "light" if "Light" in choice else "dark"
        self.app.apply_theme_and_accent(mode, getattr(self, "_curr_accent", "Emerald"))

    def _on_accent_selected(self, key: str):
        self._curr_accent = key
        mode = "light" if "Light" in self.theme_seg.get() else "dark"
        self.app.apply_theme_and_accent(mode, key)

        # Update swatch checkmarks smoothly without modal popups
        for k, btn in self._swatch_buttons.items():
            preset_name = ACCENT_PRESETS[k]["name"]
            btn.configure(text=f"✓ {preset_name}" if k == key else preset_name)

        self.btn_save_name.configure(fg_color=theme.get_primary_color(), hover_color=theme.get_primary_hover())
        self.theme_seg.configure(selected_color=theme.get_primary_color())

    def _save_name(self):
        name = self.name_entry.get().strip()
        if name:
            self.app.db.set_setting("user_name", name)
            messagebox.showinfo("Saved", f"Display name updated to '{name}'.")
            if "dashboard" in self.app._pages:
                self.app._pages["dashboard"].refresh()
        else:
            messagebox.showwarning("Empty", "Please enter a name.")

    def _export_data(self):
        dest = filedialog.askdirectory(title="Select Export Folder")
        if not dest:
            return
        success = self.app.db.export_data(dest)
        if success:
            messagebox.showinfo("Export Successful", f"Your data has been exported to:\n{dest}")
        else:
            messagebox.showerror("Export Failed", "Could not export data. Check folder permissions.")

    def refresh(self):
        """Update settings fields without destroying the scrollable body frame."""
        settings = self.app.db.load_settings()

        curr_name = settings.get("user_name", "Student")
        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, curr_name)

        curr_theme = settings.get("theme", "light").capitalize()
        if curr_theme not in ["Light", "Dark"]:
            curr_theme = "Light"
        self.theme_seg.set("☀️ Light Mode" if curr_theme == "Light" else "🌙 Dark Mode")

        curr_accent = settings.get("accent_key", "Emerald")
        self._curr_accent = curr_accent

        for k, btn in self._swatch_buttons.items():
            preset_name = ACCENT_PRESETS[k]["name"]
            btn.configure(text=f"✓ {preset_name}" if k == curr_accent else preset_name)

        for k, var in self._toggle_vars.items():
            var.set(settings.get(k, True))

        self.btn_save_name.configure(fg_color=theme.get_primary_color(), hover_color=theme.get_primary_hover())
        self.theme_seg.configure(selected_color=theme.get_primary_color())
