#%%
from commands.new import new
import typer

# Initialize the main Typer application instance
app = typer.Typer(
    name="ink",
    help="Ink CLI: A modern note-taking and management utility.",
    add_completion=True,  # Automatically enables TAB-completion in Bash/Zsh
)

@app.command()
def new(name:str):
    new(name)

