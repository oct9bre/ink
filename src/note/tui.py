from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, DataTable, Static
from textual.containers import Horizontal, Vertical
from pathlib import Path

# Import from your existing architecture!
from .storage import list_all_notes
from .config import NOTES_DIR

class InkTUI(App):
    """The main Textual App for Ink."""
    
    # CSS to make it look like a pro TUI
    CSS = """
    Screen {
        background: $surface;
    }
    
    #sidebar {
        width: 30%;
        height: 1fr;
        border: solid $primary;
        padding: 1;
    }
    
    #preview {
        width: 1fr;
        height: 1fr;
        border: solid $secondary;
        padding: 1;
        margin-left: 1;
    }
    
    DataTable {
        height: 1fr;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            # Left side: List of notes
            with Vertical(id="sidebar"):
                yield Static("📝 YOUR NOTES", classes="title")
                yield DataTable(id="notes_table")
            
            # Right side: Preview (We will fill this in Step 2)
            with Vertical(id="preview"):
                yield Static("👁️ PREVIEW", classes="title")
                yield Static("Select a note to view...", id="preview_content")
        yield Footer()

    def on_mount(self) -> None:
        """Called when the app starts. Let's load the notes."""
        table = self.query_one("#notes_table", DataTable)
        
        # Add columns
        table.add_columns("Filename", "Status")
        
        # Load notes using your existing storage logic!
        notes = list_all_notes()
        
        if not notes:
            table.add_row("No notes yet...", "Create one with 'ink note new'")
        else:
            for note_path in notes:
                # note_path.stem gives the filename without .md
                table.add_row(note_path.stem, "Ready")

# This allows us to run it directly if we want
if __name__ == "__main__":
    app = InkTUI()
    app.run()