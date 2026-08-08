from pathlib import Path
from dataclasses import dataclass,field
@dataclass
class Storage:  
    filename:str
    dirpath:Path 
    filepath:Path = field(init=False)

   
    def __post_init__(self):
        self.filepath = self.__get_filepath()
        

    def __get_filepath(self) -> Path:
        """Get the full file path."""
        directory = self.dirpath
        return directory / self.filename # this give us ~/.ink/notes/exemple.md

    def create_dir(self) -> None: # i need to fix this bool it check for nothing? i think it should rise an error if file doenst exist
        """Create a directory."""
        directory = self.dirpath
        directory.mkdir(parents=True, exist_ok=True)
    
    def create_file(self) -> None:
        """Create a file."""
        file = self.filepath
        file.touch() 

    def dir_exist(self) -> bool:
        directory = self.dirpath
        if not directory.exists():
            return False
        return True     

    def file_exist(self) -> bool:
        file = self.filepath
        if not file.exists():
            return False
        return True





        

