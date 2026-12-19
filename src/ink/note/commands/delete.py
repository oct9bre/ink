"""Delete a note."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.models import Note
from ...core.render import display_error, display_success
from ...core.storage import Storage


def delete_file(name: str) -> None:
    note = Note(name)
    storage = Storage(note.slug, Config(note.space).path)

    if not storage.file_exists():
        display_error(f"There is no note named '{name}'.")
        raise typer.Exit(code=1)

    storage.delete()
    display_success(f"Deleted note: {name}")
