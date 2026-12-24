from __future__ import annotations

import asyncio
import os
from pathlib import Path

from recho import ActionType, EchoEvent, Story, StoryHeader, StoryStorage
from rich.text import Text
from textual.events import MouseMove
from textual.widgets import Input, Label, ListView, Markdown, Static, TextArea

from ink.tui.app import (
    INK_TEXTAREA_THEME,
    CommandPalette,
    InkHelpScreen,
    InkTUI,
    NewNoteScreen,
    SidebarHandle,
)
from ink.tui.replay import ReplayApp, ReplayScreen, format_time
from ink.tui.theme import GREEN, SELECTION_BG, TEXT_BRIGHT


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
            # Typing gaps are wall-clock deltas, so under load the replay can
            # still be partway through when the screen first appears; wait for
            # it to finish rather than asserting on a fixed delay.
            deadline = asyncio.get_running_loop().time() + 3.0
            while (
                screen.replayer.buffer != "Helloxy"
                and asyncio.get_running_loop().time() < deadline
            ):
                await pilot.pause(0.05)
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


def test_ctrl_c_quits_and_saves_unsaved_note(ink_home: Path) -> None:
    note = write_note(ink_home, "unsaved.md", "Start")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("!")
            await pilot.pause()
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(scenario())

    assert note.read_text(encoding="utf-8") == "Start!"
    assert StoryStorage.load(note.with_suffix(".story")).final_text == "Start!"


def test_ctrl_c_quits_from_new_note_prompt_and_command_palette(
    ink_home: Path,
) -> None:
    write_note(ink_home, "modal.md", "hello")

    async def from_new_note_prompt() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause()
            assert isinstance(app.screen, NewNoteScreen)
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert not app.is_running

    async def from_command_palette() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            assert isinstance(app.screen, CommandPalette)
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(from_new_note_prompt())
    asyncio.run(from_command_palette())


def test_ctrl_c_quits_from_replay_screen(ink_home: Path) -> None:
    note = write_note(ink_home, "replay.md", "Hello")
    story = Story(
        header=StoryHeader(title="replay", initial_text="Hello"),
        events=[],
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause()
            assert isinstance(app.screen, ReplayScreen)
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(scenario())


def test_ctrl_shift_c_copies_selection_without_quitting(ink_home: Path) -> None:
    write_note(ink_home, "copy.md", "hello")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)
            editor.select_all()
            await pilot.pause()
            assert editor.selected_text == "hello"

            await pilot.press("ctrl+shift+c")
            await pilot.pause()
            assert app.clipboard == "hello"
            assert app.is_running
            assert editor.text == "hello"

    asyncio.run(scenario())


def test_ctrl_c_copies_a_selection_instead_of_quitting(ink_home: Path) -> None:
    write_note(ink_home, "copy.md", "hello")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)
            editor.select_all()
            await pilot.pause()

            # Most terminals send Ctrl+C for Ctrl+Shift+C; with a selection
            # that must copy rather than quit.
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert app.clipboard == "hello"
            assert app.is_running
            assert editor.text == "hello"

    asyncio.run(scenario())


def test_ctrl_c_quits_standalone_replay(ink_home: Path) -> None:
    note = write_note(ink_home, "replay.md", "Hello")
    story = Story(
        header=StoryHeader(title="replay", initial_text="Hello"),
        events=[],
    )

    async def scenario() -> None:
        app = ReplayApp(note, story)
        async with app.run_test() as pilot:
            await pilot.pause()
            assert isinstance(app.screen, ReplayScreen)
            await pilot.press("ctrl+c")
            await pilot.pause()
            assert not app.is_running

    asyncio.run(scenario())


