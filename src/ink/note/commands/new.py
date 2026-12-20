"""Create a note and open it."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.editor import launch_editor, resolve_editor
from ...core.models import Note
from ...core.render import display_error, display_success
from ...core.storage import Storage
from ...core.terminal import is_interactive


def create_note(name: str) -> None:
    if not is_interactive():
        display_error("`ink note new` needs an interactive terminal.")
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

    if resolve_editor() is None:
        from ...tui.app import launch_tui

        launch_tui(storage.filepath)
        return

    if not launch_editor(storage.filepath):
        raise typer.Exit(code=1)
