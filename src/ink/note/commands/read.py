"""Read a note in the terminal."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.models import Note
from ...core.render import display_error, display_note_content
from ...core.storage import Storage


def read_file(title: str) -> None:
    note = Note(title)
    storage = Storage(note.slug, Config(note.space).path)

    try:
        content = storage.read_text()
    except FileNotFoundError:
        display_error(f"Note '{title}' not found.")
        raise typer.Exit(code=1) from None
    except (OSError, UnicodeError) as exc:
        display_error(f"Could not read note '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None

    display_note_content(storage.filepath.name, content)
