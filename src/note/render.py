from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from .config import NOTES_DIR


console = Console()

def render_note(filename: str):
    """Reads a markdown file and renders it beautifully in the terminal."""
    file_path = NOTES_DIR / filename
    
    if not file_path.exists():
        console.print(f"[red bold]Error:[/red bold] Note '{filename}' not found.")
        return
    
    # Read the content
    content = file_path.read_text(encoding="utf-8")
    
    # Convert to Rich Markdown
    md = Markdown(content)
    
    # Display it in a beautiful panel
    console.print(Panel(md, title=f"📖 {filename}", border_style="cyan", expand=False))