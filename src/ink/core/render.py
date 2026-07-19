from pathlib import Path
from dataclasses import dataclass

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

console = Console()

def glow_note_content(filename:str):
    """Display a note's content beautifully using Glow."""
    pass



def display_note_content(filename: str, content: str):
    """Display a note's content beautifully."""
    md = Markdown(content)
    console.print(Panel(md, title=f"📖 {filename}", border_style="cyan", expand=False))

def display_error(message: str):
    """Display an error message."""
    console.print(f"[red bold]Error:[/red bold] {message}")

def display_success(message: str):
    """Display a success message."""
    console.print(f"[green bold]✓[/green bold] {message}")

def display_notes_list(notes: list[Path]):
    """Display a list of all notes in a beautiful table."""
    if not notes:
        console.print("[yellow]No notes found.[/yellow]")
        return
    
    table = Table(title="📝 Your Notes", border_style="blue")
    table.add_column("Filename", style="cyan")
    table.add_column("Path", style="dim")
    
    for note in sorted(notes):
        table.add_row(note.stem, str(note))
    
    console.print(table)


@dataclass
class Display:

    def content(self):
        pass

    def success(self):
        pass
    
    def error(self):
        pass
