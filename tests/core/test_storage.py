from __future__ import annotations

import os
from pathlib import Path

import pytest

from ink.core.storage import Storage, atomic_write


def make_storage(tmp_path: Path) -> Storage:
    return Storage("note.md", tmp_path / "notes")


def test_create_dir_is_idempotent(tmp_path: Path) -> None:
    storage = make_storage(tmp_path)

    storage.create_dir()
    storage.create_dir()

    assert storage.dir_exists()


def test_create_file_reports_whether_it_created_anything(tmp_path: Path) -> None:
    storage = make_storage(tmp_path)
    storage.create_dir()

    assert storage.create_file() is True
    assert storage.create_file() is False
    assert storage.file_exists()


def test_read_write_round_trip(tmp_path: Path) -> None:
    storage = make_storage(tmp_path)
    storage.create_dir()

    storage.write_text("first\n")

    assert storage.read_text() == "first\n"


def test_append_line_adds_one_newline(tmp_path: Path) -> None:
    storage = make_storage(tmp_path)
    storage.create_dir()
    storage.create_file()

    storage.append_line("one")
    storage.append_line("two\n")

    assert storage.read_text() == "one\ntwo\n"


def test_delete_removes_the_file(tmp_path: Path) -> None:
    storage = make_storage(tmp_path)
    storage.create_dir()
    storage.create_file()

    storage.delete()

    assert not storage.file_exists()


def test_write_text_keeps_the_previous_file_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    path = work / "note.md"
    path.write_text("first\n", encoding="utf-8")
    storage = Storage("note.md", work)

    def fail_replace(_source: Path, _target: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        storage.write_text("second\n")

    assert path.read_text(encoding="utf-8") == "first\n"
    assert [entry.name for entry in work.iterdir()] == ["note.md"]


def test_atomic_write_cleans_up_after_an_interrupted_write(
    tmp_path: Path,
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    path = work / "note.md"
    path.write_text("first\n", encoding="utf-8")

    def interrupt(temp_path: Path) -> None:
        temp_path.write_text("partial", encoding="utf-8")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        atomic_write(path, interrupt)

    assert path.read_text(encoding="utf-8") == "first\n"
    assert [entry.name for entry in work.iterdir()] == ["note.md"]
