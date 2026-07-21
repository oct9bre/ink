from pathlib import Path
from dataclasses import dataclass,field
from .config import Config

# def list_all_notes() -> list[Path]:
#     """Get all note files in the notes directory."""
#     if not NOTES_DIR.exists():
#         return [l]
    
#     return list(NOTES_DIR.glob("*.md"))

@dataclass
class Storage:  
    dir_name:str
    file_name:str
    file_path:Path = field(init=False)
    dir_path:Path = field(init=False)
    extension = ".md"   

   
    def __post_init__(self):
        self.dir_path = self.get_dir_path()
        self.file_path = self.get_file_path()
        

    @property
    def exists(self):
        path = self.file_path
        if not path.exists():
            raise FileNotFoundError(f"Note not found: {path}") 
        return True

    def get_dir_path(self) -> Path:
        """Get the full dir path."""
        config = Config(self.dir_name)
        return config.path_dir

    def get_file_path(self) -> Path:
        """Get the full file path."""
        file = self.dir_path
        return file / f"{self.file_name}{self.extension}"

    def create_dir(self) -> None:
        """Create a dir."""
        directory = self.dir_path
        return directory.mkdir(parents=True, exist_ok=True)
    
    def create_file(self) -> bool:
        if self.file_path.exists():
            return False

        self.get_file_path().touch()
        return True

    def delete_dir(self) -> None:
        pass

    def delete_file(self) -> bool:
        if not self.exists:
            return False
        self.file_path.unlink()
        return True


    def read_content(self) -> (str|None):
        """Read the content of a note file."""
        
        if self.exists:
            return self.file_path.read_text(encoding="utf-8")


    def list_all(self) -> list[Path]:
        """Get all files in that directory."""
        directory = self.get_dir_path()
        if not directory.exists():
            return []
    
        return list(directory.glob(f"*{self.extension}"))

        

