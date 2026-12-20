"""Open an existing note in the editor."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.editor import launch_editor, resolve_editor
from ...core.models import Note
from ...core.render import display_error
from ...core.storage import Storage
from ...core.terminal import is_interactive


def edit_file(name: str) -> None:
    note = Note(name)
    storage = Storage(note.slug, Config(note.space).path)

    if not storage.file_exists():
        display_error(f"{name} does not exist!")
        raise typer.Exit(code=1)

    if resolve_editor() is None:
        if not is_interactive():
            display_error("`ink note edit` needs an interactive terminal.")
            raise typer.Exit(code=1)
        from ...tui.app import launch_tui

        launch_tui(storage.filepath)
        return

    if not launch_editor(storage.filepath):
        raise typer.Exit(code=1)
