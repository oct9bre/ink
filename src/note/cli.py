from .render import display_notes_list
from .commands.new import create_note
from .commands.read import read_file
from .commands.glow import glow_file
from .commands.edit import edit_file
from .commands.select import fuzzy_select
from .models import Note
from .tui import InkTUI # Add this import at the top
import typer


# Initialize the main Typer application instance 
app = typer.Typer(
    name="ink",
    help="Ink CLI: A modern note-taking and management utility.",
    add_completion=True,  # Automatically enables TAB-completion in Bash/Zsh
)

# Sub-App for Notes (The nmcli style!)
note_app = typer.Typer(help="Manage your notes.")
app.add_typer(note_app, name="note")

# --- Note Commands ---

@note_app.command()  
def new(name: str = typer.Argument(..., help="Note name to create a note")):
    """Create a new note and open it in your editor."""    
    create_note(name)

@note_app.command()  
def edit(title: str = typer.Argument(..., help="Note name to edit a note")):
    """Open a note in your default terminal editor."""
    edit_file(title)

@note_app.command()
def read(title: str = typer.Argument(..., help="Note name to read a note")):
    """Read and display a note in the terminal."""
    read_file(title)

@note_app.command()
def glow(title: str = typer.Argument(..., help="Note name to veiw a note")):
    """Read and display a note in the terminal using Glow."""
    glow_file(title)

@note_app.command()
def select():
    """Interactive fuzzy selection of notes (requires fzf)."""
    fuzzy_select()


@note_app.command()
def list():
    """List all your notes in a beautiful table."""
    notes = Note.list()
    display_notes_list(notes)

@app.command()
def tui():
    """Launch the beautiful interactive TUI."""
    app = InkTUI()
    app.run()