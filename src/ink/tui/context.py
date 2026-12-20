"""Pure helpers that read context out of a note's Markdown.

Nothing here touches the filesystem or Textual; the TUI feeds these functions
the buffer string and renders what they return. Keeping them pure makes the
rules around fenced code, headings and wikilinks easy to test.
"""

from __future__ import annotations

import re
from datetime import datetime

from ..core.soul_markup import strip_soul_markup

_TAG_RE = re.compile(r"(?<![\w#])#([A-Za-z][\w-]*[\w]|[A-Za-z])")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*$")
_LINK_RE = re.compile(
    r"!?\[\[(?P<wiki>[^\[\]]+?)\]\]"
    r"|!?\[[^\]]*\]\((?P<md>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
)
_INLINE_CODE_RE = re.compile(r"`[^`]*`")


def _content_lines(text: str) -> list[str]:
    """Lines outside fenced code blocks."""
    lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return lines


def extract_tags(text: str) -> list[str]:
    """Hashtags in the note, in order, case-insensitively deduplicated.

    Headings (``# Title``) and anything in fenced or inline code are not tags.
    Soul directive markup is removed first so colour options such as
    ``colour=#bb9af7`` are not mistaken for Ink hashtags.
    """
    tags: list[str] = []
    seen: set[str] = set()
    for line in _content_lines(strip_soul_markup(text)):
        heading = _HEADING_RE.match(line)
        if heading:
            line = heading.group(2)
        cleaned = _INLINE_CODE_RE.sub(" ", line)
        for match in _TAG_RE.finditer(cleaned):
            tag = match.group(1)
            key = tag.casefold()
            if key not in seen:
                seen.add(key)
                tags.append(tag)
    return tags


def extract_headings(text: str) -> list[tuple[int, str]]:
    """ATX headings as ``(level, title)`` pairs, ignoring fenced code."""
    headings: list[tuple[int, str]] = []
    for line in _content_lines(text):
        match = _HEADING_RE.match(line)
        if not match:
            continue
        title = re.sub(r"\s+#+\s*$", "", match.group(2)).strip()
        if title:
            headings.append((len(match.group(1)), title))
    return headings


def extract_links(text: str) -> list[str]:
    """Note targets referenced by ``[[wikilinks]]`` or local ``.md`` links."""
    links: list[str] = []
    seen: set[str] = set()
    for line in _content_lines(text):
        cleaned = _INLINE_CODE_RE.sub(" ", line)
        for match in _LINK_RE.finditer(cleaned):
            if match.group("wiki") is not None:
                target = match.group("wiki").split("|", 1)[0].split("#", 1)[0]
            else:
                raw = match.group("md")
                if "://" in raw or raw.startswith("#"):
                    continue
                if not raw.lower().endswith(".md"):
                    continue
                target = raw.replace("\\", "/").rsplit("/", 1)[-1]
                target = target[:-3]
            target = target.strip()
            if target and target.casefold() not in seen:
                seen.add(target.casefold())
                links.append(target)
    return links


def word_count(text: str) -> int:
    """Whitespace-delimited words; empty text has zero words."""
    return len(text.split())


def format_clock(timestamp: float) -> str:
    """Local file clock time, e.g. ``05:01pm`` for the status line."""
    return datetime.fromtimestamp(timestamp).strftime("%I:%M%p").lower()


def format_note_time(timestamp: float, now: datetime | None = None) -> str:
    """A short, human timestamp: ``11:42am`` today, then ``3d ago``/``2w ago``."""
    moment = datetime.fromtimestamp(timestamp)
    current = now or datetime.now()
    days = (current.date() - moment.date()).days
    if days == 0:
        return moment.strftime("%I:%M%p").lower()
    if days == 1:
        return "1d ago"
    if 1 < days < 7:
        return f"{days}d ago"
    if 7 <= days < 28:
        return f"{days // 7}w ago"
    return moment.strftime("%Y-%m-%d")


def format_note_date(timestamp: float) -> str:
    """The full date shown in the metadata panel."""
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")
