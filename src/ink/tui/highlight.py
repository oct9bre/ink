"""Markdown colouring for the TUI editor.

Textual's ``TextArea`` gets its highlights from tree-sitter, which is an
optional install. Ink notes are Markdown, so this module maps each line to a
small set of highlight ranges with plain regexes and feeds them through the
same ``_highlights``/``TextAreaTheme.syntax_styles`` path the editor uses.
"""

from __future__ import annotations

import re
import zlib
from collections.abc import Sequence
from typing import ClassVar

from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from shard.core.markup import mask_soul_markup
from textual.binding import Binding
from textual.strip import Strip
from textual.widgets import TextArea

from .theme import (
    BLUE,
    CODE_BG,
    CYAN,
    DIM,
    EDITOR_BG,
    FAINT,
    GOLD,
    GREEN,
    MAGENTA,
    ORANGE,
    TAG_PALETTE,
    TEAL,
    TEXT,
    YELLOW,
)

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

#: The one definition of how Markdown looks, shared by the editor's
#: ``TextAreaTheme`` and the replay view's Rich text.
MARKDOWN_STYLES: dict[str, Style] = {
    "md.h1": Style(bold=True, color=BLUE),
    "md.h2": Style(bold=True, color=CYAN),
    "md.h3": Style(bold=True, color=MAGENTA),
    "md.h4": Style(bold=True, color=GREEN),
    "md.h5": Style(bold=True, color=YELLOW),
    "md.h6": Style(bold=True, color=ORANGE),
    "md.bold": Style(bold=True, color=GOLD),
    "md.italic": Style(italic=True, color=MAGENTA),
    "md.code": Style(color=GREEN, bgcolor=CODE_BG),
    "md.codeblock": Style(color=TEAL),
    "md.fence": Style(color=FAINT),
    "md.link": Style(color=CYAN, underline=True),
    "md.quote": Style(italic=True, color=DIM),
    "md.bullet": Style(bold=True, color=BLUE),
    "md.task_done": Style(bold=True, color=GREEN),
    "md.task_todo": Style(bold=True, color=YELLOW),
    **{
        f"md.tag_{index}": Style(color=fg)
        for index, (fg, _bg) in enumerate(TAG_PALETTE)
    },
}


def _tag_style(tag: str) -> str:
    index = zlib.crc32(tag.casefold().encode()) % TAG_STYLE_COUNT
    return f"md.tag_{index}"


def markdown_spans(text: str) -> list[list[tuple[int, int, str]]]:
    """Return ``(start, end, style_name)`` column spans for each line."""
    rows: list[list[tuple[int, int, str]]] = []
    in_fence = False
    masked_lines = mask_soul_markup(text).split("\n")

    for index, line in enumerate(text.split("\n")):
        masked = masked_lines[index]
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

        if _QUOTE_RE.match(masked):
            spans.append((0, len(line), "md.quote"))

        heading = _HEADING_RE.match(masked)
        if heading:
            if masked.lstrip().startswith("#") and line.lstrip().startswith("#"):
                spans.append((0, len(line), f"md.h{len(heading.group(1))}"))
        else:
            bullet = _BULLET_RE.match(masked)
            if bullet:
                spans.append((bullet.start(2), bullet.end(2), "md.bullet"))
            task = _TASK_RE.match(masked)
            if task:
                name = "md.task_done" if "x" in task.group(2).lower() else "md.task_todo"
                spans.append((task.start(), task.end(), name))

        for match in _LINK_RE.finditer(masked):
            spans.append((match.start(), match.end(), "md.link"))
        for match in _BOLD_RE.finditer(masked):
            spans.append((match.start(), match.end(), "md.bold"))
        for match in _ITALIC_RE.finditer(masked):
            spans.append((match.start(), match.end(), "md.italic"))
        for match in _TAG_RE.finditer(masked):
            spans.append((match.start(), match.end(), _tag_style(match.group(1))))
        # Inline code is applied last so it overrides bold/tag styling inside it.
        for match in _INLINE_CODE_RE.finditer(masked):
            spans.append((match.start(), match.end(), "md.code"))

        rows.append(spans)
    return rows


