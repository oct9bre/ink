"""Append one or more lines to the log."""

from __future__ import annotations

from collections.abc import Iterable

import typer

from ...core.models import Log
from ...core.render import display_error
from ...core.utils import MAX_LOG_LENGTH, log_parser
from .show import log_storage


def append_log_lines(contents: Iterable[str]) -> None:
    entries = list(contents)
    if not entries:
        return

    for content in entries:
        if len(content) > MAX_LOG_LENGTH:
            display_error(
                f"Log entry is too long ({len(content)} characters; "
                f"max {MAX_LOG_LENGTH})."
            )
            raise typer.Exit(code=2)

    logs = [Log(content=content) for content in entries]
    storage = log_storage()
    try:
        storage.create_dir()
        storage.create_file()
        for log in logs:
            storage.append_line(log_parser(log.content, log.created_at))
    except OSError as exc:
        display_error(f"Could not write log '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None


def get_logging(content: str) -> None:
    append_log_lines([content])