def test_f1_and_command_menu_open_help(ink_home: Path) -> None:
    write_note(ink_home, "keys.md", "text")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            editor = app.query_one("#editor", TextArea)

            # `?` belongs to the note, not to the help overlay.
            await pilot.press("?")
            await pilot.pause()
            assert editor.text.endswith("?")
            assert not isinstance(app.screen, InkHelpScreen)

            await pilot.press("f1")
            await pilot.pause()
            assert isinstance(app.screen, InkHelpScreen)
            help_text = widget_text(app.screen.query_one("#ink-help-text", Static))
            assert "Writing" in help_text
            assert "Ctrl+C  /  Ctrl+Q" in help_text
            assert "F1" in help_text
            assert "command menu" in help_text

            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(app.screen, InkHelpScreen)

            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, CommandPalette)
            help_index = next(
                index
                for index, (name, _) in enumerate(CommandPalette.COMMANDS)
                if name == "help"
            )
            for _ in range(help_index):
                await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()
            assert isinstance(app.screen, InkHelpScreen)

            await pilot.press("q")
            await pilot.pause()
            assert not isinstance(app.screen, InkHelpScreen)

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

            meta = widget_text(app.query_one("#meta-content", Static))
            assert "QUICK METADATA" in meta
            assert "Word Count: 11 words" in meta
            links = widget_text(app.query_one("#links-content", Static))
            assert "LINKED NOTES" in links
            assert "◆ hydro" in links
            assert "basin-map" in links
            assert "missing (missing)" in links
            assert "╭" in links and "┬" in links and "│" in links
            outline = widget_text(app.query_one("#outline-content", Static))
            assert "OUTLINE" in outline
            assert "# Hydro" in outline
            assert "## Method" in outline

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


def test_preview_scrolls_with_the_keyboard(ink_home: Path) -> None:
    body = "\n\n".join(
        f"Paragraph {index} " + ("word " * 20) for index in range(60)
    )
    note = write_note(ink_home, "long-preview.md", f"# Long note\n\n{body}\n")

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.2)
            await pilot.press("ctrl+t")
            await pilot.pause(0.2)
            preview = app.query_one("#preview", Markdown)
            assert app.focused is preview
            assert preview.max_scroll_y > 10

            await pilot.press("pagedown")
            await pilot.pause(0.2)
            page_one = preview.scroll_y
            assert page_one > 0

            await pilot.press("space")
            await pilot.pause(0.2)
            assert preview.scroll_y > page_one

            await pilot.press("down")
            await pilot.pause(0.2)
            line_down = preview.scroll_y
            assert line_down > page_one

            await pilot.press("up")
            await pilot.pause(0.2)
            assert page_one < preview.scroll_y < line_down

            await pilot.press("end")
            await pilot.pause(0.2)
            assert preview.scroll_y == preview.max_scroll_y

            await pilot.press("home")
            await pilot.pause(0.2)
            assert preview.scroll_y == 0

            await pilot.press("j")
            await pilot.pause(0.2)
            assert preview.scroll_y == 1
            await pilot.press("k")
            await pilot.pause(0.2)
            assert preview.scroll_y == 0

    asyncio.run(scenario())


def test_text_selection_uses_ink_palette(ink_home: Path) -> None:
    note = write_note(ink_home, "selection.md", "# Selection\n\nPick this text.\n")

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.2)
            screen_selection = app.screen.get_component_styles("screen--selection")
            assert screen_selection.background.hex.lower() == SELECTION_BG.lower()
            assert screen_selection.color.hex.lower() == TEXT_BRIGHT.lower()

            search_selection = app.query_one(
                "#note-search", Input
            ).get_component_styles("input--selection")
            assert search_selection.background.hex.lower() == SELECTION_BG.lower()
            assert search_selection.color.hex.lower() == TEXT_BRIGHT.lower()

            editor_style = INK_TEXTAREA_THEME.selection_style
            assert editor_style is not None
            assert editor_style.bgcolor.name.lower() == SELECTION_BG.lower()
            assert editor_style.color.name.lower() == TEXT_BRIGHT.lower()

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


def write_vault(root: Path) -> tuple[Path, Path]:
    root.mkdir(parents=True, exist_ok=True)
    home = root / "Home.md"
    home.write_text("# Home\n\nSee [[Watershed]].\n", encoding="utf-8")
    nested = root / "01 Foundations" / "Watershed.md"
    nested.parent.mkdir(parents=True, exist_ok=True)
    nested.write_text("# Watershed\n\nBack to [[Home]].\n", encoding="utf-8")
    state = root / ".obsidian" / "workspace.md"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text("state\n", encoding="utf-8")
    return home, nested


def test_vault_root_lists_nested_notes_and_opens_home(tmp_path: Path) -> None:
    vault = tmp_path / "Study Vault"
    home, nested = write_vault(vault)

    async def scenario() -> None:
        app = InkTUI(root=vault)
        async with app.run_test() as pilot:
            await pilot.pause()

            assert app.vault_mode
            assert app.root == vault
            assert app.notes == [nested, home]
            assert app.current_path == home
            assert len(app.query_one("#note-list", ListView).children) == 2
            assert str(vault) in widget_text(app.query_one("#topbar", Static))
            assert app._note_meta(nested).plain == "01 Foundations"
            assert app._note_meta(home).plain != "01 Foundations"

    asyncio.run(scenario())


