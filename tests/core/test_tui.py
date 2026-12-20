from __future__ import annotations

import asyncio
from pathlib import Path

from recho import ActionType, EchoEvent, Story, StoryHeader, StoryStorage
from textual.events import MouseMove
from textual.widgets import ListView, TextArea

from ink.tui.app import CommandPalette, InkTUI, NewNoteScreen, SidebarHandle
from ink.tui.replay import ReplayScreen


def write_note(home: Path, name: str, text: str) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    return path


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
            assert sidebar.outer_size.width == 28

            # A plain click used to raise AttributeError in App.on_mouse_up,
            # because Textual 8 has no App.release_mouse().
            assert await pilot.click("#editor")

            handle = app.query_one(SidebarHandle)
            assert await pilot.mouse_down(handle)
            assert app.mouse_captured is handle

            # Dragging away from the 1-column handle must keep resizing it.
            await pilot._post_mouse_events([MouseMove], offset=(40, 3))
            await pilot.pause()
            assert sidebar.outer_size.width == 40

            assert await pilot.mouse_up(handle)
            assert app.mouse_captured is None
            assert sidebar.outer_size.width == 40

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
