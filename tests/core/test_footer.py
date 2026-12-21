from __future__ import annotations

import asyncio
import os
from pathlib import Path

from recho import Story, StoryHeader
from shard.core.models import Direction
from textual.widgets import Static, TextArea

from ink.tui.app import CommandPalette, InkTUI
from ink.tui.chrome import (
    EXPLORE_BADGE_STYLE,
    KEYCAP_BG,
    KEYCAP_BORDER_LEFT,
    KEYCAP_BORDER_RIGHT,
    KEYCAP_EDGE,
    KEYCAP_KEY_BG,
    REPLAY_BADGE_STYLE,
    keycap_bar,
    keycap_bar_width,
)
from ink.tui.context import format_clock
from ink.tui.explore import ExploreApp, ExploreScreen
from ink.tui.explore_graph import build_explore_graph
from ink.tui.replay import ReplayScreen
from ink.tui.theme import GREEN, MAGENTA, SELECTION_BG, TEXT_BRIGHT, YELLOW

DIRECTION_KEYS = {
    Direction.UP: "up",
    Direction.DOWN: "down",
    Direction.LEFT: "left",
    Direction.RIGHT: "right",
}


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
        async with app.run_test(size=(170, 36)) as pilot:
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
                ("F2", "Share"),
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
            assert "F2 Share" in widget_text(keybar)
            assert "^B Sidebar" not in widget_text(keybar)

            await pilot.resize_terminal(120, 34)
            await pilot.pause(0.2)
            plain = widget_text(keybar)
            assert keybar.content.cell_len <= 120 - 4
            assert "^N New" in plain
            assert "^T Preview" in plain
            assert "F2 Share" in plain
            assert "^Q Quit" in plain
            assert "^B Sidebar" not in plain
            assert "^G Explore" not in plain
            assert "^R Replay" not in plain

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


def test_replay_footer_matches_normal_layout_with_green_accent(
    ink_home: Path,
) -> None:
    note = write_note_at(ink_home, "replay.md", "Hello world", 1_700_000_000.0)
    story = Story(
        header=StoryHeader(title="replay", initial_text="Hello world"),
        events=[],
    )

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ReplayScreen)

            left = screen.query_one("#status-left", Static)
            right = screen.query_one("#status-right", Static)
            keybar = screen.query_one("#keybar", Static)
            assert screen.query_one("#footer").size.height == 2
            assert left.size.height == 1
            assert right.size.height == 1
            assert keybar.size.height == 1

            assert widget_text(left) == (
                "~/.ink/notes/replay.md • UTF-8 • Markdown • saved "
                + format_clock(note.stat().st_mtime)
            )
            assert widget_text(right) == (
                "event 0/0  ·  00:00 / 00:00  ·  ● finished"
            )

            plain = widget_text(keybar)
            assert " REPLAY " in plain
            assert "replay.md" in plain
            assert "0 events" in plain
            for key, label in (
                ("Space", "Replay"),
                ("←", "−10"),
                ("→", "+10"),
                ("R", "Restart"),
                ("^T", "Preview"),
                ("Q", "Close"),
            ):
                assert (
                    f"{KEYCAP_BORDER_LEFT}{key} {label}"
                    f"{KEYCAP_BORDER_RIGHT}" in plain
                )

            styles = [
                (plain[span.start : span.end], str(span.style))
                for span in keybar.content.spans
            ]
            assert any(
                text == " REPLAY " and style == REPLAY_BADGE_STYLE
                for text, style in styles
            )
            assert GREEN in REPLAY_BADGE_STYLE

            top = screen.query_one("#replay-topbar", Static)
            label_start = top.content.plain.index("replay")
            assert any(
                span.start <= label_start < span.end
                and GREEN in str(span.style)
                for span in top.content.spans
            )
            assert any(
                right.content.plain[span.start : span.end] == "finished"
                and GREEN in str(span.style)
                for span in right.content.spans
            )

            await pilot.press("ctrl+t")
            await pilot.pause(0.1)
            assert "^T Source" in widget_text(keybar)

            await pilot.resize_terminal(84, 30)
            await pilot.pause(0.2)
            narrow = widget_text(keybar)
            assert keybar.content.cell_len <= 84 - 4
            assert "Q Close" in narrow

            await pilot.press("q")
            await pilot.pause(0.1)
            assert not isinstance(app.screen, ReplayScreen)

    asyncio.run(scenario())


