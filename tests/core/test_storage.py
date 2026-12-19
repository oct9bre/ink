from __future__ import annotations

from pathlib import Path

from ink.core.storage import Storage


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
