"""Append one line to the log."""

from __future__ import annotations

from ...core.config import Config
from ...core.models import Log
from ...core.storage import Storage
from ...core.utils import log_parser


def get_logging(content: str) -> None:
    log = Log(content=content)
    storage = Storage("logging.txt", Config(log.space).path)

    storage.create_dir()
    storage.create_file()
    storage.append_line(log_parser(log.content, log.created_at))
