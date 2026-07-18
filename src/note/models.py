from pathlib import Path
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from .config import NOTES_DIR
from .utils import slugify 

console = Console()

class Note:
    def __init__(self, title: str):
        self.title = title
        self.slug = slugify(title)
        self.path = NOTES_DIR / f"{self.slug}.md"

    def create(self):
        """Create the note file and open it."""
        NOTES_DIR.mkdir(parents=True, exist_ok=True)
        
        if not self.path.exists():
            self.path.touch()
            console.print(f"✨ Created new note: [bold cyan]{self.path.name}[/bold cyan]")
        else:
            console.print(f"📂 Note already exists: [bold cyan]{self.path.name}[/bold cyan]")
            
        # Call your editor function here
        from .editor import edit_file
        edit_file(self.path)

    def read(self):
        """Read the note beautifully in the terminal."""
        if not self.path.exists():
            console.print(f"[red bold]Error:[/red bold] Note '{self.title}' not found.")
            return
        
        content = self.path.read_text(encoding="utf-8")
        md = Markdown(content)
        console.print(Panel(md, title=f"📖 {self.path.name}", border_style="cyan", expand=False))