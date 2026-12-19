"""List every note in the notes namespace."""

from __future__ import annotations

from ...core.config import Config
from ...core.render import display_notes_list


def list_all() -> None:
    directory = Config("notes").path

    if not directory.exists():
        display_notes_list([])
        return

    display_notes_list(sorted(directory.glob("*.md")))
