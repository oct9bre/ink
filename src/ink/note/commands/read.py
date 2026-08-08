from ...core.render import display_note_content, display_error
from ...core.models import Note
from ...core.storage import Storage
from ...core.config import Config
import typer

# ink read note-1
def read_file(title:str):
    
    """Read and display a note in the terminal."""
    note = Note(title)

    config = Config(note.space)
    
    storage = Storage(note.slug,config.pathdir)

    try:
        # 1. Ask the core layer for the data
        content = storage.filepath.read_text(encoding="utf-8")
        # 2. Pass the data to the UI renderer
        display_note_content(storage.filepath.name, content)
        
    except FileNotFoundError:
        # 3. Gracefully handle expected core layer failures
        display_error(f"Note '{title}' not found.")
        # 4. Exit with a non-zero code to communicate failure to the Unix shell
        raise typer.Exit(code=1)
