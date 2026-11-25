# Daily Habit Tracker 🗓️

A fully-featured Python desktop application for tracking daily habits, streaks, and personal progress. Built as a college project using **CustomTkinter**, **Matplotlib**, **Pygame**, and **JSON** storage — no web technologies, no database.

---

## 🎯 Project Objectives

- Help students build consistent daily habits.
- Visualise daily, weekly, and monthly progress clearly.
- Celebrate streaks and milestones to stay motivated.
- Store all data locally in human-readable JSON files.
- Demonstrate modular Python application design.

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python 3.10+ | Core programming language |
| CustomTkinter | Modern desktop GUI with Donezo-inspired executive design |
| Tkinter | Base GUI framework (built into Python) |
| Matplotlib | Progress charts and statistics graphs |
| Pygame | Completion sounds and achievement audio |
| Plyer | Native Windows desktop notifications |
| JSON | Persistent local data storage |
| `datetime` | Date arithmetic, streak calculations |
| `uuid` | Unique habit IDs |
| `threading` / `after()` | Non-blocking reminder scheduling |
| `unittest` | Automated tests |

---

## ✨ Main Features

- **Daily Checklist** — See all habits scheduled for today; mark them done with one click.
- **Live Progress Bar** — Completion percentage updates instantly with every action.
- **Streak Tracking** — Fire 🔥 counter per habit; milestone alerts at 3, 7, 15, 30, 60, 100 days.
- **Calendar View** — Browse any past date; colour-coded cells show daily performance.
- **Statistics Charts** — Weekly bar chart and monthly line graph powered by Matplotlib.
- **Desktop Notifications** — Habit reminders via system toast + Pygame sounds.
- **End-of-Day Report** — Automatically reconstructed from JSON on reopening.
- **Dark / Light Themes** — Toggle from the Settings page.
- **Data Export** — Copy JSON files to any folder for backup.

---

## 📁 Folder Structure

```
Daily_Habit_Tracker/
├── main.py                        # App entry point
├── requirements.txt               # pip dependencies
├── README.md
│
├── gui/                           # All UI screens
│   ├── dashboard.py               # Daily checklist + progress cards
│   ├── habit_manager.py           # Add / Edit / Delete habits
│   ├── statistics.py              # Matplotlib charts
│   ├── calendar_view.py           # Month calendar + history
│   ├── notifications_view.py      # Reminder list + toggles
│   └── settings.py                # Theme, name, export
│
├── core/                          # Business logic
│   ├── habit_tracker.py           # Habit CRUD + scheduling
│   ├── streak_manager.py          # Streak maths + milestones
│   ├── progress_calculator.py     # Completion %, reports
│   └── notification_manager.py    # Reminder polling + sounds
│
├── storage/
│   └── json_manager.py            # Safe JSON read/write
│
├── data/                          # Auto-created data files
│   ├── habits.json
│   ├── history.json
│   └── settings.json
│
├── assets/
│   └── sounds/                    # Optional WAV files
│
└── tests/
    ├── test_streaks.py
    └── test_progress.py
```

---

## 🚀 Installation & Running

