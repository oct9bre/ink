from pathlib import Path
from .config import NOTES_DIR

def get_note_path(slug: str) -> Path:
    """Get the full path for a note."""
    return NOTES_DIR / f"{slug}.md"

def create_note_file(path: Path) -> bool:
    """Create a note file. Returns True if created, False if exists."""
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    
    if path.exists():
        return False
    
    path.touch()
    return True

def read_note_content(path: Path) -> str:
    """Read the content of a note file."""
    if not path.exists():
        raise FileNotFoundError(f"Note not found: {path}")
    
    return path.read_text(encoding="utf-8")

def list_all_notes() -> list[Path]:
    """Get all note files in the notes directory."""
    if not NOTES_DIR.exists():
        return []
    
    return list(NOTES_DIR.glob("*.md"))