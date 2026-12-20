"""A small node-link glyph graph for the context pane.

Notes reference each other through ``[[wikilinks]]``. Instead of a plain
bullet list, the linked-notes section draws the current note and its targets
as boxes connected by box-drawing lines: a root node at the top with a
centred line down through each linked target. Missing targets are hollow.

The renderer is pure — it takes names and returns a Rich ``Text`` — so its
truncation and link-closing rules are unit-tested without a terminal.
"""

from __future__ import annotations

from rich.text import Text

from .theme import (
    BORDER,
    DIM,
    FAINT,
    GREEN,
    RED,
    TEXT,
    TEXT_BRIGHT,
    YELLOW,
)


def _clip(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    if width == 1:
        return "…"
    return text[: width - 1] + "…"


def _node_name(kind: str, name: str) -> str:
    if kind == "missing":
        return f"{name} (missing)"
    return name


def link_graph(
    current: str,
    links: list[str],
    known: dict[str, str],
    *,
    max_width: int = 30,
    max_links: int = 4,
) -> Text:
    """Render the current note and its linked targets as connected boxes."""
    nodes: list[tuple[str, str]] = [("current", current)]
    for target in links[:max_links]:
        resolved = known.get(target.casefold())
        if resolved:
            nodes.append(("resolved", resolved))
        else:
            nodes.append(("missing", target))

    labels = [
        ("◆ " if kind != "missing" else "◇ ") + _node_name(kind, name)
        for kind, name in nodes
    ]
    width = min(max_width, max(len(label) for label in labels) + 4)
    width = max(width, 10)
    label_width = width - 4
    labels = [_clip(label, label_width) for label in labels]
    center = width // 2
    left_arm = "─" * (center - 1)
    right_arm = "─" * (width - 2 - center)

    graph = Text()

    def border(left: str, joint: str, right: str, style: str = BORDER) -> None:
        graph.append(left + left_arm + joint + right_arm + right + "\n", style=style)

    def connector() -> None:
        graph.append(" " * center + "│\n", style=BORDER)

    remaining = max(0, len(links) - max_links)
    for index, ((kind, name), label) in enumerate(zip(nodes, labels)):
        has_next = index < len(nodes) - 1 or (index == len(nodes) - 1 and remaining > 0)
        if index == 0:
            border("╭", "─", "╮", BORDER)
        else:
            border("╭", "┴", "╮", BORDER)

        pad = " " * max(0, label_width - len(label))
        glyph, rest = label[0], label[1:]
        if kind == "missing":
            glyph_style = f"bold {RED}"
            name_style = DIM
        elif kind == "current":
            glyph_style = f"bold {YELLOW}"
            name_style = f"bold {TEXT_BRIGHT}"
        else:
            glyph_style = f"bold {GREEN}"
            name_style = TEXT

        graph.append("│ ", style=BORDER)
        graph.append(glyph, style=glyph_style)
        if rest.startswith(" "):
            graph.append(" ")
            rest = rest[1:]
        if kind == "missing" and rest.endswith(" (missing)"):
            target = rest[: -len(" (missing)")]
            graph.append(target, style=TEXT)
            graph.append(" (missing)", style=f"italic {FAINT}")
            # Padding must be based on the printed label, not the coloured split.
            pad = " " * max(0, label_width - len(label))
        else:
            graph.append(rest, style=name_style)
        graph.append(pad)
        graph.append(" │\n", style=BORDER)

        if has_next:
            border("╰", "┬", "╯", BORDER)
            connector()
        else:
            border("╰", "─", "╯", BORDER)

    if remaining:
        graph.append(" " * center + f"… +{remaining} more\n", style=FAINT)
    return graph


def link_graph_plain(
    current: str,
    links: list[str],
    known: dict[str, str],
    *,
    max_width: int = 30,
    max_links: int = 4,
) -> str:
    """Plain-text form of :func:`link_graph` (helpful for tests)."""
    return link_graph(
        current, links, known, max_width=max_width, max_links=max_links
    ).plain
