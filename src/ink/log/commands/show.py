"""Read the whole log, or search it."""

from __future__ import annotations

from ...core.config import Config
from ...core.render import display_lines
from ...core.storage import Storage


def _log_lines() -> list[str]:
    storage = Storage("logging.txt", Config("logs").path)
    if not storage.file_exists():
        return []
    return storage.read_text().splitlines()


def list_logs() -> None:
    display_lines(_log_lines(), "No logs yet. Write one with `ink log \"...\"`.")


def search_logs(query: str) -> None:
    needle = query.casefold()
    matches = [line for line in _log_lines() if needle in line.casefold()]
    display_lines(matches, f"No log lines match '{query}'.")
