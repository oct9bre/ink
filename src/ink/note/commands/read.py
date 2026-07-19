from ...core.render import display_note_content, display_error
from ...core.models import Note
import typer

# ink read note-1
def read_file(title:str):
    
    """Read and display a note in the terminal."""
    note = Note(title)

    try:
        # 1. Ask the core layer for the data
        content = note.read()
        if content is None:
            raise ValueError
        # 2. Pass the data to the UI renderer
        display_note_content(note.storage.file_path.name, content)
        
    except FileNotFoundError:
        # 3. Gracefully handle expected core layer failures
        display_error(f"Note '{title}' not found.")
        # 4. Exit with a non-zero code to communicate failure to the Unix shell
        raise typer.Exit(code=1)
