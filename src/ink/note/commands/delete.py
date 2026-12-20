"""Delete a note."""

from __future__ import annotations

import sys

import typer

from ...core.config import Config
from ...core.models import Note
from ...core.render import display_error, display_success
from ...core.storage import Storage


def delete_file(name: str, yes: bool = False) -> None:
    note = Note(name)
    storage = Storage(note.slug, Config(note.space).path)

    if not storage.file_exists():
        display_error(f"There is no note named '{name}'.")
        raise typer.Exit(code=1)

    if not yes:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            display_error(
                f"Refusing to delete note '{name}' without --yes in a "
                "non-interactive terminal."
            )
            raise typer.Exit(code=1)
        typer.confirm(f"Delete note '{name}'?", abort=True, err=True)

    try:
        storage.delete()
    except OSError as exc:
        display_error(f"Could not delete note '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None
    display_success(f"Deleted note: {name}")
