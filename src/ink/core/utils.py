import re
from datetime import datetime
from pathlib import Path

def slugify(text:str):
    # Convert to lowercase and change spaces/underscores to hyphens
    text = text.lower().strip()
    # Remove all characters that aren't alphanumeric, spaces, or hyphens
    text = re.sub(r'[^a-z0-9\s-]', '', text)
    # Replace multiple spaces or hyphens with a single hyphen
    text = re.sub(r'[\s-]+', '-', text)
    return text


def generate_filename(title:str):
    return f'{title}.md'


def log_parser(content:str,date:datetime) -> str:
    return f"{date} | {content}"

def log_finder(id:str):
    pass 


def write_file(content:str,filepath:Path):
    with open(filepath,"a",encoding="utf-8") as file:
        file.write(f'{content}\n') 

def read_file(filepath:Path):
    with open(filepath,"r", encoding="utf-8") as file:
        content = file.read()
        print(content)

