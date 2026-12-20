"""Shared chrome helpers: version, display paths and quiet key hints."""

from __future__ import annotations

from collections.abc import Iterable
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from rich.text import Text

from .theme import DIM, KEY


def ink_version() -> str:
    try:
        return version("ink-cli")
    except PackageNotFoundError:
        return "dev"


def display_path(path: Path) -> str:
    home = str(Path.home())
    text = str(path)
    if text == home:
        return "~"
    if text.startswith(home + "/"):
        return "~" + text[len(home) :]
    return text


def hint_bar(hints: Iterable[tuple[str, str]]) -> Text:
    """A plain, muted footer line: key in soft grey, label in dim slate."""
    bar = Text()
    for index, (key, label) in enumerate(hints):
        if index:
            bar.append(" ")
        bar.append(f"{key} ", style=KEY)
        bar.append(label, style=DIM)
    return bar
