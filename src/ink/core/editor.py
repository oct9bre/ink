"""Launch the user's editor on a file."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .render import display_error, display_success
from .terminal import is_interactive

# Used only when neither $VISUAL nor $EDITOR says what to launch.
FALLBACK_EDITORS = ("nvim", "vim", "nano", "vi")


def _configured_editor() -> str | None:
    """The editor the user explicitly asked for, if any."""
    return os.environ.get("VISUAL") or os.environ.get("EDITOR")


def resolve_editor() -> str | None:
    """Return an installed editor, or ``None`` when there is none.

    An explicit ``$VISUAL``/``$EDITOR`` is respected even when missing: silently
    opening a different editor than the one configured would be surprising.
    Without a configured editor, fall back to the first familiar one installed.
    """
    configured = _configured_editor()
    if configured:
        return configured if shutil.which(configured) is not None else None

    for candidate in FALLBACK_EDITORS:
        if shutil.which(candidate) is not None:
            return candidate
    return None


def editor_command() -> str | None:
    """Return a usable editor, or explain why there is none."""
    configured = _configured_editor()
    editor = resolve_editor()

    if editor is None:
        if configured:
            display_error(
                f"The editor '{configured}' was not found. "
                "Set $EDITOR or $VISUAL to one that exists."
            )
        else:
            display_error(
                "No editor was found. "
                "Set $EDITOR or $VISUAL to one that exists."
            )
        return None

    if not is_interactive():
        display_error(f"The editor '{editor}' needs an interactive terminal.")
        return None

    return editor


def launch_editor(file_path: Path) -> bool:
    """Open ``file_path`` in ``$VISUAL``/``$EDITOR`` (or a detected editor).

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
