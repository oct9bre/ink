from ...core.models import Note
from ...core.render import display_success,display_error


def delete_file(name:str):
    """Delete a note."""
    note = Note(name)
    deleted = note.delete()
    if deleted:
        display_success(f"Deleted note: {name}")
    else:
        display_error(f"There is not such note with the name : {name}")

