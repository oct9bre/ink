"""Ink's rendered Markdown: Textual's blocks with tables that belong to Ink.

Textual's ``Markdown`` widget already parses GFM tables, but it paints them
with the default theme's bright primary blue and throws away the column
alignment written in the delimiter row (``|---:|``). Ink's preview is part of
the same quiet navy card as the rest of the TUI, so tables get Ink's palette,
a hairline frame, a header strip, and preserve ``left`` / ``center`` /
``right`` alignment from the Markdown source.

Only the table block is replaced. Everything else — headings, lists, code,
links, tooltips, wikilinks, Soul stripping — is Textual's own block set.
"""

from __future__ import annotations

from typing import ClassVar

from textual.widgets import Markdown

try:  # Textual keeps markdown blocks in this module; guarded for older builds.
    from textual.widgets._markdown import MarkdownTable as _TextualTable
    from textual.widgets._markdown import (
        MarkdownTableCellContents,
        MarkdownTableContent,
    )
    from textual.widgets._markdown import MarkdownTH as _TextualTH
except ImportError:  # pragma: no cover - fallback for a Textual without tables
    _TextualTable = None  # type: ignore[assignment]
    MarkdownTableContent = None  # type: ignore[assignment]
    MarkdownTableCellContents = None  # type: ignore[assignment]
    _TextualTH = None  # type: ignore[assignment]


def _token_align(token) -> str | None:
    """Read ``text-align:right`` from a markdown-it ``th``/``td`` token."""
    attrs = getattr(token, "attrs", None) or {}
    style = str(attrs.get("style", ""))
    for declaration in style.split(";"):
        name, separator, value = declaration.partition(":")
        if separator and name.strip().lower() == "text-align":
            align = value.strip().lower()
            if align in {"left", "center", "right"}:
                return align
    return None


if _TextualTable is None:  # pragma: no cover - older Textual

    class InkMarkdown(Markdown):
        """Fallback: the stock Markdown widget."""

else:

    class InkTableContent(MarkdownTableContent):
        """Table grid that remembers each column's alignment."""

        def __init__(
            self,
            headers,
            rows,
            aligns: list[str | None] | None = None,
        ) -> None:
            super().__init__(headers, rows)
            self.aligns = aligns or []

        def _cell_classes(self, base: str, column: int) -> str:
            align = self.aligns[column] if column < len(self.aligns) else None
            if align and align != "left":
                return f"{base} align-{align}"
            return base

        def compose(self):
            for column, header in enumerate(self.headers):
                yield MarkdownTableCellContents(
                    header,
                    classes=self._cell_classes("header", column),
                ).with_tooltip(header)
            for row_index, row in enumerate(self.rows, 1):
                suffix = " last-row" if row_index == len(self.rows) else ""
                for cell_index, cell in enumerate(row, 1):
                    yield MarkdownTableCellContents(
                        cell,
                        classes=self._cell_classes(
                            f"row{row_index} cell{suffix}", cell_index - 1
                        ),
                        name=f"cell{row_index}.{cell_index}",
                    ).with_tooltip(cell.plain)
                self.last_row = row_index

        async def _update_rows(self, updated_rows) -> None:
            """Appended rows inherit their column's alignment."""
            self.styles.grid_size_columns = len(self.headers)
            await self.query_children(f".cell.row{self.last_row}").remove()
            new_cells = []
            for offset, (row_index, row) in enumerate(
                enumerate(updated_rows, self.last_row)
            ):
                suffix = (
                    " last-row"
                    if offset == len(updated_rows) - 1
                    else ""
                )
                for cell_index, cell in enumerate(row, 1):
                    new_cells.append(
                        MarkdownTableCellContents(
                            cell,
                            classes=self._cell_classes(
                                f"row{row_index} cell{suffix}", cell_index - 1
                            ),
                        ).with_tooltip(cell.plain)
                    )
                self.last_row = row_index
            await self.mount_all(new_cells)

    class InkTable(_TextualTable):
        """A Markdown table that keeps the delimiter row's alignment."""

        def _column_aligns(self, count: int) -> list[str | None]:
            aligns: list[str | None] = []

            def walk(blocks) -> None:
                for block in blocks:
                    if isinstance(block, _TextualTH) and len(aligns) < count:
                        aligns.append(_token_align(block._token))
                    if block._blocks:
                        walk(block._blocks)

            walk(self._blocks)
            return aligns

        def compose(self):
            headers, rows = self._get_headers_and_rows()
            self._headers = headers
            self._rows = rows
            yield InkTableContent(headers, rows, self._column_aligns(len(headers)))

    class InkMarkdown(Markdown):
        """Textual Markdown with Ink's aligned, themeable tables."""

        BLOCKS: ClassVar[dict[str, type]] = {
            **Markdown.BLOCKS,
            "table_open": InkTable,
        }


class PreviewMarkdown(InkMarkdown):
    """The focusable editor preview: keyboard scrolling like a pager."""

    can_focus = True
    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("up,k", "scroll_up", "Scroll up"),
        ("down,j", "scroll_down", "Scroll down"),
        ("pageup", "page_up", "Page up"),
        ("pagedown,space", "page_down", "Page down"),
        ("home", "scroll_home", "Top"),
        ("end", "scroll_end", "Bottom"),
    ]


__all__ = ["InkMarkdown", "InkTable", "InkTableContent", "PreviewMarkdown"]
