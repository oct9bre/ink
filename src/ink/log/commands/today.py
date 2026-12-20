"""Show today's log lines."""

from __future__ import annotations

from datetime import datetime

from ...core.render import display_lines
from .show import read_log_lines


def show_output() -> None:
    lines = read_log_lines()
    if not lines:
        display_lines([], "No logs yet. Write one with `ink log \"...\"`.")
        return

    today = f"{datetime.now():%Y-%m-%d}"
    todays = [line for line in lines if line.startswith(today)]
    display_lines(todays, "Nothing logged today.")
