"""Shared chrome helpers: version, display paths and quiet key hints."""

from __future__ import annotations

from collections.abc import Iterable

from rich.text import Text

from ..core.utils import display_path
from ..core.version import ink_version
from .theme import DIM, KEY

__all__ = ["display_path", "hint_bar", "ink_version"]


def hint_bar(hints: Iterable[tuple[str, str]]) -> Text:
    """A plain, muted footer line: key in soft grey, label in dim slate."""
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(f"{key} ", style=KEY)
        bar.append(label, style=DIM)
    return bar
