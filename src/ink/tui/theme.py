"""The TUI's view of the shared Ink palette.

The constants live in :mod:`ink.core.palette` so CLI output and the TUI cannot
drift apart; this module keeps the TUI's existing import path.
"""

from __future__ import annotations

from ..core.palette import (
    BG,
    BLUE,
    BORDER,
    BORDER_STRONG,
    CODE_BG,
    CURSOR_LINE,
    CYAN,
    DIM,
    EDITOR_BG,
    FAINT,
    GOLD,
    GREEN,
    INPUT_BG,
    KEY,
    MAGENTA,
    ORANGE,
    PANEL,
    PANEL_DEEP,
    RED,
    SELECTED,
    SELECTION_BG,
    TAG_PALETTE,
    TEAL,
    TEXT,
    TEXT_BRIGHT,
    YELLOW,
    tag_chip,
    tag_colors,
)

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
    "RED",
    "SELECTED",
    "SELECTION_BG",
    "TAG_PALETTE",
    "TEAL",
    "TEXT",
    "TEXT_BRIGHT",
    "YELLOW",
    "tag_chip",
    "tag_colors",
]
