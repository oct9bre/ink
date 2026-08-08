from ...core.render import display_notes_list
from ...core.config import Config

def list_all() -> None:
    """Get all files in that directory."""

    config = Config("notes")
    
    directory = config.pathdir
    if not directory.exists():
        return None
    
    notes =  list(directory.glob(f"*md"))
    return display_notes_list(notes)
