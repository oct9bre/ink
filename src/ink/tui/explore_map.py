"""Ink-styled rendering of Shard's discovered-room map.

The room positions come from :mod:`ink.tui.explore_graph`; the renderer draws
visited rooms, their immediate exits and the physical links between adjacent
boxes using Ink's quiet palette. It is pure so the map can be checked without
mounting a Textual app.
"""

from __future__ import annotations

from rich.text import Text
from shard.core.graph import DIRECTION_ORDER, Engine, SlideGraph
from shard.core.models import Direction

from .theme import (
    DIM,
    FAINT,
    GREEN,
    MAGENTA,
    TEXT,
    TEXT_BRIGHT,
)

BOX_W = 16
BOX_H = 3
GAP_X = 3
GAP_Y = 1
CELL_W = BOX_W + GAP_X
CELL_H = BOX_H + GAP_Y

DELTA = {
    Direction.UP: (0, -1),
    Direction.DOWN: (0, 1),
    Direction.LEFT: (-1, 0),
    Direction.RIGHT: (1, 0),
}


def room_name(node_id: str, max_len: int) -> str:
    name = " ".join(node_id.replace("_", " ").split())
    if len(name) > max_len:
        name = name[: max_len - 1].rstrip() + "…"
    return name


def visible_rooms(engine: Engine) -> set[str]:
    """Visited rooms plus exits of visited rooms that were never entered."""
    graph = engine.graph
    visible = set(engine.visited)
    for node_id in list(visible):
        slide = graph.nodes.get(node_id)
        if not slide:
            continue
        for direction in DIRECTION_ORDER:
            target = slide.exits.get(direction)
            if target and target in graph.nodes:
                visible.add(target)
    return visible


def render_map(
    engine: Engine,
    positions: dict[str, tuple[int, int]],
    graph: SlideGraph | None = None,
) -> Text:
    """Render the discovered part of the note graph as a grid of boxes."""
    graph = graph or engine.graph
    visited = set(engine.visited)
    visible = visible_rooms(engine) & set(positions)
    if not visible:
        return Text("")

    xs = [positions[node][0] for node in visible]
    ys = [positions[node][1] for node in visible]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    width = (max_x - min_x + 1) * CELL_W - GAP_X
    height = (max_y - min_y + 1) * CELL_H - GAP_Y
    canvas: list[list[tuple[str, str]]] = [
        [(" ", "") for _ in range(width)] for _ in range(height)
    ]

    def put(row: int, col: int, char: str, style: str = "") -> None:
        if 0 <= row < height and 0 <= col < width:
            canvas[row][col] = (char, style)

    def origin(node_id: str) -> tuple[int, int]:
        x, y = positions[node_id]
        return (x - min_x) * CELL_W, (y - min_y) * CELL_H

    for node_id in sorted(
        visible, key=lambda node: (positions[node][1], positions[node][0])
    ):
        bx, by = origin(node_id)
        current = node_id == engine.active_id
        if current:
            border = f"bold {MAGENTA}"
        elif node_id in visited:
            border = DIM
        else:
            border = FAINT

        for col in range(bx + 1, bx + BOX_W - 1):
            put(by, col, "─", border)
            put(by + BOX_H - 1, col, "─", border)
        put(by, bx, "╭", border)
        put(by, bx + BOX_W - 1, "╮", border)
        put(by + BOX_H - 1, bx, "╰", border)
        put(by + BOX_H - 1, bx + BOX_W - 1, "╯", border)
        for box_row in range(by + 1, by + BOX_H - 1):
            put(box_row, bx, "│", border)
            put(box_row, bx + BOX_W - 1, "│", border)

        marker = "◆" if current else ("●" if node_id in visited else "○")
        marker_style = (
            MAGENTA if current else (GREEN if node_id in visited else DIM)
        )
        name_style = (
            f"bold {TEXT_BRIGHT}"
            if current
            else (TEXT if node_id in visited else DIM)
        )
        name = room_name(node_id, BOX_W - 5)
        label_row = by + 1
        put(label_row, bx + 1, " ", border)
        put(label_row, bx + 2, marker, marker_style)
        put(label_row, bx + 3, " ", border)
        for index in range(BOX_W - 5):
            char = name[index] if index < len(name) else " "
            put(
                label_row,
                bx + 4 + index,
                char,
                name_style if index < len(name) else border,
            )

    pairs: set[tuple[str, str]] = set()
    for node_id in visible:
        slide = graph.nodes[node_id]
        x, y = positions[node_id]
        for direction in DIRECTION_ORDER:
            target = slide.exits.get(direction)
            if (
                target not in visible
                or target == node_id
                or target not in positions
            ):
                continue
            dx, dy = DELTA[direction]
            if positions[target] == (x + dx, y + dy):
                pairs.add(tuple(sorted((node_id, target))))

    for first, second in sorted(pairs):
        (ax, ay), (bx, by) = positions[first], positions[second]
        if abs(ax - bx) + abs(ay - by) != 1:
            continue
        if ay == by:
            left, right = (first, second) if ax < bx else (second, first)
            lx, ly = origin(left)
            rx, _ = origin(right)
            link_row = ly + 1
            put(link_row, lx + BOX_W - 1, "├", FAINT)
            put(link_row, rx, "┤", FAINT)
            for col in range(lx + BOX_W, rx):
                put(link_row, col, "─", FAINT)
        else:
            upper, lower = (first, second) if ay < by else (second, first)
            ux, uy = origin(upper)
            _, ly = origin(lower)
            col = ux + BOX_W // 2
            put(uy + BOX_H - 1, col, "┬", FAINT)
            put(uy + BOX_H, col, "│", FAINT)
            put(ly, col, "┴", FAINT)

    out = Text()
    for row_index, row in enumerate(canvas):
        if row_index:
            out.append("\n")
        end = width
        while end > 0 and row[end - 1] == (" ", ""):
            end -= 1
        index = 0
        while index < end:
            style = row[index][1]
            next_index = index + 1
            while next_index < end and row[next_index][1] == style:
                next_index += 1
            out.append(
                "".join(char for char, _ in row[index:next_index]),
                style=style or None,
            )
            index = next_index
    return out


__all__ = ["render_map", "room_name", "visible_rooms"]
