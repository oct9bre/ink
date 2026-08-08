import typer

# Initialize the main Typer application instance 
app = typer.Typer(
    name="ink",
    help="Ink CLI: A modern note-taking and management utility.",
    add_completion=True,  # Automatically enables TAB-completion in Bash/Zsh
)

# Sub-App for Notes (The nmcli style!)
note_app = typer.Typer(help="Fast note management for the terminal.")
app.add_typer(note_app, name="note")

# Sub-App for Logs (The nmcli style!)
log_app = typer.Typer(help="Quick log from your terminal.")
app.add_typer(log_app, name="log")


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
def delete(title: str = typer.Argument(..., help="Note name to delete a note")):
    """Delete a note."""
    from .note.commands.delete import delete_file
    delete_file(title)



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
    from .note.commands.list import list_all
    list_all()

# --- App Commands ---


@app.command()
def tui():
    """Launch the beautiful interactive TUI."""
    from ink.tui.app import InkTUI 
    app = InkTUI()
    app.run()




# --- log Commands ---

@log_app.command()
def log(content: str = typer.Argument(..., help="Take a quick note.")):
    """Quick note."""
    from ink.log.commands.log import get_logging
    get_logging(content)

@log_app.command()
def today():
    from ink.log.commands.today import show_output
    show_output()

@log_app.command()
def list():
    pass

@log_app.command()
def search():
    pass


