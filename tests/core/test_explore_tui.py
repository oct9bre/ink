from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from shard.core.graph import Engine
from shard.core.models import Direction
from shard.tui.soul import SOUL_AVAILABLE
from textual.widgets import Static, TextArea

from ink.tui.app import CommandPalette, InkTUI
from ink.tui.explore import (
    ExploreApp,
    ExploreBody,
    ExploreHelpScreen,
    ExploreMapScreen,
    ExploreScreen,
)
from ink.tui.explore_graph import build_explore_graph
from ink.tui.explore_map import render_map

DIRECTION_KEYS = {
    Direction.UP: "up",
    Direction.DOWN: "down",
    Direction.LEFT: "left",
    Direction.RIGHT: "right",
}


def write_note(home: Path, name: str, text: str, mtime: float) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / name
    path.write_text(text, encoding="utf-8")
    path.touch()
    os.utime(path, (mtime, mtime))
    return path


def widget_text(widget: Static) -> str:
    return widget.content.plain


def test_ctrl_g_saves_and_explores_notes_back_to_ink(ink_home: Path) -> None:
    welcome = write_note(
        ink_home,
        "welcome.md",
        "# Welcome\n\nSee [[journal]] and [[missing]].\n",
        1_000,
    )
    write_note(ink_home, "journal.md", "# Journal\n\nBack to [[welcome]].\n", 2_000)

    async def scenario() -> None:
        app = InkTUI(initial_note=welcome)
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("x")
            await pilot.pause()
            assert app.query_one("#editor", TextArea).text.endswith("x")

            await pilot.press("ctrl+g")
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            assert welcome.read_text(encoding="utf-8").endswith("x")

            assert screen.engine.active_id == "welcome"
            assert screen.world_name == "welcome"
            assert "journal" in widget_text(
                screen.query_one("#explore-compass", Static)
            )
            assert "not yet written: missing" in widget_text(
                screen.query_one("#explore-links", Static)
            )
            assert "1/2 visited" in widget_text(
                screen.query_one("#status-right", Static)
            )
            body = screen.query_one("#explore-body")
            if isinstance(body, Static):
                assert "Welcome" in widget_text(body)
            else:
                assert "Welcome" in body._markdown

            exits = screen.engine.current_slide.exits
            direction = next(
                key for key, target in exits.items() if target == "journal"
            )
            await pilot.press(DIRECTION_KEYS[direction])
            await pilot.pause(0.15)
            assert screen.engine.active_id == "journal"
            assert "2/2 visited" in widget_text(
                screen.query_one("#status-right", Static)
            )
            assert "journal" in widget_text(
                screen.query_one("#explore-trail", Static)
            )

            await pilot.press("b")
            await pilot.pause(0.15)
            assert screen.engine.active_id == "welcome"
            assert screen.engine.history == []

            await pilot.press("tab")
            await pilot.pause(0.2)
            map_screen = app.screen
            assert isinstance(map_screen, ExploreMapScreen)
            canvas = widget_text(map_screen.query_one("#explore-map-canvas", Static))
            assert "╭" in canvas
            assert "welcome" in canvas
            assert "journal" in canvas

            await pilot.press("tab")
            await pilot.pause(0.1)
            assert app.screen is screen

            await pilot.press("q")
            await pilot.pause(0.15)
            assert not isinstance(app.screen, ExploreScreen)

    asyncio.run(scenario())


def test_command_palette_opens_explore(ink_home: Path) -> None:
    write_note(ink_home, "solo.md", "Just one note.\n", 1_000)

    async def scenario() -> None:
        app = InkTUI()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause(0.1)
            explore_index = [
                name for name, _ in CommandPalette.COMMANDS
            ].index("explore")
            for _ in range(explore_index):
                await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause(0.2)
            assert isinstance(app.screen, ExploreScreen)
            assert app.screen.engine.active_id == "solo"

    asyncio.run(scenario())


