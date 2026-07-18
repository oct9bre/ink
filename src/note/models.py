from pathlib import Path
from dataclasses import dataclass,field

from .storage import get_note_path, create_note_file, read_note_content, list_all_notes
from .utils import slugify


@dataclass
class Note:
    title:str
    slug: str = field(init=False)
    path: Path = field(init=False)

    def __post_init__(self):
        self.slug = slugify(self.title)
        self.path = get_note_path(self.slug)

    def create(self):
        """
        Creates the note file on disk.
        Returns True if a new file was created, False if it already existed.
        """
        return create_note_file(self.path)
        
    def read(self):
        """
        Reads the note content.
        Raises FileNotFoundError if the note does not exist on disk.
        """
        return read_note_content(self.path)

    def glow(self):
        """
        Reads the note content using Glow.
        """
        return 

    @staticmethod
    def list():
        """Returns a list of paths for all existing notes."""
        return list_all_notes()