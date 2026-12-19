"""Filesystem operations for a single file inside a directory.

``Storage`` knows nothing about notes, logs, or ``~/.ink``. It receives a
directory and a filename and does exactly what it is told. Callers decide what
a missing file or a failed creation means.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Storage:
    filename: str
    dirpath: Path
    filepath: Path = field(init=False)

    def __post_init__(self) -> None:
        self.filepath = self.dirpath / self.filename

    def create_dir(self) -> None:
        """Create the parent directory if it does not exist."""
        self.dirpath.mkdir(parents=True, exist_ok=True)

    def create_file(self) -> bool:
        """Create the file if missing.

        Returns ``True`` only when this call actually created it, so callers can
        tell a new record from an existing one.
        """
        if self.filepath.exists():
            return False
        self.filepath.touch()
        return True

    def dir_exists(self) -> bool:
        return self.dirpath.exists()

    def file_exists(self) -> bool:
        return self.filepath.exists()

    def read_text(self) -> str:
        """Read the file, letting ``FileNotFoundError`` reach the caller."""
        return self.filepath.read_text(encoding="utf-8")

    def write_text(self, content: str) -> None:
        self.filepath.write_text(content, encoding="utf-8")

    def append_line(self, line: str) -> None:
        """Append one line, adding the newline the caller should not have to."""
        with self.filepath.open("a", encoding="utf-8") as handle:
            handle.write(line if line.endswith("\n") else f"{line}\n")

    def delete(self) -> None:
        self.filepath.unlink()
