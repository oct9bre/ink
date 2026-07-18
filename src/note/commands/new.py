from storage import create_file
from editor import edit_file
from utils import generate_filename,slugify


def ask_title(title: str) -> str:
    return title.strip() 


def new(name:str):
    
    title = ask_title(title=name)

    title = slugify(title)

    filename = generate_filename(title)

    path = create_file(filename)

    edit_file(path)




    