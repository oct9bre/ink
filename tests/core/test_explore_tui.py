from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pytest
from shard.core.graph import Engine
from shard.core.models import Direction
from shard.tui.soul import SOUL_AVAILABLE
from textual.widgets import Static, TextArea

from ink.tui.app import InkTUI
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
                screen.query_one("#explore-stats", Static)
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
                screen.query_one("#explore-stats", Static)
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
            for _ in range(4):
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


@pytest.mark.skipif(not SOUL_AVAILABLE, reason="soul-cli is not installed")
def test_soul_replay_is_optional_and_can_be_skipped() -> None:
    explore = build_explore_graph({"a": "Hello from [[b]]", "b": "Bye"}, "a")

    async def scenario() -> None:
        app = ExploreApp(explore, "a", soul=True)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause(0.2)
            screen = app.screen
            assert isinstance(screen, ExploreScreen)
            assert screen.use_soul
            assert "Hello" in widget_text(
                screen.query_one("#explore-body", Static)
            )

            await pilot.press("s")
            await pilot.pause(0.05)
            assert screen.playing
            assert "soul playing" in widget_text(
                screen.query_one("#explore-stats", Static)
            )
            assert "space skip" in widget_text(
                screen.query_one("#explore-keys", Static)
            )

            await pilot.press("space")
            await pilot.pause(0.15)
            assert not screen.playing
            assert "Hello from [[b]]" in widget_text(
                screen.query_one("#explore-body", Static)
            )

    asyncio.run(scenario())
