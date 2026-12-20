"""Ink's scrollbar: a hairline track with a quiet line thumb.

Textual's default scrollbar is a solid slab of colour. Ink's cards are built
from one-cell hairline rules, so a scrollbar drawn as a faint vertical (or
horizontal) line with a heavier thumb belongs to the same family. The colours
still come from the usual CSS ``scrollbar-*`` properties, so hover and drag
states can brighten the thumb without a second palette.
"""

from __future__ import annotations

from typing import ClassVar

from rich.color import Color
from rich.console import Console, ConsoleOptions, RenderResult
from rich.segment import Segment, Segments
from rich.style import Style
from textual.color import Color as TextualColor
from textual.scrollbar import ScrollBar, ScrollBarRender

VERTICAL_TRACK = "│"
VERTICAL_THUMB = "┃"
HORIZONTAL_TRACK = "─"
HORIZONTAL_THUMB = "━"

_DEFAULT_BACK = Color.parse("#11151f")
_DEFAULT_BAR = Color.parse("#7c879c")


def _textual_color(
    color: Color | None, fallback: str, *, foreground: bool
) -> TextualColor:
    if color is None:
        return TextualColor.parse(fallback)
    return TextualColor.from_rich_color(color, foreground=foreground)


class InkScrollBarRender(ScrollBarRender):
    """Draw a slim scrollbar with a hairline track and a heavier thumb."""

    VERTICAL_BARS: ClassVar[list[str]] = [VERTICAL_THUMB]
    HORIZONTAL_BARS: ClassVar[list[str]] = [HORIZONTAL_THUMB]
    BLANK_GLYPH: ClassVar[str] = " "

    def _bar_segments(
        self,
        *,
        size: int,
        virtual_size: float,
        window_size: float,
        position: float,
        thickness: int,
        vertical: bool,
        back_color: Color,
        bar_color: Color,
    ) -> list[Segment]:
        total = max(0, int(size))
        width = max(1, int(thickness))
        track_glyph = VERTICAL_TRACK if vertical else HORIZONTAL_TRACK
        thumb_glyph = VERTICAL_THUMB if vertical else HORIZONTAL_THUMB

        background = _textual_color(
            back_color if back_color is not None else _DEFAULT_BACK,
            "#11151f",
            foreground=False,
        )
        thumb = _textual_color(
            bar_color if bar_color is not None else _DEFAULT_BAR,
            "#7c879c",
            foreground=True,
        )
        track = background.blend(thumb, 0.28)

        track_style = Style(color=track.rich_color, bgcolor=background.rich_color)
        thumb_style = Style(
            color=thumb.rich_color,
            bgcolor=background.rich_color,
            meta={"@mouse.down": "grab"},
        )
        up_style = track_style + Style(meta={"@mouse.down": "scroll_up"})
        down_style = track_style + Style(meta={"@mouse.down": "scroll_down"})

        if not total:
            return []
        if not window_size or not virtual_size or virtual_size <= window_size:
            blank = Segment(" " * width, Style(bgcolor=background.rich_color))
            return [blank] * total

        thumb_cells = max(1, min(total, round(total * window_size / virtual_size)))
        max_start = max(0, total - thumb_cells)
        scroll_range = virtual_size - window_size
        ratio = (
            0.0 if scroll_range <= 0 else min(1.0, max(0.0, position / scroll_range))
        )
        start = round(ratio * max_start)
        end = start + thumb_cells

        segments: list[Segment] = []
        for index in range(total):
            if start <= index < end:
                glyph = thumb_glyph * (width if vertical else 1)
                segments.append(Segment(glyph, thumb_style))
            else:
                glyph = track_glyph * (width if vertical else 1)
                style = up_style if index < start else down_style
                segments.append(Segment(glyph, style))
        return segments

    @classmethod
    def render_bar(
        cls,
        size: int = 25,
        virtual_size: float = 50,
        window_size: float = 20,
        position: float = 0,
        thickness: int = 1,
        vertical: bool = True,
        back_color: Color | None = None,
        bar_color: Color | None = None,
    ) -> Segments:
        segments = cls()._bar_segments(
            size=size,
            virtual_size=virtual_size,
            window_size=window_size,
            position=position,
            thickness=thickness,
            vertical=vertical,
            back_color=back_color,
            bar_color=bar_color,
        )
        if vertical:
            return Segments(segments, new_lines=True)
        rows = max(1, int(thickness))
        return Segments((segments + [Segment.line()]) * rows, new_lines=False)

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        size = (
            (options.height or console.height)
            if self.vertical
            else (options.max_width or console.width)
        )
        thickness = (
            (options.max_width or console.width)
            if self.vertical
            else (options.height or console.height)
        )

        style = console.get_style(self.style)
        bar = self.render_bar(
            size=size,
            window_size=self.window_size,
            virtual_size=self.virtual_size,
            position=self.position,
            thickness=thickness,
            vertical=self.vertical,
            back_color=style.bgcolor or Color.parse("#11151f"),
            bar_color=style.color or _DEFAULT_BAR,
        )
        yield bar


def use_ink_scrollbar() -> None:
    """Install Ink's renderer for every Textual scrollbar in this process."""
    ScrollBar.renderer = InkScrollBarRender
