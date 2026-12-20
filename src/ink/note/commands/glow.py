"""Render a note with glow, if it is installed."""

from __future__ import annotations

import shutil
import subprocess

import typer

from ...core.config import Config
from ...core.models import Note
from ...core.render import display_error
from ...core.storage import Storage


def glow_file(title: str) -> None:
    note = Note(title)
    storage = Storage(note.slug, Config(note.space).path)

    if shutil.which("glow") is None:
        display_error(
            "'glow' is not installed. Get it from github.com/charmbracelet/glow"
        )
        raise typer.Exit(code=1)

    if not storage.file_exists():
        display_error(f"Note '{title}' not found.")
        raise typer.Exit(code=1)

    result = subprocess.run(["glow", str(storage.filepath)], check=False)
    if result.returncode != 0:
        display_error(f"glow exited with status {result.returncode}.")
        raise typer.Exit(code=1)
