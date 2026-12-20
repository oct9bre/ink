from __future__ import annotations

import asyncio
from pathlib import Path

from rich.color import Color
from textual.widgets import TextArea

from ink.tui.app import InkTUI
from ink.tui.scrollbar import (
    HORIZONTAL_THUMB,
    HORIZONTAL_TRACK,
    VERTICAL_THUMB,
    VERTICAL_TRACK,
    InkScrollBarRender,
)


def write_long_note(home: Path) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / "long.md"
    path.write_text(
        "# Long\n\n"
        + "\n\n".join(
            f"Line {index} of a long note with [[other]] link."
            for index in range(1, 80)
        )
        + "\n",
        encoding="utf-8",
    )
    (notes / "other.md").write_text("# Other\n\nHello.\n", encoding="utf-8")
    return path


def test_vertical_bar_is_a_hairline_track_with_a_thicker_thumb() -> None:
    bar = InkScrollBarRender.render_bar(
        size=10,
        virtual_size=100,
        window_size=20,
        position=40,
        vertical=True,
        thickness=1,
        back_color=Color.parse("#11151f"),
        bar_color=Color.parse("#7c879c"),
    )

    assert bar.new_lines is True
    glyphs = [segment.text for segment in bar.segments]
    assert glyphs == [
        VERTICAL_TRACK,
        VERTICAL_TRACK,
        VERTICAL_TRACK,
        VERTICAL_TRACK,
        VERTICAL_THUMB,
        VERTICAL_THUMB,
        VERTICAL_TRACK,
        VERTICAL_TRACK,
        VERTICAL_TRACK,
        VERTICAL_TRACK,
    ]
    assert bar.segments[4].style.color != bar.segments[0].style.color
    assert bar.segments[0].style.meta == {"@mouse.down": "scroll_up"}
    assert bar.segments[4].style.meta == {"@mouse.down": "grab"}
    assert bar.segments[-1].style.meta == {"@mouse.down": "scroll_down"}


def test_horizontal_bar_uses_horizontal_glyphs_and_caps_height() -> None:
    bar = InkScrollBarRender.render_bar(
        size=12,
        virtual_size=40,
        window_size=12,
        position=12,
        vertical=False,
        thickness=2,
        back_color=Color.parse("#11151f"),
        bar_color=Color.parse("#7c879c"),
    )

    text = "".join(segment.text for segment in bar.segments)
    assert bar.new_lines is False
    assert VERTICAL_TRACK not in text
    assert VERTICAL_THUMB not in text
    assert HORIZONTAL_TRACK in text
    assert HORIZONTAL_THUMB in text
    assert text.count("\n") == 2


def test_ink_uses_the_quiet_scrollbar_everywhere(ink_home: Path) -> None:
    note = write_long_note(ink_home)

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause(0.2)
            editor = app.query_one("#editor", TextArea)
            bar = editor.vertical_scrollbar
            assert bar.renderer is InkScrollBarRender
            assert bar.size.width == 1
            assert editor.styles.scrollbar_color.hex.lower() == "#7c879c"
            assert editor.styles.scrollbar_color_hover.hex.lower() == "#929eb5"
            assert editor.styles.scrollbar_color_active.hex.lower() == "#8ab4f8"
            assert editor.styles.scrollbar_background.a == 0

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            preview = app.query_one("#preview")
            assert preview.vertical_scrollbar.renderer is InkScrollBarRender
            assert preview.vertical_scrollbar.size.width == 1

    asyncio.run(scenario())
