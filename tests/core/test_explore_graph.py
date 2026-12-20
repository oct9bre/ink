from __future__ import annotations

from pathlib import Path

import pytest
from shard.core.models import Direction

from ink.tui.explore_graph import (
    build_explore_graph,
    collect_notes,
    load_explore_graph,
    reachable_with_overflow,
)

OPPOSITE = {
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
    Direction.LEFT: Direction.RIGHT,
    Direction.RIGHT: Direction.LEFT,
}


def test_wikilinks_become_undirected_rooms_and_missing_are_not_rooms() -> None:
    notes = {
        "welcome": (
            "# Welcome\n\nSee [[journal|Journal]], [[friday-ideas#plan]] "
            "and [[missing]]. Ignore `[[coded]]`.\n"
        ),
        "journal": "No link back to welcome.\n",
        "friday-ideas": "Plan [[meeting]].\n",
        "meeting": "Done.\n",
        "isolated": "Only [[isolated]] itself.\n",
    }

    explore = build_explore_graph(notes, "welcome")

    assert set(explore.graph.nodes) == {
        "welcome",
        "journal",
        "friday-ideas",
        "meeting",
    }
    assert explore.start_id == "welcome"
    assert explore.missing == {"welcome": ("missing",)}
    assert "missing" not in explore.graph.nodes
    assert "coded" not in explore.missing["welcome"]
    assert "isolated" not in explore.graph.nodes

    # A one-way link is still a two-way corridor to walk back along.
    journal_exits = explore.graph.nodes["journal"].exits
    assert journal_exits[Direction.RIGHT] == "welcome"
    assert explore.graph.nodes["welcome"].exits[Direction.LEFT] == "journal"

    # Every directional exit is reciprocal and physically adjacent.
    for note_id, slide in explore.graph.nodes.items():
        for direction, target in slide.exits.items():
            assert target in explore.graph.nodes
            assert explore.graph.nodes[target].exits[OPPOSITE[direction]] == note_id
            ax, ay = explore.positions[note_id]
            bx, by = explore.positions[target]
            assert abs(ax - bx) + abs(ay - by) == 1

    assert len(set(explore.positions.values())) == len(explore.graph.nodes)
    assert explore.positions["welcome"] == (0, 0)


def test_overflow_links_keep_hub_leaves_reachable_without_inventing_exits() -> None:
    notes = {
        "hub": "[[a]] [[b]] [[c]] [[d]] [[e]]",
        "a": "Leaf A",
        "b": "Leaf B",
        "c": "Leaf C",
        "d": "Leaf D",
        "e": "Leaf E",
    }

    explore = build_explore_graph(notes, "hub")

    assert set(explore.graph.nodes) == {"hub", "a", "b", "c", "d", "e"}
    assert len(set(explore.positions.values())) == 6
    assert explore.overflow["hub"]
    overflow_leaf = explore.overflow["hub"][0]
    assert explore.overflow[overflow_leaf] == ("hub",)

    # Overflow is for links that could not become a side of the room.
    for note_id, slide in explore.graph.nodes.items():
        for target in slide.exits.values():
            ax, ay = explore.positions[note_id]
            bx, by = explore.positions[target]
            assert abs(ax - bx) + abs(ay - by) == 1
        for target in explore.overflow.get(note_id, ()):
            ax, ay = explore.positions[note_id]
            bx, by = explore.positions[target]
            assert abs(ax - bx) + abs(ay - by) != 1
            assert note_id in explore.overflow[target]

    assert reachable_with_overflow(explore) == set(explore.graph.nodes)


def test_layout_is_stable_for_the_same_notes() -> None:
    notes = {
        "welcome": "[[journal]] [[ideas]]",
        "journal": "[[meeting]]",
        "ideas": "[[meeting]]",
        "meeting": "end",
    }

    first = build_explore_graph(notes, "welcome")
    second = build_explore_graph(notes, "welcome")

    assert first.positions == second.positions
    assert first.graph.nodes.keys() == second.graph.nodes.keys()


def test_collect_notes_reads_readable_markdown_only(tmp_path: Path) -> None:
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "alpha.md").write_text("# Alpha\n", encoding="utf-8")
    (notes / "beta.md").write_text("Beta\n", encoding="utf-8")
    (notes / "ignored.txt").write_text("not a note\n", encoding="utf-8")
    (notes / "folder.md").mkdir()
    (notes / "broken.md").write_bytes(b"\xff\xfe")

    collected = collect_notes(notes)

    assert collected == {"alpha": "# Alpha\n", "beta": "Beta\n"}


def test_load_explore_graph_rejects_a_missing_start(tmp_path: Path) -> None:
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "alpha.md").write_text("Alpha\n", encoding="utf-8")

    assert load_explore_graph(notes, "alpha").start_id == "alpha"
    with pytest.raises(KeyError):
        load_explore_graph(notes, "missing")
    with pytest.raises(ValueError):
        build_explore_graph({"alpha": "Alpha"}, "missing")
