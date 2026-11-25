"""
gui/theme.py
------------
Theme definitions, color palettes, appearance modes, and dynamic accent management.
"""

import customtkinter as ctk

# ── Base Appearance Colors (Light, Dark) ──────────────────────────────────────
BG_MAIN         = ("#F3F5F7", "#0F172A")      # Soft canvas background
CARD_BG         = ("#FFFFFF", "#1E293B")      # Pure white / dark slate container cards
CARD_BORDER     = ("#E5E7EB", "#334155")      # Clean hairline card border
CARD_BORDER_SEL = ("#0F4432", "#10B981")      # Selected/active card border

# ── Neutral Text Colors ───────────────────────────────────────────────────────
TEXT_MAIN       = ("#111827", "#F8FAFC")      # High-contrast bold title text
TEXT_BODY       = ("#374151", "#E2E8F0")      # Regular body text
TEXT_MUTED      = ("#6B7280", "#94A3B8")      # Secondary gray metadata
TEXT_FAINT      = ("#9CA3AF", "#64748B")      # Light placeholder / caption text
TEXT_WHITE      = "#FFFFFF"                  # Pure white text for dark cards

# ── Semantic Backgrounds (Light, Dark) ─────────────────────────────────────────
PILL_BG_SUBTLE  = ("#F9FAFB", "#1E293B")      # Subtle pill / entry background
PILL_BG_MUTED   = ("#F3F4F6", "#334155")      # Inactive / secondary button background
PILL_HOVER_MUTED= ("#E5E7EB", "#475569")      # Inactive button hover
ENTRY_BG        = ("#F9FAFB", "#0F172A")      # Input fields
TABLE_ROW_ALT   = ("#FAFBFB", "#162032")      # Table alternating rows

# ── Sidebar & Navigation ──────────────────────────────────────────────────────
SIDEBAR_BG          = ("#FFFFFF", "#0F172A")
SIDEBAR_BORDER      = ("#E5E7EB", "#1E293B")
SIDEBAR_HOVER       = ("#F9FAFB", "#1E293B")
SIDEBAR_ACTIVE_BG   = ("#EAF5EF", "#143728")
SIDEBAR_ACTIVE_TEXT = ("#0F4432", "#34D399")

# ── Status Colors ──────────────────────────────────────────────────────────────
COLOR_PENDING_BG    = ("#FEF3C7", "#451A03")  # Amber badge background
COLOR_PENDING_TEXT  = ("#92400E", "#FDE68A")  # Amber badge text
COLOR_MISSED_BG     = ("#FEE2E2", "#450A0A")  # Red badge background
COLOR_MISSED_TEXT   = ("#991B1B", "#FCA5A5")  # Red badge text
COLOR_SUCCESS_BG    = ("#DEF7EC", "#064E3B")  # Green badge background
COLOR_SUCCESS_TEXT  = ("#065F46", "#A7F3D0")  # Green badge text

# ── Accent Color Presets ──────────────────────────────────────────────────────
ACCENT_PRESETS = {
    "Emerald": {
        "name": "Donezo Emerald",
        "primary": "#0F4432",
        "hover": "#0B3527",
        "soft": ("#EAF5EF", "#143728"),
        "accent": "#10B981",
        "light_accent": "#34D399",
        "badge_bg": ("#DEF7EC", "#064E3B"),
        "badge_text": ("#065F46", "#A7F3D0"),
        "tile_bg": ("#0F4432", "#0A3325"),
    },
    "Teal": {
        "name": "Ocean Teal",
        "primary": "#0E7490",
        "hover": "#155E75",
        "soft": ("#ECFEFF", "#164E63"),
        "accent": "#06B6D4",
        "light_accent": "#67E8F9",
        "badge_bg": ("#CFFAFE", "#083344"),
        "badge_text": ("#155E75", "#A5F3FC"),
        "tile_bg": ("#0E7490", "#083344"),
    },
    "Indigo": {
        "name": "Royal Indigo",
        "primary": "#3730A3",
        "hover": "#312E81",
        "soft": ("#EEF2FF", "#1E1B4B"),
        "accent": "#6366F1",
        "light_accent": "#818CF8",
        "badge_bg": ("#E0E7FF", "#312E81"),
        "badge_text": ("#3730A3", "#C7D2FE"),
        "tile_bg": ("#3730A3", "#1E1B4B"),
    },
    "Amber": {
        "name": "Sunset Amber",
        "primary": "#B45309",
        "hover": "#92400E",
        "soft": ("#FEF3C7", "#451A03"),
        "accent": "#F59E0B",
        "light_accent": "#FBBF24",
        "badge_bg": ("#FEF3C7", "#78350F"),
        "badge_text": ("#92400E", "#FDE68A"),
        "tile_bg": ("#B45309", "#451A03"),
    },
    "Rose": {
        "name": "Rose Berry",
        "primary": "#9F1239",
        "hover": "#881337",
        "soft": ("#FFF1F2", "#4C0519"),
        "accent": "#F43F5E",
        "light_accent": "#FB7185",
        "badge_bg": ("#FFE4E6", "#881337"),
        "badge_text": ("#9F1239", "#FECDD3"),
        "tile_bg": ("#9F1239", "#4C0519"),
    },
    "Slate": {
        "name": "Midnight Slate",
        "primary": "#334155",
        "hover": "#1E293B",
        "soft": ("#F1F5F9", "#0F172A"),
        "accent": "#64748B",
        "light_accent": "#94A3B8",
        "badge_bg": ("#E2E8F0", "#1E293B"),
        "badge_text": ("#1E293B", "#CBD5E1"),
        "tile_bg": ("#334155", "#0F172A"),
    }
}

