"""Small pure helpers: slugs and log line formatting."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime


def slugify(text: str) -> str:
    """Turn a title into a filename stem.

    Accents are folded rather than dropped, so ``Café Résumé`` becomes
    ``cafe-resume`` instead of ``caf-rsum``.
    """
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = ascii_text.lower().strip()
    ascii_text = re.sub(r"[^a-z0-9\s-]", "", ascii_text)
    ascii_text = re.sub(r"[\s_-]+", "-", ascii_text)
    return ascii_text.strip("-")


def log_parser(content: str, when: datetime) -> str:
    """Format one log line. The date prefix keeps logs sortable and greppable."""
    return f"{when:%Y-%m-%d %H:%M} | {content}"
