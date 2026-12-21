"""Shared chrome helpers: version, display paths and quiet key hints."""

from __future__ import annotations

from collections.abc import Iterable

from rich.text import Text

from ..core.utils import display_path
from ..core.version import ink_version
from .theme import (
    DIM,
    GREEN,
    KEY,
    MAGENTA,
    SELECTION_BG,
    SHARED_ACCENT,
    SHARED_BADGE_BG,
    SHARED_KEY,
    SHARED_KEYCAP_BG,
    SHARED_KEYCAP_EDGE,
    SHARED_KEYCAP_KEY_BG,
    SHARED_TEXT_BRIGHT,
    TEXT_BRIGHT,
)

__all__ = [
    "EXPLORE_BADGE_STYLE",
    "KEYCAP_BG",
    "KEYCAP_BORDER_LEFT",
    "KEYCAP_BORDER_RIGHT",
    "KEYCAP_EDGE",
    "KEYCAP_KEY_BG",
    "NORMAL_BADGE_STYLE",
    "REPLAY_BADGE_STYLE",
    "SHARED_BADGE_STYLE",
    "SHARED_KEYCAP_BG",
    "SHARED_KEYCAP_EDGE",
    "SHARED_KEYCAP_KEY_BG",
    "display_path",
    "fitted_key_hints",
    "hint_bar",
    "ink_version",
    "keybar_line",
    "keycap_bar",
    "keycap_bar_width",
]

# Keycap pills: a charcoal pill with a thin edge and a slightly lighter key well.
KEYCAP_BG = "#19212f"
KEYCAP_KEY_BG = "#243149"
KEYCAP_EDGE = "#3a4861"
KEYCAP_BORDER_LEFT = "▏"
KEYCAP_BORDER_RIGHT = "▕"

# Mode badges use the same pill shape, tinted to each mode's accent.
NORMAL_BADGE_STYLE = f"bold {TEXT_BRIGHT} on {SELECTION_BG}"
REPLAY_BADGE_STYLE = f"bold {GREEN} on #1d2b20"
EXPLORE_BADGE_STYLE = f"bold {MAGENTA} on #291f3c"
SHARED_BADGE_STYLE = f"bold {SHARED_ACCENT} on {SHARED_BADGE_BG}"


def hint_bar(hints: Iterable[tuple[str, str]]) -> Text:
    """A plain, muted footer line: key in soft grey, label in dim slate."""
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(f"{key} ", style=KEY)
        bar.append(label, style=DIM)
    return bar


def keycap_bar(
    hints: Iterable[tuple[str, str]], *, shared: bool = False
) -> Text:
    """A row of dark keycap pills: thin edge, bright key, muted label.

    In a shared room the pills pick up Pulse's violet palette so the footer
    belongs to the room rather than sitting in Ink's navy around it.
    """
    if shared:
        pill_bg = SHARED_KEYCAP_BG
        key_bg = SHARED_KEYCAP_KEY_BG
        edge = SHARED_KEYCAP_EDGE
        key_color = SHARED_TEXT_BRIGHT
        label_color = SHARED_KEY
    else:
        pill_bg = KEYCAP_BG
        key_bg = KEYCAP_KEY_BG
        edge = KEYCAP_EDGE
        key_color = TEXT_BRIGHT
        label_color = KEY
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(KEYCAP_BORDER_LEFT, style=f"{edge} on {pill_bg}")
        bar.append(key, style=f"bold {key_color} on {key_bg}")
        bar.append(" ", style=f"on {pill_bg}")
        bar.append(label, style=f"{label_color} on {pill_bg}")
        bar.append(KEYCAP_BORDER_RIGHT, style=f"{edge} on {pill_bg}")
    return bar


def keycap_bar_width(hints: Iterable[tuple[str, str]]) -> int:
    """Cells needed by :func:`keycap_bar`, gaps included."""
    return keycap_bar(hints).cell_len


def fitted_key_hints(
    hints: list[tuple[int, str, str]], budget: int
) -> list[tuple[str, str]]:
    """Drop lower-priority hints until the keycaps fit ``budget`` cells."""
    active = list(range(len(hints)))
    while active:
        selected = [(hints[i][1], hints[i][2]) for i in active]
        if keycap_bar_width(selected) <= budget:
            return selected
        drop = min(active, key=lambda index: (hints[index][0], index))
        active.remove(drop)
    return []


def keybar_line(
    summary: Text,
    hints: list[tuple[int, str, str]],
    width: int,
    *,
    shared: bool = False,
) -> Text:
    """Join a keybar summary and the fitted keycap pills for ``width``."""
    bar = summary.copy()
    budget = width - 4 - bar.cell_len - 2
    fitted = fitted_key_hints(hints, max(0, budget))
    if fitted:
        bar.append("  ")
        bar.append_text(keycap_bar(fitted, shared=shared))
    return bar