# Active Accent (Default: Donezo Emerald)
_active_key = "Emerald"

COLOR_PRIMARY       = ACCENT_PRESETS["Emerald"]["primary"]
COLOR_PRIMARY_HOVER = ACCENT_PRESETS["Emerald"]["hover"]
COLOR_PRIMARY_SOFT  = ACCENT_PRESETS["Emerald"]["soft"]
COLOR_ACCENT_MINT   = ACCENT_PRESETS["Emerald"]["accent"]
COLOR_ACCENT_LIGHT  = ACCENT_PRESETS["Emerald"]["light_accent"]
COLOR_ACCENT_BG     = ACCENT_PRESETS["Emerald"]["badge_bg"]
COLOR_TILE_BG       = ACCENT_PRESETS["Emerald"]["tile_bg"]

def set_active_accent(key: str):
    """Update active theme colors dynamically."""
    global _active_key, COLOR_PRIMARY, COLOR_PRIMARY_HOVER, COLOR_PRIMARY_SOFT
    global COLOR_ACCENT_MINT, COLOR_ACCENT_LIGHT, COLOR_ACCENT_BG, COLOR_TILE_BG
    global SIDEBAR_ACTIVE_BG, SIDEBAR_ACTIVE_TEXT

    if key not in ACCENT_PRESETS:
        key = "Emerald"
    _active_key = key
    preset = ACCENT_PRESETS[key]

    COLOR_PRIMARY       = preset["primary"]
    COLOR_PRIMARY_HOVER = preset["hover"]
    COLOR_PRIMARY_SOFT  = preset["soft"]
    COLOR_ACCENT_MINT   = preset["accent"]
    COLOR_ACCENT_LIGHT  = preset["light_accent"]
    COLOR_ACCENT_BG     = preset["badge_bg"]
    COLOR_TILE_BG       = preset["tile_bg"]

    SIDEBAR_ACTIVE_BG   = preset["soft"]
    SIDEBAR_ACTIVE_TEXT = (preset["primary"], preset["light_accent"])

def get_active_accent_key() -> str:
    return _active_key

def get_primary_color() -> str:
    return COLOR_PRIMARY

def get_primary_hover() -> str:
    return COLOR_PRIMARY_HOVER

def get_primary_soft() -> tuple:
    return COLOR_PRIMARY_SOFT

def get_accent_mint() -> str:
    return COLOR_ACCENT_MINT

def get_accent_bg() -> tuple:
    return COLOR_ACCENT_BG

def get_tile_bg() -> tuple:
    return COLOR_TILE_BG

def resolve_color(c) -> str:
    """Resolve a CTk (light, dark) color tuple to a single hex string for matplotlib or tk.Canvas."""
    if isinstance(c, (tuple, list)):
        is_dark = (ctk.get_appearance_mode().lower() == "dark")
        return c[1] if is_dark else c[0]
    return c

# ── Category Colors (Subtle, Modern & Dark-Mode Compatible) ───────────────────
CATEGORY_COLORS = {
    "Health & Fitness":     {"bg": ("#FEE2E2", "#450A0A"), "text": ("#991B1B", "#FCA5A5"), "dot": "#EF4444", "icon": "💪"},
    "Learning & Study":     {"bg": ("#E0E7FF", "#1E1B4B"), "text": ("#3730A3", "#C7D2FE"), "dot": "#6366F1", "icon": "📚"},
    "Mindfulness":          {"bg": ("#CCFBF1", "#042F2E"), "text": ("#115E59", "#99F6E4"), "dot": "#14B8A6", "icon": "🧘"},
    "Productivity":         {"bg": ("#FEF3C7", "#451A03"), "text": ("#92400E", "#FDE68A"), "dot": "#F59E0B", "icon": "⚡"},
    "Social":               {"bg": ("#FFEDD5", "#431407"), "text": ("#9A3412", "#FED7AA"), "dot": "#F97316", "icon": "👥"},
    "Nutrition":            {"bg": ("#DEF7EC", "#064E3B"), "text": ("#065F46", "#A7F3D0"), "dot": "#10B981", "icon": "🥗"},
    "Sleep":                {"bg": ("#F3E8FF", "#3B0764"), "text": ("#6B21A8", "#E9D5FF"), "dot": "#A855F7", "icon": "😴"},
    "Personal Development": {"bg": ("#FCE7F3", "#500724"), "text": ("#9D174D", "#FBCFE8"), "dot": "#EC4899", "icon": "🌱"},
    "Other":                {"bg": ("#F3F4F6", "#1E293B"), "text": ("#374151", "#94A3B8"), "dot": "#9CA3AF", "icon": "⭐"},
}
