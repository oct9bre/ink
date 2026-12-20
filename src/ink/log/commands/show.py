"""Read, filter, and follow the log like a Unix text stream."""

from __future__ import annotations

import re
import sys
import time
from datetime import datetime

import typer

from ...core.config import Config
from ...core.render import display_error, display_lines
from ...core.storage import Storage
from ...core.utils import decode_log_line

FOLLOW_INTERVAL = 0.2


def log_storage() -> Storage:
    return Storage("logging.txt", Config("logs").path)


def read_stored_lines(storage: Storage | None = None) -> list[str]:
    """Read raw stored log lines, turning filesystem errors into exit 1."""
    storage = storage or log_storage()
    if not storage.file_exists():
        return []
    try:
        return storage.read_text().splitlines()
    except (OSError, UnicodeError) as exc:
        display_error(f"Could not read log '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None


def read_log_lines() -> list[str]:
    """Read and decode all log lines."""
    return [decode_log_line(line) for line in read_stored_lines()]


def filter_log_lines(
    lines: list[str],
    *,
    today: bool = False,
    pattern: re.Pattern[str] | None = None,
) -> list[str]:
    """Apply the read filters in the order a shell pipeline would."""
    selected = lines
    if today:
        prefix = f"{datetime.now():%Y-%m-%d}"
        selected = [line for line in selected if line.startswith(prefix)]
    if pattern is not None:
        selected = [line for line in selected if pattern.search(line)]
    return selected


def limit_lines(lines: list[str], count: int | None) -> list[str]:
    if count is None:
        return lines
    if count == 0:
        return []
    return lines[-count:]


def compile_pattern(pattern: str | None, ignore_case: bool) -> re.Pattern[str] | None:
    if pattern is None:
        return None
    try:
        return re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as exc:
        display_error(f"Invalid search pattern '{pattern}': {exc}")
        raise typer.Exit(code=2) from None


def show_logs(
    *,
    count: int | None = None,
    today: bool = False,
    pattern: re.Pattern[str] | None = None,
) -> None:
    """Print the selected log lines; nothing is printed when there is no match."""
    lines = filter_log_lines(read_log_lines(), today=today, pattern=pattern)
    if pattern is not None and not lines:
        raise typer.Exit(code=1)
    display_lines(limit_lines(lines, count), None)


def follow_logs(
    *,
    count: int | None = None,
    today: bool = False,
    pattern: re.Pattern[str] | None = None,
) -> None:
    """Print log lines and then stream entries appended while we watch."""
    storage = log_storage()
    try:
        storage.create_dir()
        storage.create_file()
    except OSError as exc:
        display_error(f"Could not open log '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None

    raw = read_stored_lines(storage)
    lines = filter_log_lines(
        [decode_log_line(line) for line in raw],
        today=today,
        pattern=pattern,
    )
    display_lines(limit_lines(lines, count), None)
    sys.stdout.flush()
    seen = len(raw)

    try:
        while True:
            time.sleep(FOLLOW_INTERVAL)
            raw = read_stored_lines(storage)
            if len(raw) < seen:
                seen = 0
            if len(raw) > seen:
                fresh = [
                    decode_log_line(line)
                    for line in raw[seen:]
                ]
                seen = len(raw)
                selected = filter_log_lines(fresh, today=today, pattern=pattern)
                if selected:
                    display_lines(selected, None)
                    sys.stdout.flush()
    except KeyboardInterrupt:
        raise typer.Exit(code=130) from None