def test_overflow_links_are_numbered_jumps_and_help_is_available() -> None:
    notes = {
        "hub": "[[a]] [[b]] [[c]] [[d]] [[e]]",
        "a": "Leaf A",
        "b": "Leaf B",
        "c": "Leaf C",
        "d": "Leaf D",
        "e": "Leaf E",
    }
    explore = build_explore_graph(notes, "hub")

    async def scenario() -> None:
        app = ExploreApp(explore, "hub", soul=False)
        async with app.run_test(size=(110, 32)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            body = screen.query_one("#explore-body")
            assert isinstance(body, ExploreBody)

            links = widget_text(screen.query_one("#explore-links", Static))
            assert "also linked:" in links
            assert "[1]" in links
            target = explore.overflow["hub"][0]
            assert target == "e"
            await pilot.press("1")
            await pilot.pause(0.1)
            assert screen.engine.active_id == target
            assert target in screen.engine.visited
            links = widget_text(screen.query_one("#explore-links", Static))
            assert "[1]" in links and "hub" in links

            await pilot.press("?")
            await pilot.pause(0.1)
            assert isinstance(app.screen, ExploreHelpScreen)
            help_text = widget_text(
                app.screen.query_one("#explore-help-text", Static)
            )
            assert "Movement" in help_text
            assert "return to Ink" in help_text

            await pilot.press("escape")
            await pilot.pause(0.1)
            assert app.screen is screen

    asyncio.run(scenario())


def test_explore_plain_body_hides_soul_markup_but_keeps_prose() -> None:
    explore = build_explore_graph(
        {
            "a": (
                "# A\n\n"
                "Before [fade:duration=0.5;from=#4e586d]this phrase[/fade] after.\n\n"
                "::: fade duration=5.0\n"
                "Block line.\n"
                ":::\n"
            )
        },
        "a",
    )

    async def scenario() -> None:
        app = ExploreApp(explore, "a", soul=False)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            body = app.screen.query_one("#explore-body")
            assert isinstance(body, ExploreBody)
            assert "Before this phrase after." in body._markdown
            assert "Block line." in body._markdown
            assert "::: fade" not in body._markdown
            assert "[fade" not in body._markdown
            assert "4e586d" not in body._markdown

    asyncio.run(scenario())


def test_map_grows_with_visited_rooms() -> None:
    explore = build_explore_graph(
        {"a": "[[b]]", "b": "[[c]]", "c": "end"},
        "a",
    )
    engine = Engine(explore.graph)

    first_map = render_map(engine, explore.positions).plain
    assert "a" in first_map
    assert "b" in first_map
    assert "c" not in first_map

    direction = next(
        key for key, target in engine.current_slide.exits.items() if target == "b"
    )
    assert engine.navigate(direction)
    second_map = render_map(engine, explore.positions).plain
    assert "c" in second_map


async def wait_until(pilot, predicate, timeout: float = 3.0) -> bool:
    for _ in range(int(timeout / 0.02)):
        if predicate():
            return True
        await pilot.pause(0.02)
    return predicate()


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_soul_replay_draws_frames_and_finishes() -> None:
    explore = build_explore_graph(
        {
            "a": (
                "# A\n\n"
                "::: fade duration=3.0\n"
                "Fading words.\n"
                ":::\n\n"
                "Tail of the note.\n"
            )
        },
        "a",
    )

    async def scenario() -> None:
        app = ExploreApp(explore, "a", soul=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            body = screen.query_one("#explore-body", Static)
            stats = screen.query_one("#status-right", Static)
            keys = screen.query_one("#keybar", Static)
            assert screen.use_soul
            assert "Fading words." in widget_text(body)
            assert "Tail of the note." in widget_text(body)
            assert "soul playing" not in widget_text(stats)

            await pilot.press("s")
            await pilot.pause(0.05)
            assert screen.playing
            assert "soul playing" in widget_text(stats)
            assert "Space Skip" in widget_text(keys)

            assert await wait_until(pilot, lambda: not screen.playing, timeout=4.5)
            assert screen.playing is False
            assert screen._soul_error is None
            assert "Fading words." in widget_text(body)
            assert "Tail of the note." in widget_text(body)
            assert "soul playing" not in widget_text(stats)
            assert "soul error" not in widget_text(stats)
            assert "S Replay" in widget_text(keys)

    asyncio.run(scenario())


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_soul_playback_cancels_cleanly_for_navigation_and_overlays() -> None:
    notes = {
        "a": (
            "# A\n\n"
            "::: fade duration=5.0\n"
            "Slow line A.\n"
            ":::\n\n"
            "End of A.\n\n"
            "[[b]]\n"
        ),
        "b": (
            "# B\n\n"
            "::: fade duration=5.0\n"
            "Slow line B.\n"
            ":::\n\n"
            "[[a]]\n"
        ),
    }
    explore = build_explore_graph(notes, "a")

    async def scenario() -> None:
        app = ExploreApp(explore, "a", soul=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            body = screen.query_one("#explore-body", Static)
            stats = screen.query_one("#status-right", Static)
            assert isinstance(
                screen.query_one("#explore-scroll"), object
            )

            def replaying() -> bool:
                return screen.playing

            # Map while playing settles the current note first.
            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            await pilot.press("tab")
            await pilot.pause(0.15)
            assert isinstance(app.screen, ExploreMapScreen)
            assert not screen.playing
            await pilot.press("tab")
            await pilot.pause(0.1)
            assert app.screen is screen
            assert "Slow line A." in widget_text(body)
            assert "End of A." in widget_text(body)

            # Help while playing settles, and shows the Soul keys inside Ink.
            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            await pilot.press("?")
            await pilot.pause(0.1)
            assert isinstance(app.screen, ExploreHelpScreen)
            assert not screen.playing
            help_text = widget_text(
                app.screen.query_one("#explore-help-text", Static)
            )
            assert "skip the Soul playback" in help_text
            assert "replay this note with Soul" in help_text
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert app.screen is screen
            assert "Slow line A." in widget_text(body)
            assert "End of A." in widget_text(body)

            # Moving cancels playback and settles the arrival.
            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            direction = next(
                key
                for key, target in screen.engine.current_slide.exits.items()
                if target == "b"
            )
            await pilot.press(DIRECTION_KEYS[direction])
            await pilot.pause(0.15)
            assert screen.engine.active_id == "b"
            assert not screen.playing
            assert "Slow line B." in widget_text(body)

            # Back and restart stay clean while a replay is running.
            await pilot.press("s")
            await pilot.pause(0.05)
            await pilot.press("b")
            await pilot.pause(0.15)
            assert screen.engine.active_id == "a"
            assert not screen.playing
            assert "Slow line A." in widget_text(body)

            await pilot.press("s")
            await pilot.pause(0.05)
            await pilot.press("r")
            await pilot.pause(0.15)
            assert screen.engine.active_id == "a"
            assert screen.engine.history == []
            assert not screen.playing
            assert "End of A." in widget_text(body)

            # Skip, scrolling, and a second s all cancel the old worker.
            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            await pilot.press("space")
            await pilot.pause(0.15)
            assert not screen.playing
            assert "End of A." in widget_text(body)

            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            await pilot.press("pagedown")
            await pilot.pause(0.15)
            assert not screen.playing
            assert "End of A." in widget_text(body)

            await pilot.press("s")
            await pilot.pause(0.05)
            await pilot.press("s")
            await pilot.pause(0.05)
            assert replaying()
            assert screen._soul_error is None
            await pilot.press("space")
            await pilot.pause(0.15)
            assert not screen.playing
            assert "soul error" not in widget_text(stats)

            # A resize settles the current note rather than leaving a frame.
            await pilot.press("s")
            await pilot.pause(0.05)
            await pilot.resize_terminal(90, 28)
            await pilot.pause(0.25)
            assert not screen.playing
            assert screen._soul_error is None
            assert "End of A." in widget_text(body)

    asyncio.run(scenario())


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_soul_parse_errors_fall_back_to_plain_prose() -> None:
    explore = build_explore_graph(
        {
            "bad": (
                "::: fade duration=abc\n"
                "Broken prose.\n"
                ":::\n\n"
                "See [[ok]].\n"
            ),
            "ok": (
                "::: fade duration=0.3\n"
                "Healthy prose.\n"
                ":::\n\n"
                "Back to [[bad]].\n"
            ),
        },
        "bad",
    )

    async def scenario() -> None:
        app = ExploreApp(explore, "bad", soul=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            body = screen.query_one("#explore-body", Static)
            stats = screen.query_one("#status-right", Static)
            assert "Broken prose." in widget_text(body)
            assert "could not play" in widget_text(body)
            assert "soul error" in widget_text(stats)
            assert not screen.playing

            await pilot.press("s")
            await pilot.pause(0.1)
            assert not screen.playing
            assert screen._soul_error is not None
            assert "Broken prose." in widget_text(body)

            direction = next(
                key
                for key, target in screen.engine.current_slide.exits.items()
                if target == "ok"
            )
            await pilot.press(DIRECTION_KEYS[direction])
            await pilot.pause(0.15)
            assert screen.engine.active_id == "ok"
            assert screen._soul_error is None
            assert "Healthy prose." in widget_text(body)
            assert "soul error" not in widget_text(stats)

    asyncio.run(scenario())


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_ctrl_g_explore_plays_soul_inside_ink(ink_home: Path) -> None:
    note = write_note(
        ink_home,
        "mood.md",
        (
            "# Mood\n\n"
            "::: fade duration=3.0\n"
            "A fading line.\n"
            ":::\n\n"
            "End of mood.\n\n"
            "[[other]]\n"
        ),
        1_000,
    )
    write_note(
        ink_home,
        "other.md",
        "# Other\n\n::: type cps=5\nSlow other.\n:::\n",
        2_000,
    )

    async def scenario() -> None:
        app = InkTUI(initial_note=note)
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+g")
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            assert screen.use_soul
            body = screen.query_one("#explore-body", Static)
            stats = screen.query_one("#status-right", Static)

            await pilot.press("s")
            await pilot.pause(0.1)
            assert screen.playing
            assert "soul playing" in widget_text(stats)

            await pilot.press("space")
            await pilot.pause(0.15)
            assert not screen.playing
            assert "A fading line." in widget_text(body)
            assert "End of mood." in widget_text(body)
            assert "soul error" not in widget_text(stats)

            await pilot.press("s")
            await pilot.pause(0.05)
            assert screen.playing
            await pilot.press("?")
            await pilot.pause(0.1)
            assert isinstance(app.screen, ExploreHelpScreen)
            assert not screen.playing
            help_text = widget_text(
                app.screen.query_one("#explore-help-text", Static)
            )
            assert "replay this note with Soul" in help_text
            assert "skip the Soul playback" in help_text
            await pilot.press("escape")
            await pilot.pause(0.1)
            assert app.screen is screen
            assert "End of mood." in widget_text(body)

            await pilot.press("s")
            await pilot.pause(0.05)
            assert screen.playing
            await pilot.press("q")
            await pilot.pause(0.15)
            assert not isinstance(app.screen, ExploreScreen)

    asyncio.run(scenario())


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_soul_inline_tags_render_as_prose_without_error() -> None:
    explore = build_explore_graph(
        {
            "a": (
                "Before [fade:duration=0.5]this phrase[/fade] after.\n\n"
                "::: fade duration=5.0\n"
                "Block line.\n"
                ":::\n"
            )
        },
        "a",
    )

    async def scenario() -> None:
        app = ExploreApp(explore, "a", soul=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            body = screen.query_one("#explore-body", Static)
            stats = screen.query_one("#status-right", Static)
            assert screen._soul_error is None
            assert "Before this phrase after." in widget_text(body)
            assert "Block line." in widget_text(body)
            assert "soul error" not in widget_text(stats)

            await pilot.press("s")
            await pilot.pause(0.05)
            assert screen.playing
            await pilot.press("space")
            await pilot.pause(0.15)
            assert not screen.playing
            assert screen._soul_error is None
            assert "Before this phrase after." in widget_text(body)
            assert "Block line." in widget_text(body)

    asyncio.run(scenario())


def test_map_scrolls_left_right_as_well_as_up_down() -> None:
    explore = build_explore_graph(
        {
            "hub": "[[up]] [[right]] [[down]] [[left]]",
            "up": "north",
            "right": "east",
            "down": "south",
            "left": "west",
        },
        "hub",
    )

    async def scenario() -> None:
        app = ExploreApp(explore, "hub", soul=False)
        async with app.run_test(size=(40, 14)) as pilot:
            await pilot.pause(0.2)
            await pilot.press("tab")
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreMapScreen)

            scroll = screen.query_one("#explore-map-scroll")
            canvas = screen.query_one("#explore-map-canvas", Static)
            lines = canvas.content.plain.splitlines()
            # The canvas stays on one row per map line instead of wrapping.
            assert max(len(line) for line in lines) == 54
            assert scroll.max_scroll_x > 0
            assert scroll.max_scroll_y > 0

            await pilot.press("right")
            await pilot.pause(0.05)
            assert scroll.scroll_x == 1
            await pilot.press("down")
            await pilot.pause(0.05)
            assert scroll.scroll_y == 1
            await pilot.press("left")
            await pilot.pause(0.05)
            assert scroll.scroll_x == 0
            await pilot.press("up")
            await pilot.pause(0.05)
            assert scroll.scroll_y == 0

    asyncio.run(scenario())
