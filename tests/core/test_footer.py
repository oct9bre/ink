from __future__ import annotations

import asyncio
import os
from pathlib import Path

from textual.widgets import Static, TextArea

from ink.tui.app import CommandPalette, InkTUI
from ink.tui.chrome import (
    KEYCAP_BG,
    KEYCAP_BORDER_LEFT,
    KEYCAP_BORDER_RIGHT,
    KEYCAP_EDGE,
    KEYCAP_KEY_BG,
    keycap_bar,
    keycap_bar_width,
)
from ink.tui.context import format_clock
from ink.tui.theme import GREEN, SELECTION_BG, TEXT_BRIGHT, YELLOW


def write_note_at(home: Path, name: str, text: str, mtime: float) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def widget_text(widget: Static) -> str:
    content = widget.content
    return content.plain if hasattr(content, "plain") else str(content)


def test_keycap_pill_uses_edges_key_well_and_muted_label() -> None:
    bar = keycap_bar([("^N", "New"), ("^S", "Save")])
    assert bar.plain == (
        f"{KEYCAP_BORDER_LEFT}^N New{KEYCAP_BORDER_RIGHT} "
        f"{KEYCAP_BORDER_LEFT}^S Save{KEYCAP_BORDER_RIGHT}"
    )
    assert bar.cell_len == keycap_bar_width([("^N", "New"), ("^S", "Save")])

    styles = {bar.plain[span.start : span.end]: str(span.style) for span in bar.spans}
    assert f"bold {TEXT_BRIGHT} on {KEYCAP_KEY_BG}" in styles["^N"]
    assert f"on {KEYCAP_BG}" in styles["New"]
    assert f"{KEYCAP_EDGE} on {KEYCAP_BG}" in styles[KEYCAP_BORDER_LEFT]
    assert f"{KEYCAP_EDGE} on {KEYCAP_BG}" in styles[KEYCAP_BORDER_RIGHT]


def test_status_line_shows_file_context_and_live_cursor(ink_home: Path) -> None:
    base = 1_700_000_000.0
    note = write_note_at(ink_home, "welcome.md", "hello world\nsecond line", base + 100)
    write_note_at(ink_home, "older.md", "older", base)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            assert app.current_path == note
            left = app.query_one("#status-left", Static)
            right = app.query_one("#status-right", Static)
            editor = app.query_one("#editor", TextArea)

            assert left.size.height == 1
            assert right.size.height == 1
            assert widget_text(left) == (
                "~/.ink/notes/welcome.md • UTF-8 • Markdown • saved "
                + format_clock(note.stat().st_mtime)
            )
            save_spans = [
                str(span.style)
                for span in left.content.spans
                if left.content.plain[span.start : span.end] == "saved"
            ]
            assert save_spans and GREEN in save_spans[0]

            editor.move_cursor((1, 6))
            await pilot.pause(0.1)
            assert widget_text(right) == "Ln 2, Col 7  (82%)  [Esc] menu"

            await pilot.press("!")
            await pilot.pause(0.1)
            assert widget_text(left).endswith("• edited")
            edited_spans = [
                str(span.style)
                for span in left.content.spans
                if left.content.plain[span.start : span.end] == "edited"
            ]
            assert edited_spans and YELLOW in edited_spans[0]

            await pilot.press("ctrl+s")
            await pilot.pause(0.1)
            assert widget_text(left) == (
                "~/.ink/notes/welcome.md • UTF-8 • Markdown • saved "
                + format_clock(note.stat().st_mtime)
            )

    asyncio.run(scenario())


def test_keybar_shows_mode_position_words_and_keycap_pills(
    ink_home: Path,
) -> None:
    base = 1_700_000_000.0
    write_note_at(ink_home, "welcome.md", "hello brave new world", base + 100)
    write_note_at(ink_home, "older.md", "older", base)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            keybar = app.query_one("#keybar", Static)
            assert keybar.size.height == 1
            plain = widget_text(keybar)

            assert " NORMAL " in plain
            assert "1/2: welcome.md" in plain
            assert "4 words" in plain
            for key, label in (
                ("^N", "New"),
                ("^F", "Find"),
                ("^S", "Save"),
                ("^T", "Preview"),
                ("^R", "Replay"),
                ("^G", "Explore"),
                ("^P", "Cmds"),
                ("^B", "Sidebar"),
                ("^Q", "Quit"),
            ):
                assert (
                    f"{KEYCAP_BORDER_LEFT}{key} {label}{KEYCAP_BORDER_RIGHT}" in plain
                )

            styles = [
                (plain[span.start : span.end], str(span.style))
                for span in keybar.content.spans
            ]
            assert any(
                text == " NORMAL " and f"on {SELECTION_BG}" in style
                for text, style in styles
            )
            assert any(
                text == "^N" and f"on {KEYCAP_KEY_BG}" in style
                for text, style in styles
            )
            assert any(
                text == "New" and f"on {KEYCAP_BG}" in style for text, style in styles
            )

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            assert "^T Edit" in widget_text(keybar)
            assert "^T Preview" not in widget_text(keybar)

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            assert "^T Preview" in widget_text(keybar)

    asyncio.run(scenario())


def test_footer_fits_and_keycaps_drop_secondary_hints(ink_home: Path) -> None:
    write_note_at(ink_home, "welcome.md", "hello world", 1_700_000_000.0)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            keybar = app.query_one("#keybar", Static)
            assert keybar.content.cell_len <= 140 - 4
            assert "^G Explore" in widget_text(keybar)
            assert "^B Sidebar" in widget_text(keybar)

            await pilot.resize_terminal(120, 34)
            await pilot.pause(0.2)
            plain = widget_text(keybar)
            assert keybar.content.cell_len <= 120 - 4
            assert "^N New" in plain
            assert "^T Preview" in plain
            assert "^Q Quit" in plain
            assert "^B Sidebar" not in plain
            assert "^G Explore" not in plain

            left = app.query_one("#status-left", Static)
            right = app.query_one("#status-right", Static)
            assert left.region.x + left.region.width <= right.region.x

    asyncio.run(scenario())


def test_escape_opens_and_closes_the_command_menu(ink_home: Path) -> None:
    write_note_at(ink_home, "welcome.md", "hello", 1_700_000_000.0)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            assert not isinstance(app.screen, CommandPalette)

            await pilot.press("escape")
            await pilot.pause(0.2)
            assert isinstance(app.screen, CommandPalette)

            await pilot.press("escape")
            await pilot.pause(0.2)
            assert not isinstance(app.screen, CommandPalette)

            await pilot.press("escape")
            await pilot.pause(0.2)
            assert isinstance(app.screen, CommandPalette)

    asyncio.run(scenario())
