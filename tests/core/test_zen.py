from __future__ import annotations

import asyncio
from pathlib import Path

from textual.widgets import Input

from ink.tui.app import (
    CommandPalette,
    InkHelpScreen,
    InkMainScreen,
    InkTUI,
    SidebarHandle,
)
from ink.tui.highlight import MarkdownTextArea, zen_paragraph_rows

NOTE = "one line\n\nsecond para\nstill two\n\nthird para\n"


def write_note(home: Path, name: str, text: str) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    return path


def test_zen_paragraph_rows_finds_the_live_block() -> None:
    lines = ["one", "", "two", "two more", "", "three"]
    assert zen_paragraph_rows(lines, 0) == (0, 1)
    assert zen_paragraph_rows(lines, 1) == (1, 2)  # a blank line is its own block
    assert zen_paragraph_rows(lines, 2) == (2, 4)
    assert zen_paragraph_rows(lines, 3) == (2, 4)
    assert zen_paragraph_rows(lines, 5) == (5, 6)
    assert zen_paragraph_rows([""], 0) == (0, 1)
    assert zen_paragraph_rows(lines, 99) == (5, 6)


def test_zen_hides_chrome_and_centres_the_page(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()

            assert app._zen
            assert app.screen.has_class("zen")
            for selector in (
                "#topbar",
                "#footer",
                "#sidebar",
                "#right-panel",
                "#note-title",
            ):
                assert app.query_one(selector).display is False
            assert app.query_one(SidebarHandle).display is False

            work_area = app.query_one("#work_area")
            assert work_area.region.width == 78
            assert work_area.region.x == (120 - 78) // 2

            editor = app.query_one("#editor", MarkdownTextArea)
            assert editor.theme == "ink-zen"
            assert editor.zen_focus is True
            assert app.focused is editor

            await pilot.press("alt+z")
            await pilot.pause()

            assert not app._zen
            assert not app.screen.has_class("zen")
            assert app.query_one("#footer").display is True
            assert app.query_one("#sidebar").display is True
            assert app.query_one("#topbar").display is True
            assert editor.theme == "ink"
            assert editor.zen_focus is False

    asyncio.run(scenario())


def test_escape_twice_leaves_zen_and_once_does_not(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()

            await pilot.press("escape")
            await pilot.pause()
            assert app._zen
            # A single Escape is zen's, not the command menu's.
            assert isinstance(app.screen, InkMainScreen)

            await pilot.press("escape")
            await pilot.pause()
            assert not app._zen
            assert not app.screen.has_class("zen")

    asyncio.run(scenario())


def test_zen_keeps_preview_as_the_page(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", "# Title\n\nBody\n")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()
            await pilot.press("ctrl+t")
            await pilot.pause()

            editor = app.query_one("#editor", MarkdownTextArea)
            preview = app.query_one("#preview")
            assert app._zen
            assert preview.display is True
            assert editor.display is False
            assert app.focused is preview
            assert preview.region.width == 78

    asyncio.run(scenario())


def test_zen_fades_paragraphs_away_from_the_cursor(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", MarkdownTextArea)
            editor.move_cursor((2, 0))
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()

            assert editor._zen_paragraph_span() == (2, 3)
            assert all(
                segment.style.dim
                for segment in editor.render_line(0)._segments
                if segment.text.strip()
            )
            assert not any(
                segment.style.dim
                for segment in editor.render_line(2)._segments
                if segment.text.strip()
            )

            editor.move_cursor((5, 0))
            await pilot.pause()
            assert editor._zen_paragraph_span() == (5, 5)
            assert not any(
                segment.style.dim
                for segment in editor.render_line(5)._segments
                if segment.text.strip()
            )
            assert all(
                segment.style.dim
                for segment in editor.render_line(2)._segments
                if segment.text.strip()
            )

    asyncio.run(scenario())


def test_zen_fades_wrapped_paragraph_lines_together(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", "alpha\n\n" + "word " * 60 + "\n\nomega\n")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(110, 32)) as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", MarkdownTextArea)
            editor.move_cursor((2, 10))
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()

            start_y, end_y = editor._zen_paragraph_span()
            assert end_y > start_y
            for y in range(start_y, end_y + 1):
                assert not any(
                    segment.style.dim
                    for segment in editor.render_line(y)._segments
                    if segment.text.strip()
                )
            assert all(
                segment.style.dim
                for segment in editor.render_line(0)._segments
                if segment.text.strip()
            )

    asyncio.run(scenario())


def test_search_shortcut_leaves_zen_before_focusing_the_sidebar(
    ink_home: Path,
) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()
            assert app._zen

            await pilot.press("ctrl+f")
            await pilot.pause()
            assert not app._zen
            assert app.query_one("#sidebar").display is True
            assert app.focused is app.query_one("#note-search", Input)

    asyncio.run(scenario())


def test_sidebar_shortcut_leaves_zen_with_the_sidebar_open(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()
            assert app._zen

            await pilot.press("ctrl+b")
            await pilot.pause()
            assert not app._zen
            sidebar = app.query_one("#sidebar")
            assert sidebar.display is True
            assert not sidebar.has_class("-hidden")
            assert app.focused is app.query_one("#editor")

    asyncio.run(scenario())


def test_shared_layout_drops_zen(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("alt+z")
            await pilot.pause()
            assert app._zen

            app._enter_shared_layout()
            await pilot.pause()
            assert not app._zen
            assert not app.screen.has_class("zen")
            assert app.query_one("#footer").display is True

            app._leave_shared_layout()
            await pilot.pause()

    asyncio.run(scenario())


def test_zen_shortcut_ignored_while_a_screen_is_on_top(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", NOTE)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("f1")
            await pilot.pause()
            assert isinstance(app.screen, InkHelpScreen)

            await pilot.press("alt+z")
            await pilot.pause()
            assert not app._zen
            assert not app.screen.has_class("zen")

    asyncio.run(scenario())


def test_command_palette_offers_zen(ink_home: Path) -> None:
    write_note(ink_home, "zen.md", "text")
    assert ("zen", "Zen mode") in CommandPalette.COMMANDS

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            assert isinstance(app.screen, CommandPalette)
            index = [name for name, _ in CommandPalette.COMMANDS].index("zen")
            for _ in range(index):
                await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()
            assert app._zen
            assert app.screen.has_class("zen")

    asyncio.run(scenario())