def test_explore_footer_matches_normal_layout_with_purple_accent(
    ink_home: Path,
) -> None:
    base = 1_700_000_000.0
    hub_text = "# Hub\n\nRead [[leaf]].\n"
    leaf_text = "# Leaf\n\nBack to [[hub]].\n"
    hub = write_note_at(ink_home, "hub.md", hub_text, base)
    write_note_at(ink_home, "leaf.md", leaf_text, base + 100)
    explore = build_explore_graph({"hub": hub_text, "leaf": leaf_text}, "hub")

    async def scenario() -> None:
        app = ExploreApp(explore, "hub", soul=False)
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause(0.25)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)

            left = screen.query_one("#status-left", Static)
            right = screen.query_one("#status-right", Static)
            keybar = screen.query_one("#keybar", Static)
            assert screen.query_one("#footer").size.height == 2
            assert left.size.height == 1
            assert right.size.height == 1
            assert keybar.size.height == 1

            assert widget_text(left) == (
                "~/.ink/notes/hub.md • UTF-8 • Markdown • saved "
                + format_clock(hub.stat().st_mtime)
            )
            assert widget_text(right) == "step 0  ·  1/2 visited"
            plain = widget_text(keybar)
            assert " EXPLORE " in plain
            assert "1/2: hub.md" in plain
            assert "4 words" in plain
            for key, label in (
                ("B", "Back"),
                ("Tab", "Map"),
                ("R", "Restart"),
                ("?", "Help"),
                ("Q", "Back"),
            ):
                assert (
                    f"{KEYCAP_BORDER_LEFT}{key} {label}"
                    f"{KEYCAP_BORDER_RIGHT}" in plain
                )
            assert "S Replay" not in plain

            styles = [
                (plain[span.start : span.end], str(span.style))
                for span in keybar.content.spans
            ]
            assert any(
                text == " EXPLORE " and style == EXPLORE_BADGE_STYLE
                for text, style in styles
            )
            assert MAGENTA in EXPLORE_BADGE_STYLE

            brand = screen.query_one("#explore-brand", Static)
            brand_start = brand.content.plain.index("explore")
            assert any(
                span.start <= brand_start < span.end
                and MAGENTA in str(span.style)
                for span in brand.content.spans
            )

            direction = next(
                key
                for key, target in screen.engine.current_slide.exits.items()
                if target == "leaf"
            )
            await pilot.press(DIRECTION_KEYS[direction])
            await pilot.pause(0.15)
            assert widget_text(right) == "step 1  ·  2/2 visited"
            assert "2/2: leaf.md" in widget_text(keybar)

            await pilot.resize_terminal(80, 28)
            await pilot.pause(0.2)
            narrow = widget_text(keybar)
            assert keybar.content.cell_len <= 80 - 4
            assert "Q Back" in narrow

    asyncio.run(scenario())


def test_replay_names_both_authors_and_colours_whose_hand_moved(
    ink_home: Path,
) -> None:
    from recho import Recorder

    from ink.tui.echo import record_change_for, remember_authors
    from ink.tui.replay import author_color

    note = write_note_at(ink_home, "shared.md", "Dear old friend", 1_700_000_000.0)
    recorder = Recorder(
        title="shared", buffer="Dear old friend", initial_text="Dear old friend"
    )
    record_change_for(recorder, "Dear old friend,", "Hans")
    record_change_for(recorder, "Dear old friend, again", "Amina")
    story = recorder.finalize()
    remember_authors(story, "Hans", "Amina")

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(140, 36)) as pilot:
            await pilot.pause()
            app.push_screen(ReplayScreen(note, story))
            await pilot.pause(0.3)
            screen = app.screen
            assert isinstance(screen, ReplayScreen)

            title = screen.query_one("#replay-title", Static).content
            assert "with Hans & Amina" in title.plain
            for name in ("Hans", "Amina"):
                start = title.plain.index(name)
                assert any(
                    span.start <= start < span.end
                    and author_color(name, ["Hans", "Amina"]) in str(span.style)
                    for span in title.spans
                )

            right = screen.query_one("#status-right", Static).content
            assert "Amina" in right.plain
            assert any(
                right.plain[span.start : span.end] == "Amina"
                and author_color("Amina", ["Hans", "Amina"]) in str(span.style)
                for span in right.spans
            )

            await pilot.press("q")
            await pilot.pause(0.1)

    asyncio.run(scenario())
