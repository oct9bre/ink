import re
from datetime import datetime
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


def log_parser(content:str,date:datetime):
    return f"{date} | {content}"
