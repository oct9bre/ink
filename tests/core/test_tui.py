from __future__ import annotations

import asyncio
import os
from pathlib import Path

from recho import ActionType, EchoEvent, Story, StoryHeader, StoryStorage
from rich.text import Text
from textual.events import MouseMove
from textual.widgets import Input, Label, ListView, Markdown, Static, TextArea

from ink.tui.app import CommandPalette, InkTUI, NewNoteScreen, SidebarHandle
from ink.tui.replay import ReplayScreen, format_time
from ink.tui.theme import GREEN


def write_note(home: Path, name: str, text: str) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    return path


def write_note_at(home: Path, name: str, text: str, mtime: float) -> Path:
    path = write_note(home, name, text)
    os.utime(path, (mtime, mtime))
    return path


def widget_text(widget: Static | Label) -> str:
    content = widget.content
    return content.plain if hasattr(content, "plain") else str(content)


def test_sidebar_lists_notes_and_opens_the_newest(ink_home: Path) -> None:
    write_note(ink_home, "older.md", "old text")
    newer = write_note(ink_home, "newer.md", "new text")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            list_view = app.query_one("#note-list", ListView)
            editor = app.query_one("#editor", TextArea)

            assert len(list_view.children) == 2
            assert app.current_path == newer
            assert editor.text == "new text"
            assert app.notes[0] == newer

    asyncio.run(scenario())


def test_initial_note_opens_instead_of_the_newest(ink_home: Path) -> None:
    older = write_note_at(ink_home, "older.md", "old text", 1_000)
    write_note_at(ink_home, "newer.md", "new text", 2_000)

    async def scenario() -> None:
        app = InkTUI(initial_note=older)
        async with app.run_test() as pilot:
            await pilot.pause()
            list_view = app.query_one("#note-list", ListView)
            editor = app.query_one("#editor", TextArea)

            assert app.current_path == older
            assert editor.text == "old text"
            assert list_view.index == 1

    asyncio.run(scenario())


def test_typing_records_events_and_saves_note_and_story(ink_home: Path) -> None:
    note = write_note(ink_home, "demo.md", "Hello")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)

            await pilot.press("x", "y")
            await pilot.pause()

            assert editor.text == "Helloxy"
            assert app.session is not None
            events = app.session.recorder.events
            assert [event.action for event in events] == [
                ActionType.INSERT,
                ActionType.INSERT,
            ]
            assert [event.position for event in events] == [5, 6]

            await pilot.press("ctrl+s")
            await pilot.pause()

            assert note.read_text(encoding="utf-8") == "Helloxy"
            story = StoryStorage.load(note.with_suffix(".story"))
            assert story.header.initial_text == "Hello"
            assert story.final_text == "Helloxy"

            # The recorded story replays through the TUI screen.
            await pilot.press("ctrl+r")
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ReplayScreen)
            assert screen.replayer.buffer == "Helloxy"
            await pilot.press("q")
            await pilot.pause(0.1)
            assert not isinstance(app.screen, ReplayScreen)

    asyncio.run(scenario())


def test_new_note_modal_creates_and_opens_a_note(ink_home: Path) -> None:
    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)
            assert editor.disabled

            await pilot.press("ctrl+n")
            await pilot.pause(0.1)
            assert isinstance(app.screen, NewNoteScreen)

            await pilot.press("f", "r", "e", "s", "h")
            await pilot.press("enter")
            await pilot.pause(0.2)

            path = ink_home / ".ink" / "notes" / "fresh.md"
            assert path.exists()
            assert app.current_path == path
            assert not editor.disabled
            assert editor.text == ""

            await pilot.press("h", "i")
            await pilot.press("ctrl+s")
            await pilot.pause()
            assert path.read_text(encoding="utf-8") == "hi"
            assert StoryStorage.load(path.with_suffix(".story")).final_text == "hi"

    asyncio.run(scenario())


