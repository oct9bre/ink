from ...core.render import display_notes_list
from pathlib import Path
from ...core.models import Note

def list_all(notes: list[Path]):
    return display_notes_list(notes)
