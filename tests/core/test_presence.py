from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from rich.color import Color
from textual.widgets import Input, ListView, Static, TextArea

pytest.importorskip("pulse.session")

from ink.core.share import ShareError, load_saved_name, save_name
from ink.tui.app import InkTUI, ShareScreen
from ink.tui.chrome import GUEST_BADGE_STYLE, KEYCAP_BG
from ink.tui.echo import (
    event_actor,
    load_story,
    open_session,
    story_authors,
    story_path_for,
)
from ink.tui.presence import PresenceRoom
from ink.tui.theme import PURPLE


async def wait_for(predicate, *, attempts: int = 500) -> None:
    for _ in range(attempts):
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition was not reached in time")


def note_path(home: Path, name: str = "shared.md", text: str = "Hello") -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    return path


def widget_text(widget: Static) -> str:
    content = widget.content
    return content.plain if hasattr(content, "plain") else str(content)


def test_two_writers_sync_edits_cursors_and_veil(tmp_path: Path) -> None:
    async def scenario() -> None:
        path = tmp_path / "letter.md"
        path.write_text("Hello", encoding="utf-8")
        session = open_session(path)
        host = await PresenceRoom.host(
            path,
            "Hello",
            name="Hans",
            recorder=session.recorder,
            existing_story=session.story,
            bind="127.0.0.1",
            port=0,
        )
        guest = None
        try:
            port = host.server.port
            guest = await PresenceRoom.join(f"127.0.0.1:{port}", name="Amina")
            assert guest.mode == "guest"
            assert guest.note_name == "letter.md"
            # A guest only ever sees the note's name, never where it lives.
            assert guest.note_path is None
            assert guest.invite is None
            assert host.invite == f"ink join 127.0.0.1:{port}"

            host.local_changed("Hello there", 11)
            await wait_for(lambda: guest.text == "Hello there")
            guest.local_changed("Hello brave there", 11)
            await wait_for(lambda: host.text == "Hello brave there")

            cursors = host.remote_cursors()
            assert len(cursors) == 1
            assert cursors[0][0] == 11
            assert cursors[0][1] == PURPLE
            assert cursors[0][2] is False
            assert host.others()[0][1] == PURPLE

            guest.toggle_veil()
            await wait_for(lambda: host.remote_cursors()[0][2] is True)
            guest.local_changed("Hello brave there secret", 22)
            await asyncio.sleep(0.1)
            assert host.text == "Hello brave there"
            assert guest.text == "Hello brave there secret"
            guest.toggle_veil()
            await wait_for(lambda: host.text == "Hello brave there secret")

            assert host.save_host() is True
            assert path.read_text(encoding="utf-8") == "Hello brave there secret"
            story = load_story(story_path_for(path))
            assert story_authors(story) == ["Hans", "Amina"]
            actors = {event_actor(story, index) for index in range(len(story.events))}
            assert actors == {"Hans", "Amina"}
        finally:
            if guest is not None:
                await guest.close()
            await host.close()

    asyncio.run(scenario())


def test_guest_cannot_save_and_unchanged_note_is_not_rewritten(
    tmp_path: Path,
) -> None:
    async def scenario() -> None:
        path = tmp_path / "letter.md"
        path.write_text("Hello", encoding="utf-8")
        before = path.stat().st_mtime_ns
        host = await PresenceRoom.host(
            path, "Hello", name="Hans", bind="127.0.0.1", port=0
        )
        guest = None
        try:
            assert host.save_host() is False
            assert path.stat().st_mtime_ns == before
            guest = await PresenceRoom.join(
                f"127.0.0.1:{host.server.port}", name="Amina"
            )
            guest.local_changed("Hello again", 11)
            await wait_for(lambda: host.text == "Hello again")
            assert guest.save_host() is False
            assert path.read_text(encoding="utf-8") == "Hello"
        finally:
            if guest is not None:
                await guest.close()
            await host.close()

    asyncio.run(scenario())


