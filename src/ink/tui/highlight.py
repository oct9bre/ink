"""Markdown colouring for the TUI editor.

Textual's ``TextArea`` gets its highlights from tree-sitter, which is an
optional install. Ink notes are Markdown, so this module maps each line to a
small set of highlight ranges with plain regexes and feeds them through the
same ``_highlights``/``TextAreaTheme.syntax_styles`` path the editor uses.
"""

from __future__ import annotations

import re
import zlib

from textual.widgets import TextArea

from .theme import TAG_PALETTE

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})(?:\s|$)")
_BULLET_RE = re.compile(r"^(\s*)([-*+]|\d+\.)(\s+)")
_TASK_RE = re.compile(r"^(\s*[-*+]\s+)(\[[ xX]\])")
_QUOTE_RE = re.compile(r"^\s*>")
_BOLD_RE = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_ITALIC_RE = re.compile(
    r"(?<!\*)\*(?!\*)(?=\S)([^*]+?)(?<=\S)\*(?!\*)"
    r"|(?<![\w_])_(?!_)(?=\S)([^_]+?)(?<=\S)_(?![\w_])"
)
_LINK_RE = re.compile(
    r"!?\[\[[^\[\]]+\]\]"
    r"|!?\[[^\]]*\]\([^)\s]+(?:\s+\"[^\"]*\")?\)"
)
_TAG_RE = re.compile(r"(?<![\w#])#([A-Za-z][\w-]*[\w]|[A-Za-z])")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")

TAG_STYLE_COUNT = len(TAG_PALETTE)


def _tag_style(tag: str) -> str:
    index = zlib.crc32(tag.casefold().encode()) % TAG_STYLE_COUNT
    return f"md.tag_{index}"


def markdown_spans(text: str) -> list[list[tuple[int, int, str]]]:
    """Return ``(start, end, style_name)`` column spans for each line."""
    rows: list[list[tuple[int, int, str]]] = []
    in_fence = False

    for line in text.split("\n"):
        spans: list[tuple[int, int, str]] = []
        if _FENCE_RE.match(line):
            spans.append((0, len(line), "md.fence"))
            in_fence = not in_fence
            rows.append(spans)
            continue
        if in_fence:
            if line:
                spans.append((0, len(line), "md.codeblock"))
            rows.append(spans)
            continue

        if _QUOTE_RE.match(line):
            spans.append((0, len(line), "md.quote"))

        heading = _HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            spans.append((0, len(line), f"md.h{level}"))
        else:
            bullet = _BULLET_RE.match(line)
            if bullet:
                spans.append((bullet.start(2), bullet.end(2), "md.bullet"))
            task = _TASK_RE.match(line)
            if task:
                name = "md.task_done" if "x" in task.group(2).lower() else "md.task_todo"
                spans.append((task.start(), task.end(), name))

        for match in _LINK_RE.finditer(line):
            spans.append((match.start(), match.end(), "md.link"))
        for match in _BOLD_RE.finditer(line):
            spans.append((match.start(), match.end(), "md.bold"))
        for match in _ITALIC_RE.finditer(line):
            spans.append((match.start(), match.end(), "md.italic"))
        for match in _TAG_RE.finditer(line):
            spans.append((match.start(), match.end(), _tag_style(match.group(1))))
        # Inline code is applied last so it overrides bold/tag styling inside it.
        for match in _INLINE_CODE_RE.finditer(line):
            spans.append((match.start(), match.end(), "md.code"))

        rows.append(spans)
    return rows


def _byte_offset(line: str, column: int) -> int:
    return len(line[:column].encode("utf-8"))


class MarkdownTextArea(TextArea):
    """A TextArea whose highlights are computed from Markdown syntax."""

    def _build_highlight_map(self) -> None:
        line_cache = getattr(self, "_line_cache", None)
        if line_cache is not None:
            line_cache.clear()
        highlights = getattr(self, "_highlights", None)
        if highlights is None:
            return
        highlights.clear()

        lines = self.text.split("\n")
        for row, spans in enumerate(markdown_spans(self.text)):
            line = lines[row]
            for start, end, name in spans:
                highlights[row].append(
                    (_byte_offset(line, start), _byte_offset(line, end), name)
                )