def markdown_text(text: str) -> Text:
    """Render Markdown as Rich text with the editor's own syntax colours.

    Replay shows the note source as it changes; using ``MARKDOWN_STYLES``
    keeps those colours identical to the editor's highlighted source view.
    """
    styled = Text(style=TEXT)
    lines = text.split("\n")
    for index, (line, spans) in enumerate(zip(lines, markdown_spans(text))):
        if index:
            styled.append("\n")
        offset = len(styled)
        styled.append(line)
        for start, end, name in spans:
            if end > start:
                styled.stylize(MARKDOWN_STYLES[name], offset + start, offset + end)
    return styled


def _byte_offset(line: str, column: int) -> int:
    return len(line[:column].encode("utf-8"))


#: Zen mode fades everything outside the paragraph being written.
ZEN_DIM_STYLE = Style(dim=True)


def zen_paragraph_rows(lines: Sequence[str], row: int) -> tuple[int, int]:
    """Document rows ``[start, end)`` of the paragraph holding ``row``.

    A paragraph is a run of consecutive non-blank lines. A blank line is its
    own one-row paragraph, so the prose around it stays faded until you type.
    """
    row = max(0, min(row, len(lines) - 1))

    def blank(index: int) -> bool:
        return not lines[index].strip()

    if blank(row):
        return row, row + 1
    start = row
    while start > 0 and not blank(start - 1):
        start -= 1
    end = row + 1
    while end < len(lines) and not blank(end):
        end += 1
    return start, end


