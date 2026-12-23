"""Terminal presentation. Commands decide *what* to say; this module says it."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import ClassVar

from pygments.style import Style as PygmentsStyle
from pygments.token import (
    Comment,
    Generic,
    Keyword,
    Name,
    Number,
    Operator,
    String,
    Token,
)
from pygments.token import Error as PygmentsError
from rich import box
from rich.console import Console, ConsoleOptions, RenderResult
from rich.markdown import Heading, Markdown, TableElement
from rich.panel import Panel
from rich.style import Style
from rich.syntax import PygmentsSyntaxTheme
from rich.table import Table
from rich.text import Text
from rich.theme import Theme
from shard.core.markup import strip_soul_markup

from .palette import (
    BLUE,
    BORDER,
    CODE_BG,
    CYAN,
    DIM,
    FAINT,
    GOLD,
    GREEN,
    MAGENTA,
    ORANGE,
    PANEL,
    PANEL_DEEP,
    RED,
    TEAL,
    TEXT,
    YELLOW,
)
from .utils import display_path, safe_terminal_text

#: Markdown in the terminal should look like the TUI preview, not like Rich's
#: default palette.
INK_THEME = Theme(
    {
        "markdown.h1": f"bold {BLUE}",
        "markdown.h2": f"bold {CYAN}",
        "markdown.h3": f"bold {MAGENTA}",
        "markdown.h4": f"bold {GREEN}",
        "markdown.h5": f"bold {YELLOW}",
        "markdown.h6": f"bold {ORANGE}",
        "markdown.strong": f"bold {GOLD}",
        "markdown.em": f"italic {MAGENTA}",
        "markdown.s": f"strike {DIM}",
        "markdown.code": f"{GREEN} on {CODE_BG}",
        "markdown.code_block": f"{TEAL} on {PANEL_DEEP}",
        "markdown.block_quote": f"italic {DIM}",
        "markdown.item.bullet": f"bold {BLUE}",
        "markdown.item.number": f"bold {CYAN}",
        "markdown.link": f"{CYAN} underline",
        "markdown.link_url": f"{DIM} underline",
        "markdown.hr": FAINT,
        "markdown.table.border": BORDER,
        "markdown.table.header": f"bold {TEXT}",
        "markdown.kbd": f"bold {YELLOW}",
    }
)


class InkCodeStyle(PygmentsStyle):
    """Syntax colours from the shared Ink palette, on a quiet navy slab."""

    background_color = PANEL_DEEP
    default_style = ""
    styles: ClassVar[dict] = {
        Token: TEXT,
        Comment: f"italic {DIM}",
        Keyword: f"bold {MAGENTA}",
        Keyword.Constant: f"bold {ORANGE}",
        Keyword.Type: CYAN,
        Name: TEXT,
        Name.Attribute: CYAN,
        Name.Builtin: CYAN,
        Name.Builtin.Pseudo: f"italic {CYAN}",
        Name.Class: f"bold {YELLOW}",
        Name.Constant: ORANGE,
        Name.Decorator: ORANGE,
        Name.Exception: f"bold {RED}",
        Name.Function: BLUE,
        Name.Label: CYAN,
        Name.Namespace: YELLOW,
        Name.Tag: BLUE,
        Name.Variable: TEXT,
        Name.Variable.Global: YELLOW,
        Number: ORANGE,
        Operator: CYAN,
        Operator.Word: f"bold {MAGENTA}",
        String: GREEN,
        String.Doc: f"italic {GREEN}",
        String.Escape: ORANGE,
        String.Interpol: f"bold {ORANGE}",
        Generic.Deleted: RED,
        Generic.Emph: f"italic {TEXT}",
        Generic.Error: RED,
        Generic.Heading: f"bold {BLUE}",
        Generic.Inserted: GREEN,
        Generic.Prompt: DIM,
        Generic.Strong: f"bold {GOLD}",
        Generic.Subheading: f"bold {CYAN}",
        PygmentsError: f"bold {RED}",
    }


INK_CODE_THEME = PygmentsSyntaxTheme(InkCodeStyle)


class _InkHeading(Heading):
    """Left-align every heading, like the TUI preview."""

    LEVEL_ALIGN: ClassVar[dict[str, str]] = {
        level: "left" for level in Heading.LEVEL_ALIGN
    }


class _InkTableElement(TableElement):
    """A Markdown table in Ink's card, keeping the source's column alignment."""

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        table = Table(
            box=box.ROUNDED,
            border_style=BORDER,
            style=f"on {PANEL}",
            pad_edge=True,
            show_edge=True,
            collapse_padding=True,
            header_style=f"bold {CYAN} on #1c2537",
            row_styles=["", f"on {PANEL_DEEP}"],
        )

        if self.header is not None and self.header.row is not None:
            for column in self.header.row.cells:
                heading = column.content.copy()
                heading.stylize(f"bold {CYAN}")
                justify = (
                    column.justify
                    if column.justify in ("left", "center", "right")
                    else None
                )
                if justify is not None:
                    heading.justify = justify
                table.add_column(heading, justify=justify)

        if self.body is not None:
            for row in self.body.rows:
                table.add_row(*[element.content for element in row.cells])

        yield table


class InkMarkdown(Markdown):
    """Rich Markdown with Ink's heading alignment and table card."""

    elements: ClassVar[dict[str, type]] = {
        **Markdown.elements,
        "heading_open": _InkHeading,
        "table_open": _InkTableElement,
    }


console = Console(theme=INK_THEME)
error_console = Console(stderr=True, theme=INK_THEME)

