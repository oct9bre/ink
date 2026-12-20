"""Build a Shard slide graph from Ink notes linked with ``[[wikilinks]]``.

Notes stay plain Markdown. At runtime the links between existing notes are
treated as two-way corridors and laid onto a small integer grid starting at the
note being explored. Notes that end up beside each other get a directional
Shard exit; links that could not fit on one of a room's four sides are kept as
overflow jumps rather than invented directions.

The module is pure: it takes note text in and returns a ``SlideGraph`` plus
the layout and overflow lists. Reading files and running the TUI happen
elsewhere, so the link and layout rules can be tested without a terminal.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from shard.core.graph import SlideGraph
from shard.core.models import Direction, Slide

from .context import extract_links

VECTORS: tuple[tuple[int, int], ...] = ((0, -1), (1, 0), (0, 1), (-1, 0))
VECTOR_TO_DIRECTION = {
    (0, -1): Direction.UP,
    (1, 0): Direction.RIGHT,
    (0, 1): Direction.DOWN,
    (-1, 0): Direction.LEFT,
}


@dataclass(frozen=True)
class ExploreGraph:
    """One connected group of notes prepared for Shard's engine."""

    graph: SlideGraph
    positions: dict[str, tuple[int, int]]
    overflow: dict[str, tuple[str, ...]]
    missing: dict[str, tuple[str, ...]]

    @property
    def start_id(self) -> str:
        return self.graph.start_node_id or ""


def collect_notes(notes_dir: Path) -> dict[str, str]:
    """Read every readable ``*.md`` note in a directory, keyed by stem."""
    texts: dict[str, str] = {}
    if not notes_dir.is_dir():
        return texts
    for path in sorted(notes_dir.glob("*.md"), key=lambda item: item.name.casefold()):
        if not path.is_file():
            continue
        try:
            texts[path.stem] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
    return texts


def load_explore_graph(notes_dir: Path, start_id: str) -> ExploreGraph:
    """Read a notes directory and build the component containing ``start_id``."""
    notes = collect_notes(notes_dir)
    if start_id not in notes:
        raise KeyError(start_id)
    return build_explore_graph(notes, start_id)


def _component(start_id: str, adjacency: dict[str, set[str]]) -> list[str]:
    """Breadth-first order of the undirected component, stable by note name."""
    order = [start_id]
    seen = {start_id}
    queue: deque[str] = deque([start_id])
    while queue:
        current = queue.popleft()
        for neighbour in sorted(
            adjacency[current], key=lambda name: (name.casefold(), name)
        ):
            if neighbour in seen:
                continue
            seen.add(neighbour)
            order.append(neighbour)
            queue.append(neighbour)
    return order


def _layout(order: list[str], adjacency: dict[str, set[str]]) -> dict[str, tuple[int, int]]:
    """Place connected notes on a compact grid, starting at ``(0, 0)``."""
    positions: dict[str, tuple[int, int]] = {order[0]: (0, 0)}
    occupied: set[tuple[int, int]] = {(0, 0)}

    for note_id in order[1:]:
        anchors = [
            positions[neighbour]
            for neighbour in sorted(
                adjacency[note_id], key=lambda name: (name.casefold(), name)
            )
            if neighbour in positions
        ]

        candidates: set[tuple[int, int]] = set()
        for x, y in anchors:
            for dx, dy in VECTORS:
                cell = (x + dx, y + dy)
                if cell not in occupied:
                    candidates.add(cell)

        # A hub with more links than free sides may not be able to sit beside
        # any of its linked notes. Keep it in the same neighbourhood anyway;
        # the link becomes an overflow jump instead of a spatial exit.
        if not candidates:
            for x, y in positions.values():
                for dx, dy in VECTORS:
                    cell = (x + dx, y + dy)
                    if cell not in occupied:
                        candidates.add(cell)

        anchor_set = set(anchors)
        if not anchor_set:
            anchor_set = set(positions.values())

        def rank(
            cell: tuple[int, int],
            anchors_for_rank: set[tuple[int, int]] = anchor_set,
        ) -> tuple[int, int, int, int]:
            x, y = cell
            linked_sides = sum(
                1
                for ax, ay in anchors_for_rank
                if abs(ax - x) + abs(ay - y) == 1
            )
            return (-linked_sides, abs(x) + abs(y), y, x)

        chosen = min(candidates, key=rank)
        positions[note_id] = chosen
        occupied.add(chosen)

    return positions


def _manhattan(first: tuple[int, int], second: tuple[int, int]) -> int:
    return abs(first[0] - second[0]) + abs(first[1] - second[1])


def build_explore_graph(notes: dict[str, str], start_id: str) -> ExploreGraph:
    """Turn a mapping of note stems to Markdown into one connected slide graph."""
    if start_id not in notes:
        raise ValueError(f"note '{start_id}' does not exist")

    known = {name.casefold(): name for name in sorted(notes)}
    adjacency: dict[str, set[str]] = {name: set() for name in notes}
    missing_links: dict[str, list[str]] = {name: [] for name in notes}

    for note_id in sorted(notes, key=lambda name: (name.casefold(), name)):
        for target in extract_links(notes[note_id]):
            resolved = known.get(target.casefold())
            if resolved is None:
                missing_links[note_id].append(target)
            elif resolved != note_id:
                adjacency[note_id].add(resolved)
                adjacency[resolved].add(note_id)

    order = _component(start_id, adjacency)
    positions = _layout(order, adjacency)

    slides: dict[str, Slide] = {}
    overflow: dict[str, tuple[str, ...]] = {}
    missing: dict[str, tuple[str, ...]] = {}

    for note_id in order:
        exits: dict[Direction, str] = {}
        extra: list[str] = []
        for neighbour in sorted(
            adjacency[note_id], key=lambda name: (name.casefold(), name)
        ):
            if _manhattan(positions[note_id], positions[neighbour]) == 1:
                dx = positions[neighbour][0] - positions[note_id][0]
                dy = positions[neighbour][1] - positions[note_id][1]
                exits[VECTOR_TO_DIRECTION[(dx, dy)]] = neighbour
            else:
                extra.append(neighbour)
        slides[note_id] = Slide(
            id=note_id,
            content=notes[note_id].strip(),
            exits=exits,
        )
        if extra:
            overflow[note_id] = tuple(extra)
        if missing_links[note_id]:
            seen: set[str] = set()
            unwritten: list[str] = []
            for target in missing_links[note_id]:
                key = target.casefold()
                if key not in seen:
                    seen.add(key)
                    unwritten.append(target)
            missing[note_id] = tuple(unwritten)

    graph = SlideGraph(nodes=slides, start_node_id=start_id)
    return ExploreGraph(
        graph=graph,
        positions=positions,
        overflow=overflow,
        missing=missing,
    )


def reachable_with_overflow(explore: ExploreGraph) -> set[str]:
    """Every room reachable through directional exits and overflow jumps."""
    seen = {explore.start_id}
    queue: deque[str] = deque([explore.start_id])
    while queue:
        current = queue.popleft()
        slide = explore.graph.nodes[current]
        targets = list(slide.exits.values())
        targets.extend(explore.overflow.get(current, ()))
        for target in targets:
            if target in explore.graph.nodes and target not in seen:
                seen.add(target)
                queue.append(target)
    return seen
