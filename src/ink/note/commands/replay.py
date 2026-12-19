"""Replay a note's recorded writing session in the terminal."""

from __future__ import annotations

import sys

import typer
from recho import StoryStorage

from ...core.config import Config
from ...core.models import Note
from ...core.render import display_error
from ...core.storage import Storage
from ...tui.echo import story_path_for


def replay_note(title: str) -> None:
    note = Note(title)
    storage = Storage(note.slug, Config(note.space).path)

    if not storage.file_exists():
        display_error(f"Note '{title}' not found.")
        raise typer.Exit(code=1)

    story_path = story_path_for(storage.filepath)
    if not story_path.exists():
        display_error(f"No recording found for note '{title}'.")
        raise typer.Exit(code=1)

    if not sys.stdout.isatty():
        display_error("`ink note replay` needs an interactive terminal.")
        raise typer.Exit(code=1)

    try:
        story = StoryStorage.load(story_path)
    except (ValueError, OSError) as exc:
        display_error(f"Could not read recording: {exc}")
        raise typer.Exit(code=1) from None

    if not story.events:
        display_error(f"Recording for note '{title}' is empty.")
        raise typer.Exit(code=1)

    from ...tui.replay import run_replay

    run_replay(storage.filepath, story)
