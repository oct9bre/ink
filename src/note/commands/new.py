from ..storage import create_file
from ..editor import edit_file
from ..utils import generate_filename,slugify


def ask_title(title: str) -> str:
    return title.strip() 


def create_note(name:str):
    
    title = ask_title(title=name)

    title = slugify(title)

    filename = generate_filename(title)

    # This will now create ~/.ink/notes/
    path = create_file(filename)

    edit_file(path)




    