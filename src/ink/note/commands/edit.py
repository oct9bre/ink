import os
from ...core.models import Note
import subprocess

def edit_file(title: str):
    note = Note(title)
    
    # Get the user's preferred editor (nvim, vim, nano, vscode)
    editor = os.environ.get("EDITOR", "nvim")
    
    subprocess.run([editor, note.storage.file_path])