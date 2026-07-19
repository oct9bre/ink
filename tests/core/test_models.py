import pytest
from core.models import Note


note = Note("Testing Not")

class TestNoteAttr:
    def test_attr(self):
        note_name = note.title
        note_slug = note.slug
        note_storage = note.storage
        assert note_name == "Testing Not"
        assert note_slug == "testing-not"
        assert note_storage == ""

