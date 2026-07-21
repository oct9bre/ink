import pytest
from src.ink.core.storage import Storage
from pathlib import Path
from unittest.mock import patch



class TestStorage:
    storage = Storage("notes","mock-file")
    def test_storage_attr(self):
        assert self.storage.dir_name == "notes"
        assert self.storage.dir_path == Path.home() /".ink/notes"
        assert self.storage.file_path == Path.home()/".ink/notes/mock-file.md"
        assert self.storage.extension == ".md"

    @patch("self.storage.create_dir()")
    def test_storage_functions(self,mock_path_mkdir):
        self.storage.create_dir()
        mock_path_mkdir.assert_called_once_with(parents=True, exist_ok=True)




