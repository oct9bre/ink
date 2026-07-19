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
    from .note.commands.new import create_note
    create_note(name)

@note_app.command()  
def edit(title: str = typer.Argument(..., help="Note name to edit a note")):
    """Open a note in your default terminal editor."""
    from .note.commands.edit import edit_file
    edit_file(title)

@note_app.command()
def read(title: str = typer.Argument(..., help="Note name to read a note")):
    """Read and display a note in the terminal."""
    from .note.commands.read import read_file
    read_file(title)

@note_app.command()
def glow(title: str = typer.Argument(..., help="Note name to veiw a note")):
    """Read and display a note in the terminal using Glow."""
    from .note.commands.glow import glow_file
    glow_file(title)

@note_app.command()
def select():   
    """Interactive fuzzy selection of notes (requires fzf)."""
    from .note.commands.select import fuzzy_select
    fuzzy_select()


@note_app.command()
def list():
    """List all your notes in a beautiful table."""
    pass    

@app.command()
def tui():
    """Launch the beautiful interactive TUI."""
    from src.ink.tui.tui import InkTUI 
    app = InkTUI()
    app.run()