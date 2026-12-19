"""Where Ink keeps things.

Everything lives under ``~/.ink``; each kind of record gets a namespace
directory inside it (``notes``, ``logs``). ``Config`` only resolves paths. It
never touches the filesystem — that is ``Storage``'s job.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    """Resolve the directory for one namespace.

    The base directory is computed on every access rather than at import time,
    so a changed ``$HOME`` (tests, sandboxes) is respected.
    """

    namespace: str

    BASE_NAME = ".ink"

    @property
    def base_dir(self) -> Path:
        return Path.home() / self.BASE_NAME

    @property
    def path(self) -> Path:
        return self.base_dir / self.namespace


def fzf_options(notes_dir: Path) -> list[str]:
    """Command line for the fzf picker, previewing notes with glow."""
    preview = f"glow '{notes_dir}/{{}}.md'"
    return [
        "fzf",
        "--height",
        "45%",
        "--layout",
        "reverse",
        "--border",
        "rounded",
        "--prompt",
        "📝 Select Note: ",
        "--preview",
        preview,
    ]