def test_join_reports_a_room_that_is_not_there() -> None:
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    async def scenario() -> None:
        with pytest.raises(ShareError, match="Cannot reach"):
            await PresenceRoom.join(f"127.0.0.1:{port}", name="Amina")

    asyncio.run(scenario())


def test_ink_hosts_a_shared_room_and_saves_for_both_authors(ink_home: Path) -> None:
    from pulse.session import PulseSession

    path = note_path(ink_home)

    async def scenario() -> None:
        app = InkTUI(
            initial_note=path,
            share_note=path,
            share_name="Hans",
            share_bind="127.0.0.1",
        )
        guest = None
        async with app.run_test(size=(120, 30)) as pilot:
            await wait_for(lambda: app.room is not None)
            await pilot.pause()
            topbar = widget_text(app.query_one("#topbar", Static))
            assert "shared" in topbar
            assert "shared.md" in topbar
            assert "ink join 127.0.0.1:" in topbar
            assert path.parent.name not in topbar

            editor = app.query_one("#editor", TextArea)
            assert editor.text == "Hello"
            # Hosting keeps Ink's navy writing screen; only the joined guest
            # gets the violet edge and badge.
            assert not app.screen.has_class("shared-room")
            assert not app.screen.has_class("guest-room")
            assert editor.theme == "ink"
            keybar = app.query_one("#keybar", Static)
            assert any(
                KEYCAP_BG in str(span.style)
                for span in keybar.content.spans
            )
            editor.move_cursor(editor.document.end)
            await pilot.press("x")
            await pilot.pause()
            assert app.room.text == "Hellox"

            guest = PulseSession("Amina", client_id="amina")
            await guest.connect("127.0.0.1", app.room.server.port)
            guest.insert_text(" from guest")
            await wait_for(
                lambda: editor.text == "Hellox from guest"
            )
            await pilot.pause()
            assert "Amina" in widget_text(app.query_one("#topbar", Static))
            assert editor._remote_cursors
            assert editor._remote_cursors[0][2] == PURPLE

            # The guest's cursor blinks like Ink's own, instead of sitting
            # as a static underscore.
            assert editor._remote_blink_visible is True
            assert editor._remote_blink_timer is not None
            await wait_for(lambda: editor._remote_blink_visible is False)
            await wait_for(lambda: editor._remote_blink_visible is True)

            # It pulses between a solid block and a coloured underline, so
            # the other side never looks empty when you glance over.
            editor._remote_blink_timer.pause()
            row, column, color, _veiled = editor._remote_cursors[0]
            offset = editor.wrapped_document.location_to_offset((row, column))
            x = offset.x + (editor.gutter_width if editor.show_line_numbers else 0)
            if not editor.soft_wrap:
                x -= editor.scroll_offset.x
            y = offset.y - editor.scroll_offset.y
            accent = Color.parse(color).get_truecolor()

            def remote_cell():
                strip = editor.render_line(y)
                return strip.crop(x, x + 1)._segments[0].style

            visible_style = remote_cell()
            assert visible_style.bgcolor is not None
            assert visible_style.bgcolor.get_truecolor() == accent

            editor._toggle_remote_blink()
            assert editor._remote_blink_visible is False
            hidden_style = remote_cell()
            assert hidden_style.underline is True
            assert hidden_style.color is not None
            assert hidden_style.color.get_truecolor() == accent
            assert str(hidden_style) != str(visible_style)

            editor._toggle_remote_blink()
            assert editor._remote_blink_visible is True

            await pilot.press("f2")
            await pilot.pause()
            assert app.room.veiled is True
            assert "veiled" in widget_text(app.query_one("#status-left", Static))
            await pilot.press("f2")
            await pilot.pause()
            assert app.room.veiled is False

            await guest.close()
            guest = None
            await pilot.press("ctrl+q")
            await pilot.pause(0.2)

        assert path.read_text(encoding="utf-8") == "Hellox from guest"
        story = load_story(story_path_for(path))
        assert story_authors(story) == ["Hans", "Amina"]
        assert story.final_text == "Hellox from guest"

    asyncio.run(scenario())


