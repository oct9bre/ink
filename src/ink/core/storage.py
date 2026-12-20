"""Filesystem operations for a single file inside a directory.

``Storage`` knows nothing about notes, logs, or ``~/.ink``. It receives a
directory and a filename and does exactly what it is told. Callers decide what
a missing file or a failed creation means.
"""

from __future__ import annotations

import os
import stat
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


def atomic_write(
    path: Path,
    writer: Callable[[Path], None],
    *,
    suffix: str = ".tmp",
) -> None:
    """Write ``path`` through a sibling temp file, then replace it.

    ``writer`` receives the temporary path. If it fails (or the process is
    interrupted before the rename), the previous file is left untouched and
    the temporary file is removed.
    """
    descriptor, temp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=suffix,
    )
    os.close(descriptor)
    temp_path = Path(temp_name)
    try:
        writer(temp_path)
        try:
            mode = stat.S_IMODE(path.stat().st_mode)
        except FileNotFoundError:
            mode = None
        if mode is not None:
            os.chmod(temp_path, mode)
        os.replace(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, content: str) -> None:
    """Write UTF-8 text atomically, keeping the previous file on failure."""

    def write(temp_path: Path) -> None:
        with temp_path.open("w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())

    atomic_write(path, write)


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
        atomic_write_text(self.filepath, content)

    def append_line(self, line: str) -> None:
        """Append one line, adding the newline the caller should not have to."""
        with self.filepath.open("a", encoding="utf-8") as handle:
            handle.write(line if line.endswith("\n") else f"{line}\n")

    def delete(self) -> None:
        self.filepath.unlink()