def test_command_palette_opens_and_runs_save(ink_home: Path) -> None:
    note = write_note(ink_home, "palette.md", "Text")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("!")
            await pilot.pause()

            await pilot.press("ctrl+p")
            await pilot.pause(0.1)
            assert isinstance(app.screen, CommandPalette)

            await pilot.press("down", "enter")
            await pilot.pause(0.2)

            assert not isinstance(app.screen, CommandPalette)
            assert note.read_text(encoding="utf-8") == "Text!"

    asyncio.run(scenario())


def test_unsaved_work_is_saved_when_the_app_closes(ink_home: Path) -> None:
    note = write_note(ink_home, "unsaved.md", "Start")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("!")
            await pilot.pause()

    asyncio.run(scenario())

    assert note.read_text(encoding="utf-8") == "Start!"
    assert StoryStorage.load(note.with_suffix(".story")).final_text == "Start!"


def test_mouse_release_does_not_crash_and_handle_resizes_sidebar(
    ink_home: Path,
) -> None:
    write_note(ink_home, "drag.md", "text")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            sidebar = app.query_one("#sidebar")
            assert sidebar.outer_size.width == 34

            # A plain click used to raise AttributeError in App.on_mouse_up,
            # because Textual 8 has no App.release_mouse().
            assert await pilot.click("#editor")

            handle = app.query_one(SidebarHandle)
            assert await pilot.mouse_down(handle)
            assert app.mouse_captured is handle

            # Dragging away from the 1-column handle must keep resizing it.
            await pilot._post_mouse_events([MouseMove], offset=(40, 3))
            await pilot.pause()
            # The card starts one column in (its left margin), so a pointer at
            # screen column 40 makes it 39 columns wide.
            assert sidebar.outer_size.width == 39

            assert await pilot.mouse_up(handle)
            assert app.mouse_captured is None
            assert sidebar.outer_size.width == 39

    asyncio.run(scenario())


def test_replay_pauses_resumes_seeks_and_finishes(ink_home: Path) -> None:
    note = write_note(ink_home, "story.md", "ab")
    story = Story(
        header=StoryHeader(title="story"),
        events=[
            EchoEvent(0.3, ActionType.INSERT, "a", position=0),
            EchoEvent(5.0, ActionType.INSERT, "b", position=1),
        ],
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, ReplayScreen)

            await pilot.press("space")
            await pilot.pause(0.45)
            assert screen.paused
            assert screen.replayer.current_index == 0
            assert screen.replayer.buffer == ""

            await pilot.press("space")
            await pilot.pause(0.45)
            assert not screen.paused
            assert screen.replayer.current_index == 1
            assert screen.replayer.buffer == "a"

            await pilot.press("right")
            await pilot.pause()
            assert screen.replayer.current_index == 2
            assert screen.replayer.buffer == "ab"
            assert screen._status() == "Finished"

            await pilot.press("q")
            await pilot.pause(0.1)
            assert not isinstance(app.screen, ReplayScreen)

    asyncio.run(scenario())


def test_format_time_handles_minutes_and_hours() -> None:
    assert format_time(0) == "00:00"
    assert format_time(65.9) == "01:05"
    assert format_time(3661) == "1:01:01"


