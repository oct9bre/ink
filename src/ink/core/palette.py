"""The Ink palette: a muted deep-navy theme with tinted tag chips.

Colours are shared by the TUI, Rich CLI output and Textual CSS so cards,
editor highlights, help panels and tags agree on the same quiet spectrum.
Everything is plain constants: no runtime theme machinery, no dependencies.
"""

from __future__ import annotations

import zlib

__all__ = [
    "BG",
    "BLUE",
    "BORDER",
    "BORDER_STRONG",
    "CODE_BG",
    "CURSOR_LINE",
    "CYAN",
    "DIM",
    "EDITOR_BG",
    "FAINT",
    "GOLD",
    "GREEN",
    "INPUT_BG",
    "KEY",
    "MAGENTA",
    "ORANGE",
    "PANEL",
    "PANEL_DEEP",
    "PURPLE",
    "RED",
    "SELECTED",
    "SELECTION_BG",
    "SHARED_ACCENT",
    "SHARED_ACCENT_SOFT",
    "SHARED_BADGE_BG",
    "SHARED_BG",
    "SHARED_BORDER",
    "SHARED_BORDER_STRONG",
    "SHARED_CURSOR_LINE",
    "SHARED_DIM",
    "SHARED_EDITOR_BG",
    "SHARED_FAINT",
    "SHARED_KEY",
    "SHARED_KEYCAP_BG",
    "SHARED_KEYCAP_EDGE",
    "SHARED_KEYCAP_KEY_BG",
    "SHARED_PANEL",
    "SHARED_PANEL_DEEP",
    "SHARED_SELECTED",
    "SHARED_SELECTION_BG",
    "SHARED_TEXT",
    "SHARED_TEXT_BRIGHT",
    "TAG_PALETTE",
    "TEAL",
    "TEXT",
    "TEXT_BRIGHT",
    "YELLOW",
    "tag_chip",
    "tag_colors",
]

# Surfaces
BG = "#0e1117"
PANEL = "#151a24"
PANEL_DEEP = "#10141d"
EDITOR_BG = "#11151f"
CURSOR_LINE = "#171d2a"
INPUT_BG = "#10141d"
BORDER = "#252c3b"
BORDER_STRONG = "#323b4f"
SELECTED = "#1c2537"
SELECTION_BG = "#26385a"
CODE_BG = "#18202e"

# Text
KEY = "#929eb5"
TEXT = "#c6cedd"
TEXT_BRIGHT = "#e7edf9"
DIM = "#7c879c"
FAINT = "#4e586d"

# Accents (pastel, not neon)
BLUE = "#8ab4f8"
CYAN = "#7dcfff"
GREEN = "#9ece6a"
GOLD = "#e8b27a"
YELLOW = "#e0af68"
ORANGE = "#ff9e64"
RED = "#f7768e"
MAGENTA = "#bb9af7"
TEAL = "#73daca"
PURPLE = "#c792ea"

# Shared-room palette: Pulse's quieter violet room, distinct from Ink's navy.
SHARED_BG = "#0f0b1a"
SHARED_PANEL = "#171226"
SHARED_PANEL_DEEP = "#120e1f"
SHARED_EDITOR_BG = "#130f20"
SHARED_CURSOR_LINE = "#1d1630"
SHARED_BORDER = "#30264a"
SHARED_BORDER_STRONG = "#4a3a70"
SHARED_SELECTED = "#211a36"
SHARED_SELECTION_BG = "#3d2d66"
SHARED_TEXT = "#ded6f2"
SHARED_TEXT_BRIGHT = "#f1ecff"
SHARED_DIM = "#9a8db8"
SHARED_FAINT = "#61547e"
SHARED_KEY = "#b0a3cf"
SHARED_ACCENT = PURPLE
SHARED_ACCENT_SOFT = "#a98bd8"
SHARED_BADGE_BG = "#2b2045"
SHARED_KEYCAP_BG = "#1f1833"
SHARED_KEYCAP_KEY_BG = "#322650"
SHARED_KEYCAP_EDGE = "#50407a"

#: ``(foreground, tinted background)`` pairs for ``#tag`` chips.
TAG_PALETTE: tuple[tuple[str, str], ...] = (
    ("#8ab4f8", "#1c2940"),
    ("#9ece6a", "#1d2b20"),
    ("#e0af68", "#33291c"),
    ("#bb9af7", "#291f3c"),
    ("#7dcfff", "#172b37"),
    ("#ff9e64", "#33231b"),
    ("#f7768e", "#331f29"),
    ("#73daca", "#18302e"),
)


def tag_colors(tag: str) -> tuple[str, str]:
    """Stable foreground/background colours for a tag name."""
    index = zlib.crc32(tag.casefold().encode()) % len(TAG_PALETTE)
    return TAG_PALETTE[index]


def tag_chip(tag: str) -> str:
    """Rich style for a tinted tag chip: bright text on a dark tint."""
    fg, bg = tag_colors(tag)
    return f"{fg} on {bg}"
