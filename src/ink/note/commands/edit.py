import os
from ...core.models import Note
from ...core.config import Config
from ...core.storage import Storage
from ...core.render import display_error

import subprocess

def edit_file(name: str):
    note = Note(name)

    config = Config(note.space)
    
    storage = Storage(note.slug,config.pathdir)
    
    # Get the user's preferred editor (nvim, vim, nano, vscode)
    editor = os.environ.get("EDITOR", "nvim")
    if storage.file_exist(): # now you can't edit only if the file exist 
        subprocess.run([editor,storage.filepath])
    else :
        display_error(f"{name} does not exist!")

