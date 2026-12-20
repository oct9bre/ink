"""Create a note and open it."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.editor import editor_command, launch_editor
from ...core.models import Note
from ...core.render import display_error, display_success
from ...core.storage import Storage


def create_note(name: str) -> None:
    if editor_command() is None:
        raise typer.Exit(code=1)

    note = Note(name)
    storage = Storage(note.slug, Config(note.space).path)

    try:
        storage.create_dir()
        created = storage.create_file()
    except OSError as exc:
        display_error(f"Could not create note '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None

    if created:
        display_success(f"Created new note: {storage.filepath.name}")
    else:
        display_success(f"Note already exists: {storage.filepath.name}")

    if not launch_editor(storage.filepath):
        raise typer.Exit(code=1)
