import pytest
from pathlib import Path
from  src.ink.core.config import Config

class TestConfig:
    def test_config_attr(self):
        config = Config("notes")
        assert config.dir_name == "notes"
        assert config.base_dir == Path.home() /".ink"
        assert config.path_dir == Path.home() /".ink/notes"
    def test_logs_directory(self):
        config = Config("logs")
        assert config.path_dir == Path.home() / ".ink" / "logs"