"""Read the whole log, or search it."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.render import display_error, display_lines
from ...core.storage import Storage
from ...core.utils import decode_log_line


def read_log_lines() -> list[str]:
    """Read and decode all log lines, turning filesystem errors into exit 1."""
    storage = Storage("logging.txt", Config("logs").path)
    if not storage.file_exists():
        return []
    try:
        raw_lines = storage.read_text().splitlines()
    except (OSError, UnicodeError) as exc:
        display_error(f"Could not read log '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None
    return [decode_log_line(line) for line in raw_lines]


def list_logs() -> None:
    display_lines(read_log_lines(), "No logs yet. Write one with `ink log \"...\"`.")


def search_logs(query: str) -> None:
    needle = query.casefold()
    matches = [line for line in read_log_lines() if needle in line.casefold()]
    display_lines(matches, f"No log lines match '{query}'.")
