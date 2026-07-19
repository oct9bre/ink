from ...core.render import display_notes_list
from pathlib import Path

def list_all(notes: list[Path]):
    return display_notes_list(notes)