def test_vault_ctrl_g_explores_from_the_vault_root(tmp_path: Path) -> None:
    from shard.core.models import Direction

    from ink.tui.explore import ExploreScreen

    vault = tmp_path / "Study Vault"
    _home, nested = write_vault(vault)
    keys = {
        Direction.UP: "up",
        Direction.DOWN: "down",
        Direction.LEFT: "left",
        Direction.RIGHT: "right",
    }

    async def scenario() -> None:
        app = InkTUI(root=vault)
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+g")
            await pilot.pause(0.2)

            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            assert screen.engine.active_id == "Home"
            assert set(screen.engine.graph.nodes) == {"Home", "Watershed"}
            assert screen._note_paths["Watershed"] == nested

            direction = next(iter(screen.engine.current_slide.exits))
            await pilot.press(keys[direction])
            await pilot.pause(0.15)
            assert screen.engine.active_id == "Watershed"
            status = widget_text(screen.query_one("#status-left", Static))
            assert "01 Foundations" in status

    asyncio.run(scenario())


def test_vault_new_note_keeps_the_title_as_filename(tmp_path: Path) -> None:
    vault = tmp_path / "Study Vault"
    write_vault(vault)

    async def scenario() -> None:
        app = InkTUI(root=vault)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause(0.1)
            await pilot.press(*"Design Storm")
            await pilot.press("enter")
            await pilot.pause(0.2)

            created = vault / "Design Storm.md"
            assert created.is_file()
            assert app.current_path == created
            assert created in app.notes
            assert not (vault / "design-storm.md").exists()

    asyncio.run(scenario())


def test_vault_new_note_opens_an_existing_file_untouched(tmp_path: Path) -> None:
    vault = tmp_path / "Study Vault"
    write_vault(vault)
    existing = vault / "Design Storm.md"
    existing.write_text("keep me\n", encoding="utf-8")

    async def scenario() -> None:
        app = InkTUI(root=vault)
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+n")
            await pilot.pause(0.1)
            await pilot.press(*"Design Storm")
            await pilot.press("enter")
            await pilot.pause(0.2)

            assert app.current_path == existing
            assert existing.read_text(encoding="utf-8") == "keep me\n"
            assert app.query_one("#editor", TextArea).text == "keep me\n"

    asyncio.run(scenario())


def test_vault_reports_a_note_that_is_not_utf8_instead_of_crashing(
    tmp_path: Path,
) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    home = vault / "Home.md"
    home.write_text("# Home\n", encoding="utf-8")
    bad = vault / "Bad.md"
    bad.write_bytes(b"bad \xff bytes\n")
    os.utime(home, (1_000, 1_000))
    os.utime(bad, (2_000, 2_000))

    async def scenario() -> None:
        app = InkTUI(root=vault, initial_note=bad)
        async with app.run_test() as pilot:
            await pilot.pause()

            assert bad in app.notes
            assert app.session is None
            assert app.current_path is None

            app.load_note(home)
            await pilot.pause()
            assert app.current_path == home
            assert app.query_one("#editor", TextArea).text == "# Home\n"

    asyncio.run(scenario())


def test_links_and_outline_get_their_own_scroll_windows(ink_home: Path) -> None:
    from textual.containers import VerticalScroll

    body = (
        "# Hydro\n\n"
        + "\n\n".join(
            f"## Section {index}\n\n### Detail {index}" for index in range(1, 9)
        )
        + "\n\nSee [[atlas-basin]], [[idf-curves]], [[runoff]], [[gauge]], [[extra]].\n"
    )
    note = write_note(ink_home, "hydro.md", body)
    for name in ("atlas-basin", "idf-curves", "runoff", "gauge"):
        write_note(ink_home, f"{name}.md", f"# {name}\n")

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()

            links = app.query_one("#links-window", VerticalScroll)
            outline = app.query_one("#outline-window", VerticalScroll)
            assert links.max_scroll_y > 0
            assert outline.max_scroll_y > 0
            assert links.show_vertical_scrollbar
            assert outline.show_vertical_scrollbar

            links.scroll_to(y=4, animate=False)
            outline.scroll_to(y=4, animate=False)
            await pilot.pause()
            assert links.scroll_y == 4
            assert outline.scroll_y == 4
            assert links.region.y < outline.region.y

    asyncio.run(scenario())