### Step 1 — Install Python
Download Python 3.10 or later from [python.org](https://python.org).

### Step 2 — Install Dependencies
Open a terminal in the `Daily_Habit_Tracker` folder and run:
```bash
pip install -r requirements.txt
```

### Step 3 — Run the Application
You can run Habitly in either of the following ways:

- **Via 1-Click Batch Script:**
  Double-click [Launch.bat](file:///c:/Users/jnana_d/.gemini/antigravity/scratch/Daily_Habit_Tracker/Launch.bat) to launch the application.
- **Via Terminal Command:**
  ```bash
  python main.py
  ```

The app will open immediately. JSON data files are created automatically on first run.

---

## 💾 How JSON Storage Works

Three files in the `data/` folder store all application data:

### `habits.json`
Stores every habit definition:
```json
{
  "habits": [
    {
      "id": "unique-uuid",
      "name": "Morning Exercise",
      "description": "30-minute workout",
      "category": "Health & Fitness",
      "scheduled_days": ["Monday", "Wednesday", "Friday"],
      "reminder_time": "07:00",
      "created_date": "2026-11-01",
      "is_active": true,
      "current_streak": 5,
      "longest_streak": 12
    }
  ]
}
```

### `history.json`
Records whether each habit was completed on each calendar date:
```json
{
  "2026-11-10": {
    "unique-uuid": {
      "completed": true,
      "completed_at": "07:35",
      "scheduled": true
    }
  }
}
```

### `settings.json`
Stores user preferences:
```json
{
  "user_name": "Student",
  "theme": "dark",
  "notifications_enabled": true,
  "sounds_enabled": true
}
```

**Safety features:**
- Files are written atomically via a temp file rename to prevent corruption.
- Corrupt or missing files are detected on startup and replaced with safe defaults.
- Corrupt files are automatically backed up before reset.

---

## 🔥 Streak Calculation Logic

A streak is the number of **consecutive scheduled days** on which a habit was completed.

**Algorithm (walks backward through history):**

```
current_streak = 0
start from yesterday (or today if today is already complete)

for each calendar day going backward:
    if the day is NOT in the habit's scheduled_days:
        skip (no penalty — not a scheduled day)
    elif the day IS in history as "completed = true":
        current_streak += 1   (continue counting)
    else:
        STOP   (a scheduled day was missed — streak is broken)
```

**Key rules:**
- Today's pending (not yet complete) habit does **not** break the streak — the day is still in progress.
- Unscheduled days (e.g., weekends for a weekday-only habit) are completely skipped.
- Streaks are recalculated fresh from JSON every time, so reopening the app always shows the correct streak.

---

## 🔔 Notification Limitations

> **Important:** The notification system only fires while the application is open.

If the app is closed, reminders will not appear until you reopen the app. This is a standard limitation of Python desktop apps without a background service.

**How the reminder works inside the app:**
1. `NotificationManager.start()` registers a poll with `root.after(60_000, ...)`.
2. Every 60 seconds it checks whether any habit's `reminder_time` matches the current `HH:MM`.
3. If it matches and hasn't already fired today, it sends a desktop toast and plays a sound.
4. A `notified_today` dict in `settings.json` prevents duplicate notifications.

---

## 📊 Statistics Explained

| Metric | Formula |
|---|---|
| Daily % | `(completed ÷ scheduled) × 100` |
| Weekly avg | Average of daily % over last 7 days |
| Monthly avg | Average of daily % over current calendar month |
| Habit rate | `(days completed ÷ days scheduled in last 30 days) × 100` |

---

## 🧪 Running Tests

```bash
# Run all tests
python -m unittest discover tests/

# Or with pytest
python -m pytest tests/ -v
```

Tests cover:
- Streak continuation and breaking
- Weekly habit scheduling (non-scheduled days skipped)
- Today's incomplete habit not breaking streak
- Completion percentage formula
- Past day missed vs pending distinction
- Edge cases: no habits, no history, unknown habit id

---

## 🔮 Future Improvements

1. Windows Task Scheduler integration for reminders when app is closed.
2. Multi-user / profile support.
3. Habit categories with custom icons.
4. Cloud sync / Google Drive backup.
5. Weekly habit goal targets (e.g., "at least 4 out of 7 days").
6. Habit sharing with friends.
7. Dark/light theme hot-reload without restart.
8. CSV export for spreadsheet analysis.

---

## 👨‍💻 Project Information

- **Student:** 2nd Year CSE
- **Language:** Python 3.10+
- **Type:** Desktop Application (not a website)
- **Data:** Local JSON files only (no internet required)
- **Version:** 1.0

---

*Built with ❤️ using Python and CustomTkinter.*
