"""Pick a note with fzf and render it."""

from __future__ import annotations

import shutil
import subprocess

from ...core.config import Config, fzf_options
from ...core.render import display_error
from ..commands.glow import glow_file


def fuzzy_select() -> None:
    if shutil.which("fzf") is None:
        display_error("'fzf' is not installed. Get it from github.com/junegunn/fzf")
        return

    directory = Config("notes").path
    notes = sorted(note.stem for note in directory.glob("*.md"))

    if not notes:
        display_error("No notes to select.")
        return

    result = subprocess.run(
        fzf_options(directory),
        input="\n".join(notes),
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )

    if result.returncode != 0 or not result.stdout.strip():
        print("Selection cancelled.")
        return

    glow_file(result.stdout.strip())