def test_ink_joins_as_guest_without_a_path_and_says_when_disconnected(
    ink_home: Path, tmp_path: Path
) -> None:
    host_note = tmp_path / "elsewhere" / "letter.md"
    host_note.parent.mkdir(parents=True)
    host_note.write_text("Dear old friend", encoding="utf-8")

    async def scenario() -> None:
        room = await PresenceRoom.host(
            host_note,
            "Dear old friend",
            name="Hans",
            bind="127.0.0.1",
            port=0,
        )
        app = InkTUI(
            join_address=f"127.0.0.1:{room.server.port}",
            share_name="Amina",
        )
        try:
            async with app.run_test(size=(120, 30)) as pilot:
                await wait_for(lambda: app.room is not None)
                await pilot.pause()
                editor = app.query_one("#editor", TextArea)
                assert editor.text == "Dear old friend"
                topbar = widget_text(app.query_one("#topbar", Static))
                assert "shared" in topbar
                assert "letter.md" in topbar
                assert "Hans" in topbar
                assert "elsewhere" not in topbar
                status = widget_text(app.query_one("#status-left", Static))
                assert "letter.md" in status
                assert str(tmp_path) not in status

                editor.move_cursor(editor.document.end)
                await pilot.press("!")
                await pilot.pause()
                room.local_changed("Dear old friend, again", 23)
                await wait_for(
                    lambda: editor.text == "Dear old friend, again"
                )
                await pilot.pause()

                await room.close()
                await wait_for(lambda: not app.room.connected)
                await pilot.pause()
                assert editor.read_only is True
                assert "disconnected" in widget_text(
                    app.query_one("#status-left", Static)
                )
                await pilot.press("ctrl+q")
                await pilot.pause(0.2)
        finally:
            if not app.is_running:
                await room.close()

    asyncio.run(scenario())


def test_sharing_from_the_writing_screen_returns_to_the_note(
    ink_home: Path,
) -> None:
    path = note_path(ink_home, "letter.md", "Hello")

    async def scenario() -> None:
        app = InkTUI(initial_note=path, share_name="Hans", share_bind="127.0.0.1")
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause()
            assert app.current_path == path
            await app.action_share_note()
            await pilot.pause()
            assert app.room is not None
            assert app.room.mode == "host"
            assert app.room.note_path == path
            assert app.query_one("#sidebar").has_class("-hidden")

            editor = app.query_one("#editor", TextArea)
            editor.move_cursor(editor.document.end)
            await pilot.press("x")
            await pilot.pause()
            assert app.room.text == "Hellox"

            await app._close_room()
            await pilot.pause()
            assert app.room is None
            assert app._shared_mode is False
            assert app.current_path == path
            assert path.read_text(encoding="utf-8") == "Hellox"
            editor = app.query_one("#editor", TextArea)
            assert editor.text == "Hellox"
            assert not app.screen.has_class("shared-room")
            assert editor.theme == "ink"

    asyncio.run(scenario())


def test_sharing_keeps_the_original_author_for_older_events(
    tmp_path: Path,
) -> None:
    from recho import Recorder

    from ink.tui.echo import save_story

    async def scenario() -> None:
        path = tmp_path / "older.md"
        path.write_text("Hello there", encoding="utf-8")
        recorder = Recorder(title="older", buffer="Hello", initial_text="Hello")
        recorder.insert(" there", position=5)
        story = recorder.finalize()
        story.header.author = "Old Author"
        save_story(story, story_path_for(path))

        session = open_session(path)
        host = await PresenceRoom.host(
            path,
            "Hello there",
            name="Hans",
            recorder=session.recorder,
            existing_story=session.story,
            bind="127.0.0.1",
            port=0,
        )
        guest = None
        try:
            guest = await PresenceRoom.join(
                f"127.0.0.1:{host.server.port}", name="Amina"
            )
            guest.local_changed("Hello there, again", 18)
            await wait_for(lambda: host.text == "Hello there, again")
            host.save_host()
            saved = load_story(story_path_for(path))
            assert saved.header.author == "Old Author"
            assert story_authors(saved) == ["Old Author", "Hans", "Amina"]
            assert event_actor(saved, 0) == "Old Author"
            assert event_actor(saved, len(saved.events) - 1) == "Amina"
        finally:
            if guest is not None:
                await guest.close()
            await host.close()

    asyncio.run(scenario())


