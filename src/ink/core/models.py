from pathlib import Path
from dataclasses import dataclass,field
from datetime import datetime
from .utils import slugify
from .storage import Storage

@dataclass
class Note:
    title:str
    slug: str = field(init=False)
    storage:Storage = field(init=False)
 
    def __post_init__(self):
        self.slug = slugify(self.title)
        # self.path = get_note_path(self.slug)
        self.storage = Storage("notes",self.slug)

    def create(self):
        """
        Creates the note file on disk.
        Returns True if a new file was created, False if it already existed.
        """
        return self.storage.create_file()
        
    def read(self):
        """
        Reads the note content.
        Raises FileNotFoundError if the note does not exist on disk.
        """
        return self.storage.read_content()

    def glow(self):
        """
        Reads the note content using Glow.
        """
        return 

    @property
    def exist(self):
        return self.storage.exists

    # @staticmethod
    # def list():
    #     """Returns a list of paths for all existing notes."""
    #     from core.config import Config
    #     config = Config("note")
    #     notes_directory_path = config.dir_name
    #     notes = [note for note in notes_directory_path]
    #     return notes



@dataclass
class Log:
    content:str
    created_at: datetime = field(default_factory=datetime.now)
    path: Path = field(init=False)
