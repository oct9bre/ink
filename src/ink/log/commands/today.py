"""Show today's log lines."""

from __future__ import annotations

from datetime import datetime

from ...core.config import Config
from ...core.render import display_lines
from ...core.storage import Storage


def show_output() -> None:
    storage = Storage("logging.txt", Config("logs").path)

    if not storage.file_exists():
        display_lines([], "No logs yet. Write one with `ink log \"...\"`.")
        return

    today = f"{datetime.now():%Y-%m-%d}"
    lines = [line for line in storage.read_text().splitlines() if line.startswith(today)]
    display_lines(lines, "Nothing logged today.")
