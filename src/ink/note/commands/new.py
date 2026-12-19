"""Create a note and open it."""

from __future__ import annotations

from ...core.config import Config
from ...core.editor import launch_editor
from ...core.models import Note
from ...core.render import display_success
from ...core.storage import Storage


def create_note(name: str) -> None:
    note = Note(name)
    storage = Storage(note.slug, Config(note.space).path)

    storage.create_dir()
    created = storage.create_file()

    if created:
        display_success(f"Created new note: {storage.filepath.name}")
    else:
        display_success(f"Note already exists: {storage.filepath.name}")

    launch_editor(storage.filepath)
