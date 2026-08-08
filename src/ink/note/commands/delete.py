from ...core.storage import Storage
from ...core.config import Config
from ...core.models import Note
from ...core.render import display_success,display_error


def delete_file(name:str):
    """Delete a note."""
    note = Note(name)

    config = Config(note.space)
    
    storage = Storage(note.slug,config.pathdir)

    if storage.file_exist():  # now you can delete only if the file exist 
        storage.filepath.unlink()
        display_success(f"Deleted note: {name}") # this will be verbal option in the future
    else:
        display_error(f"There is not such note with the name : {name}")

