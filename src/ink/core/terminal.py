"""Whether Ink can expect a person at the other end of the terminal."""

from __future__ import annotations

import sys


def is_interactive() -> bool:
    """True when both stdin and stdout are attached to a terminal."""
    return sys.stdin.isatty() and sys.stdout.isatty()
