from ...core.render import display_success
from ...core.editor import edit_file
from ...core.storage import Storage
from ...core.config import Config
from ...core.models import Note

def create_note(name:str):
    """Create a new note and open it in your editor."""    
    note = Note(name)

    config = Config(note.space)
    
    storage = Storage(note.slug,config.pathdir)

    # 1. Ask the core layer to execute the logic
    storage.create_dir()

    created = storage.create_file()
    
    # 2. CLI layer decides what to print based on the boolean return value
    if created:
        display_success(f"Created new note: {storage.filepath.name}")
    else:
        display_success(f"Note already exists: {storage.filepath.name}")
    
    # 3. CLI layer triggers the external editor process
    edit_file(storage.filepath)