_LOG_TIME = Style(color=DIM)
_LOG_SEPARATOR = Style(color=FAINT)
_LOG_TEXT = Style(color=TEXT)


def style_typer_help() -> None:
    """Make Typer's Rich help and error panels use the Ink palette."""
    from typer import rich_utils as ru

    ru.OPTIONS_PANEL_TITLE = f"[bold {DIM}]OPTIONS[/]"
    ru.ARGUMENTS_PANEL_TITLE = f"[bold {DIM}]ARGUMENTS[/]"
    ru.COMMANDS_PANEL_TITLE = f"[bold {DIM}]COMMANDS[/]"
    ru.ERRORS_PANEL_TITLE = f"[bold {RED}]ERROR[/]"

    ru.STYLE_OPTION = f"bold {BLUE}"
    ru.STYLE_SWITCH = f"bold {GREEN}"
    ru.STYLE_NEGATIVE_OPTION = f"bold {MAGENTA}"
    ru.STYLE_NEGATIVE_SWITCH = f"bold {RED}"
    ru.STYLE_TYPES = DIM
    ru.STYLE_TYPES_SEPARATOR = FAINT
    ru.STYLE_USAGE = DIM
    ru.STYLE_USAGE_COMMAND = TEXT
    ru.STYLE_DEPRECATED = RED
    ru.STYLE_DEPRECATED_COMMAND = DIM
    ru.STYLE_HELPTEXT_FIRST_LINE = TEXT
    ru.STYLE_HELPTEXT = DIM
    ru.STYLE_OPTION_HELP = TEXT
    ru.STYLE_OPTION_DEFAULT = DIM
    ru.STYLE_OPTION_ENVVAR = DIM
    ru.STYLE_REQUIRED_SHORT = RED
    ru.STYLE_REQUIRED_LONG = f"dim {RED}"
    ru.STYLE_OPTIONS_PANEL_BORDER = BORDER
    ru.STYLE_COMMANDS_PANEL_BORDER = BORDER
    ru.STYLE_COMMANDS_TABLE_FIRST_COLUMN = f"bold {BLUE}"
    ru.STYLE_ERRORS_PANEL_BORDER = RED
    ru.STYLE_ERRORS_SUGGESTION = DIM
    ru.STYLE_ABORTED = RED
    ru.RICH_HELP = (
        f"Try [{CYAN}]'{{command_path}} {{help_option}}'[/] for help."
    )


def _card_title(glyph: str, label: str) -> Text:
    return Text.assemble((f"{glyph} ", FAINT), (label, f"bold {DIM}"))


def display_note_content(filename: str, content: str) -> None:
    """Display a note's content in the same quiet card as the TUI preview."""
    title = Text.assemble(("▸ ", FAINT), (filename, f"bold {TEXT}"))
    console.print(
        Panel(
            InkMarkdown(
                strip_soul_markup(content),
                code_theme=INK_CODE_THEME,
            ),
            title=title,
            title_align="left",
            box=box.ROUNDED,
            border_style=BORDER,
            style=f"on {PANEL}",
            padding=(1, 2),
            expand=False,
        )
    )


def display_error(message: str) -> None:
    error_console.print(
        Text.assemble(
            ("✗ ", f"bold {RED}"),
            (message, TEXT),
        )
    )


def display_success(message: str) -> None:
    console.print(
        Text.assemble(
            ("✓ ", f"bold {GREEN}"),
            (message, TEXT),
        )
    )


def display_notes_list(notes: list[Path]) -> None:
    """Display notes as a quiet card, matching the TUI sidebar."""
    if not notes:
        console.print(
            Panel(
                Text("No notes found.", style=DIM),
                title=_card_title("▤", "NOTES"),
                title_align="left",
                box=box.ROUNDED,
                border_style=BORDER,
                style=f"on {PANEL}",
                padding=(0, 2),
                expand=False,
            )
        )
        return

    rows = Table(
        box=None,
        show_header=False,
        show_edge=False,
        padding=(0, 2),
        pad_edge=False,
    )
    rows.add_column(
        min_width=max(len(f"▸ {note.stem}") for note in notes),
        no_wrap=True,
    )
    rows.add_column(no_wrap=True, overflow="ellipsis")

    for note in notes:
        rows.add_row(
            Text.assemble(("▸ ", FAINT), (note.stem, f"bold {TEXT}")),
            Text(display_path(note), style=DIM),
        )

    console.print(
        Panel(
            rows,
            title=_card_title("▤", "NOTES"),
            title_align="left",
            box=box.ROUNDED,
            border_style=BORDER,
            style=f"on {PANEL}",
            padding=(0, 1),
            expand=False,
        )
    )


def _paint(text: str, style: Style) -> str:
    if not console.is_terminal or console.color_system is None:
        return text
    return style.render(text, color_system=console.color_system)


def display_lines(lines: list[str], empty_message: str | None) -> None:
    """Print each line literally, styled like TUI metadata, controls escaped."""
    if not lines:
        if empty_message:
            console.print(Text(empty_message, style=DIM))
        return

    for line in lines:
        safe = safe_terminal_text(line)
        when, separator, content = safe.partition(" | ")
        if separator:
            sys.stdout.write(
                _paint(when, _LOG_TIME)
                + _paint(separator, _LOG_SEPARATOR)
                + _paint(content, _LOG_TEXT)
                + "\n"
            )
        else:
            sys.stdout.write(_paint(safe, _LOG_TEXT) + "\n")