def test_replay_uses_quiet_chrome_and_toggles_rendered_preview(ink_home: Path) -> None:
    text = "# Heading #tag\n\n- [x] done\n"
    note = write_note(ink_home, "replay.md", text)
    story = Story(
        header=StoryHeader(title="replay", initial_text=text),
        events=[],
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, ReplayScreen)

            raw = screen.query_one("#replay-text", Static)
            preview = screen.query_one("#replay-preview", Markdown)
            footer = screen.query_one("#keybar", Static)
            status_left = screen.query_one("#status-left", Static)
            status_right = screen.query_one("#status-right", Static)
            progress = screen.query_one("#replay-progress", Static)

            assert isinstance(raw.content, Text)
            assert raw.content.plain == text
            assert raw.content.spans
            assert all(span.style.color for span in raw.content.spans)
            assert raw.display and not preview.display
            assert "^T Preview" in widget_text(footer)
            assert "event 0/0" in widget_text(status_right)
            assert "finished" in widget_text(status_right)
            assert "replay.md" in widget_text(status_left)
            assert "━" in widget_text(progress)
            assert "100%" in widget_text(progress)
            assert "ink v" in widget_text(screen.query_one("#replay-topbar", Static))

            await pilot.press("ctrl+t")
            await pilot.pause(0.25)
            assert screen._previewing
            assert not app._previewing
            assert not raw.display and preview.display
            assert preview._markdown == text
            assert "^T Source" in widget_text(footer)

            await pilot.press("ctrl+t")
            await pilot.pause(0.25)
            assert not screen._previewing
            assert raw.display and not preview.display
            assert "^T Preview" in widget_text(footer)

            await pilot.press("q")
            await pilot.pause(0.1)
            assert not isinstance(app.screen, ReplayScreen)

    asyncio.run(scenario())


def test_three_pane_layout_shows_metadata_links_outline_and_tags(
    ink_home: Path,
) -> None:
    base = 1_700_000_000.0
    write_note_at(ink_home, "basin-map.md", "Map #hydrology", base)
    hydro = write_note_at(
        ink_home,
        "hydro.md",
        "# Hydro\n## Method\nSee [[basin-map]] and [[missing]].\n"
        "Tags #hydrology #pfe\n",
        base + 100,
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            assert app.current_path == hydro

            top = widget_text(app.query_one("#topbar", Static))
            assert "ink v" in top
            assert "~/.ink/notes" in top
            assert "● saved" in top
            top_static = app.query_one("#topbar", Static)
            assert any(
                GREEN in str(span.style) for span in top_static.content.spans
            )
            editor = app.query_one("#editor", TextArea)
            assert editor.theme == "ink"
            assert "hydro.md" in widget_text(app.query_one("#note-title", Label))
            assert app.query_one("#note-title", Label).size.height == 1
            keybar = app.query_one("#keybar", Static)
            assert keybar.size.height == 1
            assert "^Q Quit" in widget_text(keybar)

            right = widget_text(app.query_one("#right-content", Static))
            assert "QUICK METADATA" in right
            assert "Word Count: 11 words" in right
            assert "LINKED NOTES" in right
            assert "◆ hydro" in right
            assert "basin-map" in right
            assert "missing (missing)" in right
            assert "╭" in right and "┬" in right and "│" in right
            assert "OUTLINE" in right
            assert "# Hydro" in right
            assert "## Method" in right

            tags = widget_text(app.query_one("#tag-panel", Static))
            assert "#hydrology" in tags
            assert "#pfe" in tags
            assert app.query_one("#right-panel").display

            list_view = app.query_one("#note-list", ListView)
            assert len(list_view.children) == 2
            metas = [
                widget_text(label)
                for label in list_view.query(".note-meta")
            ]
            assert any("#hydrology" in meta for meta in metas)

            await pilot.press("!")
            await pilot.pause()
            assert "● edited" in widget_text(app.query_one("#topbar", Static))
            await pilot.press("ctrl+s")
            await pilot.pause()
            assert "● saved" in widget_text(app.query_one("#topbar", Static))

    asyncio.run(scenario())


def test_preview_hides_soul_markup_and_ignores_colour_tags(
    ink_home: Path,
) -> None:
    text = (
        "# Soul #real\n\n"
        "::: fade duration=1.1 from=#0b1020 to=#c6cedd\n"
        "Dark line.\n"
        ":::\n\n"
        "Before [fade:duration=0.8;from=#4e586d;to=#c6cedd]this phrase[/fade] after.\n\n"
        "::: pulse duration=1.0 beats=2 colour=#bb9af7\n"
        "Breathing line.\n"
        ":::\n"
    )
    note = write_note(ink_home, "soul-preview.md", text)

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            tags = widget_text(app.query_one("#tag-panel", Static))
            assert "#real" in tags
            for colour in ("#0b1020", "#c6cedd", "#4e586d", "#bb9af7"):
                assert colour not in tags
            assert app.query_one("#editor", TextArea).text == text

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            preview = app.query_one("#preview", Markdown)
            assert app._previewing
            assert "Dark line." in preview._markdown
            assert "Before this phrase after." in preview._markdown
            assert "Breathing line." in preview._markdown
            assert "::: fade" not in preview._markdown
            assert "[fade" not in preview._markdown
            assert "bb9af7" not in preview._markdown

    asyncio.run(scenario())


def test_replay_preview_hides_soul_markup_while_source_stays_raw(
    ink_home: Path,
) -> None:
    text = (
        "::: fade duration=1 from=#0b1020\n"
        "Dark line.\n"
        ":::\n\n"
        "Before [fade:duration=0.5]this phrase[/fade] after.\n"
    )
    note = write_note(ink_home, "soul-replay.md", text)
    story = Story(
        header=StoryHeader(title="soul-replay", initial_text=text),
        events=[],
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ReplayScreen)
            raw = screen.query_one("#replay-text", Static)
            assert raw.content.plain == text

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            preview = screen.query_one("#replay-preview", Markdown)
            assert screen._previewing
            assert "Dark line." in preview._markdown
            assert "Before this phrase after." in preview._markdown
            assert "::: fade" not in preview._markdown
            assert "[fade" not in preview._markdown
            assert "0b1020" not in preview._markdown

    asyncio.run(scenario())


def test_preview_toggles_between_editor_and_markdown(ink_home: Path) -> None:
    note = write_note(ink_home, "preview.md", "# Title\n\nHello **world**\n")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)
            preview = app.query_one("#preview", Markdown)
            footer = app.query_one("#keybar", Static)

            assert editor.display and not preview.display
            assert "^T Preview" in widget_text(footer)

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            assert app._previewing
            assert not editor.display and preview.display
            assert preview._markdown == note.read_text(encoding="utf-8")
            assert "^T Edit" in widget_text(footer)

            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            assert not app._previewing
            assert editor.display and not preview.display
            assert "^T Preview" in widget_text(footer)

            await pilot.press("x")
            await pilot.pause()
            assert editor.text.endswith("x")

    asyncio.run(scenario())