def test_share_dialog_asks_the_name_first_time_then_hosts(
    ink_home: Path,
) -> None:
    path = note_path(ink_home, "dialog.md", "Hello")

    async def scenario() -> None:
        app = InkTUI(
            initial_note=path,
            share_bind="127.0.0.1",
        )
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause()
            assert load_saved_name() is None
            await pilot.press("f2")
            await pilot.pause()
            assert isinstance(app.screen, ShareScreen)
            name_input = app.screen.query_one("#share-name", Input)
            assert app.focused is name_input

            name_input.value = "Hans"
            await pilot.press("enter")
            await pilot.pause()
            choices = app.screen.query_one("#share-choices", ListView)
            assert app.focused is choices
            await pilot.press("enter")
            await wait_for(lambda: app.room is not None)
            await pilot.pause()

            assert app.room.mode == "host"
            assert app.room.name == "Hans"
            assert load_saved_name() == "Hans"

            await app._close_room()
            await pilot.pause()
            assert path.read_text(encoding="utf-8") == "Hello"

            # Next time the saved name is prefilled and focus starts on the
            # choices, so hosting is just F2, Enter.
            await pilot.press("f2")
            await pilot.pause()
            assert isinstance(app.screen, ShareScreen)
            assert app.screen.query_one("#share-name", Input).value == "Hans"
            assert app.focused is app.screen.query_one("#share-choices", ListView)
            await pilot.press("escape")
            await pilot.pause()
            assert not isinstance(app.screen, ShareScreen)

    asyncio.run(scenario())


def test_share_dialog_joins_a_room_and_leaving_returns_to_the_note(
    ink_home: Path, tmp_path: Path
) -> None:
    mine = note_path(ink_home, "mine.md", "My note")
    host_note = tmp_path / "theirs" / "letter.md"
    host_note.parent.mkdir(parents=True)
    host_note.write_text("Their note", encoding="utf-8")

    async def scenario() -> None:
        host = await PresenceRoom.host(
            host_note, "Their note", name="Amina", bind="127.0.0.1", port=0
        )
        save_name("Hans")
        app = InkTUI(initial_note=mine)
        try:
            async with app.run_test(size=(120, 30)) as pilot:
                await pilot.pause()
                await pilot.press("f2")
                await pilot.pause()
                assert isinstance(app.screen, ShareScreen)
                choices = app.screen.query_one("#share-choices", ListView)
                choices.index = 1
                choices.focus()
                await pilot.press("enter")
                await pilot.pause()
                address = app.screen.query_one("#share-address", Input)
                assert app.focused is address
                assert "address" in widget_text(
                    app.screen.query_one("#share-hint", Static)
                )

                address.value = f"127.0.0.1:{host.server.port}"
                await pilot.press("enter")
                await wait_for(lambda: app.room is not None)
                await pilot.pause()

                assert app.room.mode == "guest"
                assert app.room.name == "Hans"
                assert app.room.note_name == "letter.md"
                editor = app.query_one("#editor", TextArea)
                assert editor.text == "Their note"
                assert app.current_path is None
                assert app.screen.has_class("guest-room")
                assert editor.theme == "ink"
                summary = app._shared_keybar_summary_text()
                assert str(summary.spans[0].style) == GUEST_BADGE_STYLE
                assert "guest" in widget_text(
                    app.query_one("#status-left", Static)
                )

                await app._close_room()
                await pilot.pause()
                assert app.room is None
                assert not app.screen.has_class("guest-room")
                assert app.current_path == mine
                assert app.query_one("#editor", TextArea).text == "My note"
                await pilot.press("ctrl+q")
                await pilot.pause(0.2)
        finally:
            if app.is_running:
                await app._close_room()
            await host.close()

    asyncio.run(scenario())