def test_short_note_shows_no_panel_scrollbars(ink_home: Path) -> None:
    from textual.containers import VerticalScroll

    note = write_note(ink_home, "short.md", "# Short\n\nSee [[other]].\n")
    write_note(ink_home, "other.md", "# Other\n")

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()

            links = app.query_one("#links-window", VerticalScroll)
            outline = app.query_one("#outline-window", VerticalScroll)
            assert links.max_scroll_y == 0
            assert outline.max_scroll_y == 0
            assert not links.show_vertical_scrollbar
            assert not outline.show_vertical_scrollbar

    asyncio.run(scenario())


def test_opening_another_note_resets_panel_scroll(ink_home: Path) -> None:
    from textual.containers import VerticalScroll

    def headings(title: str) -> str:
        return f"# {title}\n\n" + "\n\n".join(
            f"## Section {index}\n\n### Detail {index}" for index in range(1, 25)
        )

    long_note = write_note(ink_home, "long.md", headings("Long"))
    other = write_note(ink_home, "other.md", headings("Other"))

    async def scenario() -> None:
        app = InkTUI(initial_note=long_note)
        async with app.run_test(size=(140, 40)) as pilot:
            await pilot.pause()

            outline = app.query_one("#outline-window", VerticalScroll)
            assert outline.max_scroll_y > 4
            outline.scroll_to(y=4, animate=False)
            await pilot.pause()
            assert outline.scroll_y == 4

            app.load_note(other)
            await pilot.pause()
            assert outline.max_scroll_y > 0
            assert outline.scroll_y == 0

    asyncio.run(scenario())


def test_preview_tables_use_ink_palette_and_keep_column_alignment(
    ink_home: Path,
) -> None:
    from ink.tui.markdown import InkMarkdown

    note = write_note(
        ink_home,
        "rain.md",
        "# Rainfall\n\n"
        "| Return period | Depth (mm) |\n"
        "| :--- | ---: |\n"
        "| 10 years | 54.2 |\n",
    )

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(150, 34)) as pilot:
            await pilot.pause()
            app.action_toggle_preview()
            await pilot.pause()

            preview = app.query_one("#preview", InkMarkdown)
            table = preview.query_one("MarkdownTable")
            cells = list(table.query("MarkdownTableCellContents"))
            assert len(cells) == 4
            assert "header" in cells[0].classes
            assert "align-right" in cells[1].classes
            assert "align-right" in cells[3].classes
            assert cells[1].styles.text_align == "right"
            assert str(cells[0].styles.color) == "Color(125, 207, 255)"
            assert "last-row" in cells[2].classes
            assert "last-row" in cells[3].classes

    asyncio.run(scenario())


def test_long_note_path_stays_on_one_line(ink_home: Path, tmp_path: Path) -> None:
    deep = (
        tmp_path
        / "a"
        / "b"
        / "c"
        / "d"
        / "e"
        / "f"
        / "g"
        / "h"
        / "i"
        / "j"
        / "k"
        / "l"
        / "m"
        / "n"
        / "o"
        / "p"
        / "q"
        / "r"
        / "s"
    )
    deep.mkdir(parents=True)
    path = deep / "a-very-long-note-file-name-that-keeps-going-and-going-and-going.md"
    path.write_text("# Hello\n\nSome words here.\n", encoding="utf-8")

    async def scenario() -> None:
        app = InkTUI(initial_note=path, root=path.parent)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert app.current_path == path
            assert app.query_one("#editor", TextArea).text == (
                "# Hello\n\nSome words here.\n"
            )
            top = app.query_one("#topbar", Static)
            title = app.query_one("#note-title", Label)
            status = app.query_one("#status-left", Static)
            assert top.size.height == 1
            assert title.size.height == 1
            assert status.size.height == 1
            assert "…" in widget_text(top)
            assert "…" in widget_text(title)
            assert "…" in widget_text(status)

    asyncio.run(scenario())


def test_plain_text_note_without_md_suffix_opens_in_the_tui(
    tmp_path: Path,
) -> None:
    path = tmp_path / "drafts" / "letter"
    path.parent.mkdir(parents=True)
    path.write_text("# Plain\n\nNo extension here.\n", encoding="utf-8")

    async def scenario() -> None:
        app = InkTUI(initial_note=path, root=path.parent)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            assert app.current_path == path
            assert path in app.notes
            assert app.query_one("#editor", TextArea).text == (
                "# Plain\n\nNo extension here.\n"
            )
            assert "letter" in widget_text(app.query_one("#note-title", Label))

    asyncio.run(scenario())