def test_search_filters_notes_and_clears_on_escape(ink_home: Path) -> None:
    base = 1_700_000_000.0
    alpha = write_note_at(ink_home, "alpha.md", "apples #fruit", base)
    beta = write_note_at(ink_home, "beta.md", "bananas #fruit", base + 100)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()
            assert app.current_path == beta

            await pilot.press("ctrl+f")
            await pilot.pause()
            search = app.query_one("#note-search", Input)
            assert app.focused is search

            await pilot.press("a", "p", "p", "l")
            await pilot.pause()
            assert app.visible_notes == [alpha]
            assert len(app.query_one("#note-list", ListView).children) == 1

            await pilot.press("enter")
            await pilot.pause()
            assert app.current_path == alpha
            assert app.query_one("#editor", TextArea).text == "apples #fruit"

            await pilot.press("ctrl+f")
            await pilot.press("z", "z", "z")
            await pilot.pause()
            assert app.visible_notes == []

            await pilot.press("escape")
            await pilot.pause()
            assert search.value == ""
            assert app.visible_notes == [beta, alpha]
            assert app.focused is search

            await pilot.press("escape")
            await pilot.pause()
            assert app.focused is app.query_one("#editor", TextArea)

    asyncio.run(scenario())


def test_right_panel_hides_on_narrow_terminal(ink_home: Path) -> None:
    write_note(ink_home, "note.md", "text")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert not app.query_one("#right-panel").display

    asyncio.run(scenario())
