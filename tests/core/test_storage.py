import pytest
from src.ink.core.storage import Storage
from src.ink.core.config import Config
from pathlib import Path

def test_create_note_creates_file():
    config = Config(
        namespace="notes")

    storage = Storage(
        filename="meeting.md",
        dirpath=config.pathdir,
    )

    storage.create_dir()
    created = storage.create_file()

    assert storage.filepath.exists()






