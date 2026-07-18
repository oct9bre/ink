from pathlib import Path

def create_file(filename: str = "") -> Path:
    # 1. Resolve the absolute path for the file
    # NOTES_DIR = Path("notes")
    NOTES_DIR = Path(__file__).resolve().parent.parent.parent / "notes"
    NOTES_DIR.mkdir(exist_ok=True)
    file_path = NOTES_DIR / filename
    # 2. Create an empty file if it doesn't already exist
    if not file_path.exists():
        file_path.touch()
        print(f"📝 Created a new file at: {file_path}")
    else:
        print(f"📂 File already exists. Opening for edits: {file_path}")
    return file_path

#%%
import os
print(os.getcwd())

from pathlib import Path
NOTES_DIR = Path(__file__).resolve().parent.parent.parent / "notes"

