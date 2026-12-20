"""Terminal presentation. Commands decide *what* to say; this module says it."""

from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .utils import safe_terminal_text

console = Console()
error_console = Console(stderr=True)


def display_note_content(filename: str, content: str) -> None:
    """Display a note's content beautifully."""
    md = Markdown(content)
    console.print(Panel(md, title=f"📖 {filename}", border_style="cyan", expand=False))


def display_error(message: str) -> None:
    error_console.print(
        Text.assemble(("Error:", "red bold"), (" ", ""), (message, ""))
    )


def display_success(message: str) -> None:
    console.print(Text.assemble(("✓", "green bold"), (" ", ""), (message, "")))


def display_notes_list(notes: list[Path]) -> None:
    """Display a list of notes in a table."""
    if not notes:
        console.print(Text("No notes found.", style="yellow"))
        return

    table = Table(title="📝 Your Notes", border_style="blue")
    table.add_column("Filename", style="cyan")
    table.add_column("Path", style="dim")

    for note in notes:
        table.add_row(Text(note.stem), Text(str(note)))

    console.print(table)


def display_lines(lines: list[str], empty_message: str) -> None:
    """Print each line literally, with terminal controls made visible."""
    if not lines:
        console.print(Text(empty_message, style="yellow"))
        return
    for line in lines:
        sys.stdout.write(f"{safe_terminal_text(line)}\n")
