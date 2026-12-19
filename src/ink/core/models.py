"""The records Ink stores.

A model describes a thing, not what can be done to it: a note knows its title
and slug, a log knows its text and when it was written. Creating, reading and
deleting belong to the commands and to ``Storage``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from .utils import slugify


@dataclass
class Note:
    title: str
    extension: str = ".md"
    space: str = "notes"
    slug: str = field(init=False)

    def __post_init__(self) -> None:
        self.slug = f"{slugify(self.title)}{self.extension}"


@dataclass(slots=True)
class Log:
    content: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=datetime.now)
    space: str = "logs"
