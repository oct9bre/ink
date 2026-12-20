from __future__ import annotations

from ink.tui.graph import link_graph, link_graph_plain


def test_link_graph_draws_connected_boxes_and_marks_missing() -> None:
    plain = link_graph_plain(
        "hydro",
        ["basin-map", "missing"],
        {"basin-map": "basin-map"},
    )

    assert "◆ hydro" in plain
    assert "◆ basin-map" in plain
    assert "◇ missing (missing)" in plain
    assert "┬" in plain and "┴" in plain and "│" in plain
    assert plain.count("╭") == 3
    assert plain.count("╰") == 3

    # Every box row has the same width, so the boxes line up.
    box_rows = [line for line in plain.splitlines() if line.startswith(("╭", "│", "╰"))]
    assert len({len(line) for line in box_rows}) == 1


def test_link_graph_truncates_to_width_and_summarises_extra_links() -> None:
    links = [
        "a-very-long-linked-note-name",
        "another-long-linked-note",
        "third",
    ]
    plain = link_graph_plain(
        "current-note",
        links,
        {},
        max_width=18,
        max_links=1,
    )

    box_rows = [line for line in plain.splitlines() if line.startswith(("╭", "│", "╰"))]
    assert max(len(line) for line in box_rows) == 18
    assert "…" in plain
    assert "… +2 more" in plain


def test_link_graph_has_no_connector_for_a_lone_note() -> None:
    plain = link_graph_plain("only", [], {}, max_width=16).strip()
    assert "◆ only" in plain
    assert "┬" not in plain
    assert "┴" not in plain
    assert link_graph("only", [], {}).plain == plain + "\n"
