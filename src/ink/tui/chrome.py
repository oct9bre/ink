"""Shared chrome helpers: version, display paths and quiet key hints."""

from __future__ import annotations

from collections.abc import Iterable

from rich.text import Text

from ..core.utils import display_path
from ..core.version import ink_version
from .theme import DIM, KEY, TEXT_BRIGHT

__all__ = [
    "KEYCAP_BG",
    "KEYCAP_BORDER_LEFT",
    "KEYCAP_BORDER_RIGHT",
    "KEYCAP_EDGE",
    "KEYCAP_KEY_BG",
    "display_path",
    "hint_bar",
    "ink_version",
    "keycap_bar",
    "keycap_bar_width",
]

# Keycap pills: a charcoal pill with a thin edge and a slightly lighter key well.
KEYCAP_BG = "#19212f"
KEYCAP_KEY_BG = "#243149"
KEYCAP_EDGE = "#3a4861"
KEYCAP_BORDER_LEFT = "▏"
KEYCAP_BORDER_RIGHT = "▕"


def hint_bar(hints: Iterable[tuple[str, str]]) -> Text:
    """A plain, muted footer line: key in soft grey, label in dim slate."""
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(f"{key} ", style=KEY)
        bar.append(label, style=DIM)
    return bar


def keycap_bar(hints: Iterable[tuple[str, str]]) -> Text:
    """A row of dark keycap pills: thin edge, bright key, muted label."""
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(KEYCAP_BORDER_LEFT, style=f"{KEYCAP_EDGE} on {KEYCAP_BG}")
        bar.append(key, style=f"bold {TEXT_BRIGHT} on {KEYCAP_KEY_BG}")
        bar.append(" ", style=f"on {KEYCAP_BG}")
        bar.append(label, style=f"{KEY} on {KEYCAP_BG}")
        bar.append(KEYCAP_BORDER_RIGHT, style=f"{KEYCAP_EDGE} on {KEYCAP_BG}")
    return bar


def keycap_bar_width(hints: Iterable[tuple[str, str]]) -> int:
    """Cells needed by :func:`keycap_bar`, gaps included."""
    return keycap_bar(hints).cell_len
