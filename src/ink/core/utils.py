"""Small pure helpers: slugs and log line formatting."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path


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


MAX_LOG_LENGTH = 4096


def escape_log_content(content: str) -> str:
    """Keep one log entry on one physical line without losing newlines."""
    return (
        content.replace("\\", "\\\\")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )


def unescape_log_content(content: str) -> str:
    """Undo :func:`escape_log_content`; unknown escapes stay literal."""
    result: list[str] = []
    index = 0
    while index < len(content):
        char = content[index]
        if char == "\\" and index + 1 < len(content):
            nxt = content[index + 1]
            if nxt == "n":
                result.append("\n")
                index += 2
                continue
            if nxt == "r":
                result.append("\r")
                index += 2
                continue
            if nxt == "\\":
                result.append("\\")
                index += 2
                continue
        result.append(char)
        index += 1
    return "".join(result)


def decode_log_line(line: str) -> str:
    """Decode a stored timestamped log line for display/search."""
    prefix, sep, content = line.partition(" | ")
    if not sep:
        return line
    return f"{prefix}{sep}{unescape_log_content(content)}"


def display_path(path: Path) -> str:
    """Show a path relative to the user's home as ``~``."""
    home = str(Path.home())
    text = str(path)
    if text == home:
        return "~"
    if text.startswith(home + "/"):
        return "~" + text[len(home) :]
    return text


def elide_middle(text: str, limit: int, ellipsis: str = "…") -> str:
    """Shorten ``text`` to at most ``limit`` characters, keeping both ends.

    Paths and long note names break at their ends, not their middles: the
    folders near the note and the filename itself are what a writer reads.
    """
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    if limit <= len(ellipsis):
        return ellipsis[:limit]
    keep = limit - len(ellipsis)
    head = keep // 3
    tail = keep - head
    return text[:head] + ellipsis + (text[-tail:] if tail else "")


def compact_path(path: Path, limit: int = 64) -> str:
    """A home-relative path that cannot grow wider than ``limit`` characters."""
    return elide_middle(display_path(path), limit)


def safe_terminal_text(text: str) -> str:
    """Make stored text safe to write to a terminal.

    Tabs and printable Unicode pass through; newlines and other control
    characters (including ANSI ESC) are shown as backslash escapes so one
    entry stays on one line and cannot drive the terminal.
    """
    escaped: list[str] = []
    for char in text:
        code = ord(char)
        if char == "\t" or (code >= 0x20 and not 0x7F <= code <= 0x9F):
            escaped.append(char)
        elif char == "\n":
            escaped.append("\\n")
        elif char == "\r":
            escaped.append("\\r")
        else:
            escaped.append(f"\\x{ord(char):02x}")
    return "".join(escaped)


def log_parser(content: str, when: datetime) -> str:
    """Format one log line. The date prefix keeps logs sortable and greppable."""
    return f"{when:%Y-%m-%d %H:%M} | {escape_log_content(content)}"
