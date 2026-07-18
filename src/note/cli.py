#%%
from .commands.new import create_note
from .render import render_note
import typer

# Initialize the main Typer application instance
app = typer.Typer(
    name="ink",
    help="Ink CLI: A modern note-taking and management utility.",
    add_completion=True,  # Automatically enables TAB-completion in Bash/Zsh
)

@app.command()  
def new(name:str):
    """Create a new note."""
    create_note(name)


@app.command()
def read(filename: str):
    """Read a note beautifully in the terminal."""
    render_note(filename)

