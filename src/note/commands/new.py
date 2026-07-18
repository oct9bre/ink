from ..render import display_success
from ..editor import edit_file
from ..models import Note

def create_note(name:str):
    """Create a new note and open it in your editor."""    
    note = Note(name)

    # 1. Ask the core layer to execute the logic
    created = note.create()
    # 2. CLI layer decides what to print based on the boolean return value
    if created:
        display_success(f"Created new note: {note.path.name}")
    else:
        display_success(f"Note already exists: {note.path.name}")
    
    # 3. CLI layer triggers the external editor process
    edit_file(note.path)