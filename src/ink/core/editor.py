"""Launch the user's editor on a file."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .render import display_error, display_success


def editor_command() -> str | None:
    """Return a usable editor, or explain why there is none."""
    editor = os.environ.get("EDITOR", "nvim")

    if shutil.which(editor) is None:
        display_error(
            f"The editor '{editor}' was not found. Set $EDITOR to one that exists."
        )
        return None

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        display_error(f"The editor '{editor}' needs an interactive terminal.")
        return None

    return editor


def launch_editor(file_path: Path) -> bool:
    """Open ``file_path`` in ``$EDITOR`` (nvim by default).

    Returns ``True`` when the editor ran, ``False`` when it was missing or
    failed. The caller decides whether that is fatal.
    """
    editor = editor_command()
    if editor is None:
        return False

    try:
        subprocess.run([editor, str(file_path)], check=True)
    except subprocess.CalledProcessError:
        display_error(f"'{editor}' exited with an error.")
        return False

    display_success("Edits saved.")
    return True
