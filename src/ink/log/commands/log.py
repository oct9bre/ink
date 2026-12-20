"""Append one line to the log."""

from __future__ import annotations

import typer

from ...core.config import Config
from ...core.models import Log
from ...core.render import display_error
from ...core.storage import Storage
from ...core.utils import MAX_LOG_LENGTH, log_parser


def get_logging(content: str) -> None:
    if len(content) > MAX_LOG_LENGTH:
        display_error(
            f"Log entry is too long ({len(content)} characters; "
            f"max {MAX_LOG_LENGTH})."
        )
        raise typer.Exit(code=2)

    log = Log(content=content)
    storage = Storage("logging.txt", Config(log.space).path)

    try:
        storage.create_dir()
        storage.create_file()
        storage.append_line(log_parser(log.content, log.created_at))
    except OSError as exc:
        display_error(f"Could not write log '{storage.filepath}': {exc}")
        raise typer.Exit(code=1) from None
