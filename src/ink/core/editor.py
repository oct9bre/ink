"""Launch the user's editor on a file."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .render import display_error, display_success


def launch_editor(file_path: Path) -> bool:
    """Open ``file_path`` in ``$EDITOR`` (nvim by default).

    Returns ``True`` when the editor ran, ``False`` when it was missing or
    failed. The caller decides whether that is fatal.
    """
    editor = os.environ.get("EDITOR", "nvim")

    if shutil.which(editor) is None:
        display_error(
            f"The editor '{editor}' was not found. Set $EDITOR to one that exists."
        )
        return False

    try:
        subprocess.run([editor, str(file_path)], check=True)
    except subprocess.CalledProcessError:
        display_error(f"'{editor}' exited with an error.")
        return False

    display_success("Edits saved.")
    return True
