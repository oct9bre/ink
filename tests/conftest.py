# tests/conftest.py
import pytest
from pathlib import Path


@pytest.fixture
def tmp_ink_dir(tmp_path: Path) -> Path:
    """Create a temporary ink workspace with the expected folder structure."""
    folders = ["journal", "learn", "lecture", "notes", "selected"]
    for folder in folders:
        (tmp_path / folder).mkdir()
    return tmp_path


@pytest.fixture
def sample_note(tmp_ink_dir: Path):
    """Create a sample note file for read/edit tests."""
    note_path = tmp_ink_dir / "journal" / "2026-07-19-test-note.md"
    note_path.write_text(
        "---\n"
        "title: Test Note\n"
        "category: journal\n"
        "tags: [test, pytest]\n"
        "date: 2026-07-19\n"
        "---\n\n"
        "# Test Note\n\n"
        "This is a test note body.\n"
    )
    return note_path


@pytest.fixture
def multiple_notes(tmp_ink_dir: Path) -> Path:
    """Create several notes across categories for list/select tests."""
    notes = {
        "journal/2026-07-17-day01.md": "---\ntitle: Day 01\ncategory: journal\n---\n\nFirst day.",
        "journal/2026-07-18-day02.md": "---\ntitle: Day 02\ncategory: journal\n---\n\nSecond day.",
        "learn/2026-07-19-python.md": "---\ntitle: Python\ncategory: learn\ntags: [python]\n---\n\nLearning.",
    }
    paths = []
    for rel_path, content in notes.items():
        full_path = tmp_ink_dir / rel_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content)
        paths.append(full_path)
    return paths