class MarkdownTextArea(TextArea):
    """A TextArea whose highlights are computed from Markdown syntax."""

    BINDINGS: ClassVar[list[Binding]] = [
        *[binding for binding in TextArea.BINDINGS if binding.action != "copy"],
        # Most terminals cannot tell Ctrl+Shift+C from Ctrl+C, so Ctrl+C
        # copies a selection and only quits when there is nothing selected.
        Binding("ctrl+c", "copy_or_quit", "Copy", show=False),
        Binding("super+c,ctrl+shift+c", "copy", "Copy", show=False),
    ]

    REMOTE_BLINK_SECONDS = 0.5
    zen_focus: bool = False
    _zen_rows_cache: tuple[int, int] | None = None

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._remote_cursors: list[tuple[int, int, str, bool]] = []
        self._remote_blink_visible = True
        self._remote_blink_timer = None
        self.zen_focus = False
        self._zen_rows_cache = None

    def set_zen_focus(self, focus: bool) -> None:
        """Fade every paragraph except the one holding the cursor."""
        if self.zen_focus == focus:
            return
        self.zen_focus = focus
        self._zen_rows_cache = None
        self.refresh()

    def _watch_selection(self, previous_selection, selection) -> None:
        super()._watch_selection(previous_selection, selection)
        self._zen_rows_cache = None
        if self.zen_focus:
            self.refresh()

    def _zen_row_range(self) -> tuple[int, int]:
        if self._zen_rows_cache is None:
            self._zen_rows_cache = zen_paragraph_rows(
                self.document.lines, self.cursor_location[0]
            )
        return self._zen_rows_cache

    def _zen_paragraph_span(self) -> tuple[int, int]:
        """Visual lines ``(start_y, end_y)``, inclusive, of the live paragraph.

        The document rows are cached per cursor position, but the visual span
        is mapped through the current wrap each time: entering zen or resizing
        the terminal changes the wrap width without touching the text.
        """
        start, end = self._zen_row_range()
        wrapped = self.wrapped_document
        start_y = wrapped.location_to_offset((start, 0)).y
        last_row = min(max(end - 1, 0), self.document.line_count - 1)
        last_column = len(self.document.get_line(last_row))
        end_y = wrapped.location_to_offset((last_row, last_column)).y
        return start_y, end_y

    def _zen_dimmed(self, absolute_y: int) -> bool:
        start_y, end_y = self._zen_paragraph_span()
        return not start_y <= absolute_y <= end_y

    def on_mount(self) -> None:
        self._remote_blink_timer = self.set_interval(
            self.REMOTE_BLINK_SECONDS,
            self._toggle_remote_blink,
            pause=True,
        )
        if self._remote_cursors:
            self._remote_blink_timer.resume()

    def set_remote_cursors(
        self, cursors: list[tuple[int, int, str, bool]]
    ) -> None:
        """Draw other writers' cursors at ``(row, column, colour, veiled)``.

        The marker is painted over the character cell under the cursor rather
        than inserted into the text, so both screens still hold one shared
        buffer and no phantom characters leak into a copy or save. Like Ink's
        own cursor it blinks; each writer's marker is a block in their accent
        colour rather than a static underscore.
        """
        if cursors == self._remote_cursors:
            return
        self._remote_cursors = list(cursors)
        cache = getattr(self, "_line_cache", None)
        if cache is not None:
            cache.clear()
        self._remote_blink_visible = True
        if self._remote_blink_timer is not None:
            if self._remote_cursors:
                self._remote_blink_timer.resume()
                self._remote_blink_timer.reset()
            else:
                self._remote_blink_timer.pause()
        self.refresh()

    def _remote_cursor_offsets(self) -> list[tuple[int, int]]:
        """Visual ``(y, x)`` for each remote cursor, clamped to the text."""
        lines = self.text.split("\n")
        offsets: list[tuple[int, int]] = []
        for row, column, _color, _veiled in self._remote_cursors:
            row = max(0, min(row, len(lines) - 1))
            column = max(0, min(column, len(lines[row])))
            offset = self.wrapped_document.location_to_offset((row, column))
            offsets.append((offset.y, offset.x))
        return offsets

    def _toggle_remote_blink(self) -> None:
        if not self._remote_cursors:
            return
        self._remote_blink_visible = not self._remote_blink_visible
        for y, _x in self._remote_cursor_offsets():
            self.refresh_lines(y)

    async def action_copy_or_quit(self) -> None:
        """Copy a selection on Ctrl+C; quit only when nothing is selected."""
        if self.selected_text:
            self.action_copy()
            return
        await self.app.action_quit()

    def render_line(self, y: int) -> Strip:
        strip = super().render_line(y)
        scroll_x, scroll_y = self.scroll_offset
        absolute_y = scroll_y + y
        if self.zen_focus and self._zen_dimmed(absolute_y):
            strip = strip.apply_style(ZEN_DIM_STYLE)
        if not self._remote_cursors:
            return strip
        gutter_width = self.gutter_width if self.show_line_numbers else 0
        lines = self.text.split("\n")
        for row, column, color, veiled in self._remote_cursors:
            row = max(0, min(row, len(lines) - 1))
            column = max(0, min(column, len(lines[row])))
            offset = self.wrapped_document.location_to_offset((row, column))
            x = offset.x + gutter_width
            if not self.soft_wrap:
                x -= scroll_x
            if offset.y != absolute_y or x < 0 or x >= strip.cell_length:
                continue
            if veiled:
                style = Style(color=DIM, underline=True)
            elif self._remote_blink_visible:
                # A solid block in the writer's accent, like Ink's own cursor.
                style = Style(color=EDITOR_BG, bgcolor=color, bold=True)
            else:
                # The off-beat keeps a coloured underline, so the cursor
                # pulses instead of vanishing while you look at the screen.
                style = Style(color=color, bold=True, underline=True)
            left = strip.crop(0, x)
            cell = strip.crop(x, x + 1)
            # Apply the cursor style *after* the cell's Markdown style so its
            # colour and background actually win over the syntax colours.
            cell = Strip(
                [
                    Segment(segment.text, segment.style + style, segment.control)
                    for segment in cell._segments
                ],
                cell.cell_length,
            )
            right = strip.crop(x + 1, strip.cell_length)
            strip = Strip.join([left, cell, right])
        return strip

    def _build_highlight_map(self) -> None:
        self._zen_rows_cache = None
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
