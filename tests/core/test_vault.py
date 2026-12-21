"""Opening a directory of Markdown as a vault: scanning and target resolution."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ink.core.vault import (
    AmbiguousVault,
    VaultError,
    find_note,
    find_vault,
    has_notes,
    iter_notes,
    newest_note,
    note_filename,
    note_paths,
    resolve_open_target,
    start_note,
)


def write(path: Path, text: str, mtime: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def test_iter_notes_reads_nested_markdown_sorted_and_skips_dot_dirs(
    tmp_path: Path,
) -> None:
    vault = tmp_path / "Study Vault"
    home = write(vault / "Home.md", "# Home\n")
    watershed = write(vault / "01 Foundations" / "Watershed.md", "rain\n")
    idf = write(vault / "02 Rainfall" / "IDF.md", "curve\n")
    write(vault / ".obsidian" / "workspace.md", "state\n")
    write(vault / ".hidden.md", "hidden\n")
    write(vault / "Home.story", "story\n")

    assert iter_notes(vault) == [watershed, idf, home]
    assert iter_notes(vault, recursive=False) == [home]


def test_iter_notes_missing_or_empty_directory_is_empty(tmp_path: Path) -> None:
    assert iter_notes(tmp_path / "missing") == []
    empty = tmp_path / "empty"
    empty.mkdir()
    assert iter_notes(empty) == []
    assert not has_notes(empty)


def test_has_notes_ignores_dot_directories_and_sidecars(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    write(vault / ".obsidian" / "workspace.md", "state\n")
    write(vault / "note.story", "story\n")
    assert not has_notes(vault)

    write(vault / "Rainfall" / "IDF.md", "curve\n")
    assert has_notes(vault)


def test_note_paths_prefers_the_shallower_duplicate(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    root_home = write(vault / "Home.md", "root\n")
    write(vault / "archive" / "Home.md", "old copy\n")
    write(vault / "a" / "Glossary.md", "a\n")
    write(vault / "b" / "Glossary.md", "b\n")

    paths = note_paths(vault)

    assert paths["Home"] == root_home
    # Equal depth keeps the alphabetical order of iter_notes: a before b.
    assert paths["Glossary"] == vault / "a" / "Glossary.md"


def test_start_note_prefers_a_root_home_note_over_a_newer_one(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    home = write(vault / "Home.md", "index\n", mtime=1_000)
    write(vault / "01 Foundations" / "Watershed.md", "rain\n", mtime=9_000)

    assert start_note(vault) == home


def test_start_note_without_home_is_the_newest_note(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    older = write(vault / "older.md", "old\n", mtime=1_000)
    newer = write(vault / "Rainfall" / "newer.md", "new\n", mtime=2_000)

    assert newest_note([older, newer]) == newer
    assert start_note(vault) == newer
    empty = tmp_path / "empty"
    empty.mkdir()
    assert start_note(empty) is None


def test_find_note_matches_filename_slug_and_stem(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    nested = write(
        vault / "01 Foundations" / "Watershed and the Hydrologic Cycle.md", "rain\n"
    )
    ink_note = write(vault / "first-thought.md", "hello\n")

    assert find_note(vault, "Watershed and the Hydrologic Cycle") == nested
    assert find_note(vault, "watershed and the hydrologic cycle") == nested
    assert find_note(vault, "First Thought") == ink_note
    assert find_note(vault, "Ghost") is None


def test_note_filename_keeps_title_spaces_and_drops_unsafe_characters() -> None:
    assert note_filename("Design Storm") == "Design Storm.md"
    assert note_filename("  A/B: test?  ") == "AB test.md"
    assert note_filename("...") == "Untitled.md"


def test_resolve_directory_opens_as_a_vault_and_starts_at_home(tmp_path: Path) -> None:
    vault = tmp_path / "Study Vault"
    home = write(vault / "Home.md", "index\n")

    opened = resolve_open_target(
        str(vault), home=tmp_path, cwd=tmp_path, notes_dir=tmp_path / ".ink" / "notes"
    )

    assert opened.is_vault
    assert opened.root == vault
    assert opened.note == home


def test_resolve_file_opens_its_folder_at_that_note(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    note = write(vault / "Rainfall" / "IDF.md", "curve\n")

    opened = resolve_open_target(
        str(note), home=tmp_path, cwd=tmp_path, notes_dir=tmp_path / ".ink" / "notes"
    )

    assert opened.root == note.parent
    assert opened.note == note


def test_resolve_bare_name_finds_the_directory_that_holds_notes(
    tmp_path: Path,
) -> None:
    # An empty directory of the same name must not create ambiguity or win.
    write(tmp_path / "Documents" / "Study Vault" / ".keep", "")
    real = tmp_path / "Projects" / "Archive" / "Study Vault"
    write(real / "Home.md", "index\n")

    opened = resolve_open_target(
        "Study Vault",
        home=tmp_path,
        cwd=tmp_path / "elsewhere",
        notes_dir=tmp_path / ".ink" / "notes",
    )

    assert opened.root == real
    assert opened.note == real / "Home.md"


def test_resolve_ambiguous_name_lists_the_candidates(tmp_path: Path) -> None:
    first = tmp_path / "Documents" / "Study"
    second = tmp_path / "Projects" / "Study"
    write(first / "a.md", "a\n")
    write(second / "b.md", "b\n")

    with pytest.raises(AmbiguousVault) as excinfo:
        resolve_open_target(
            "Study",
            home=tmp_path,
            cwd=tmp_path,
            notes_dir=tmp_path / ".ink" / "notes",
        )

    message = str(excinfo.value)
    assert "more than one vault" in message
    assert "Documents/Study" in message
    assert "Projects/Study" in message


def test_resolve_falls_back_to_an_ink_note_title(tmp_path: Path) -> None:
    notes_dir = tmp_path / ".ink" / "notes"
    note = write(notes_dir / "first-thought.md", "hello\n")

    opened = resolve_open_target(
        "First Thought", home=tmp_path, cwd=tmp_path, notes_dir=notes_dir
    )

    assert not opened.is_vault
    assert opened.root is None
    assert opened.note == note


def test_resolve_unknown_name_reports_all_three_kinds(tmp_path: Path) -> None:
    with pytest.raises(VaultError) as excinfo:
        resolve_open_target(
            "Ghost",
            home=tmp_path,
            cwd=tmp_path,
            notes_dir=tmp_path / ".ink" / "notes",
        )

    assert "No note, directory, or vault named 'Ghost'" in str(excinfo.value)


def test_resolve_accepts_a_plain_text_note_without_an_md_suffix(
    tmp_path: Path,
) -> None:
    plain = write(tmp_path / "letter", "# Hello\n\nJust Markdown inside.\n")
    txt = write(tmp_path / "draft.txt", "Some words\n")

    for path in (plain, txt):
        opened = resolve_open_target(
            str(path),
            home=tmp_path,
            cwd=tmp_path,
            notes_dir=tmp_path / ".ink" / "notes",
        )
        assert opened.note == path
        assert opened.root == path.parent


def test_resolve_rejects_a_binary_file(tmp_path: Path) -> None:
    other = tmp_path / "scan.txt"
    other.write_bytes(b"\x00\x01\x02not text\xff")

    with pytest.raises(VaultError) as excinfo:
        resolve_open_target(
            str(other),
            home=tmp_path,
            cwd=tmp_path,
            notes_dir=tmp_path / ".ink" / "notes",
        )

    assert "not a text note" in str(excinfo.value)


def test_resolve_empty_target_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(VaultError):
        resolve_open_target(
            "  ", home=tmp_path, cwd=tmp_path, notes_dir=tmp_path / ".ink" / "notes"
        )


def test_find_vault_returns_none_when_no_directory_has_notes(tmp_path: Path) -> None:
    write(tmp_path / "Documents" / "Empty" / "placeholder.txt", "")
    assert find_vault("Empty", home=tmp_path, cwd=tmp_path) is None


def test_resolve_vault_slash_note_opens_it_rooted_at_the_vault(
    tmp_path: Path,
) -> None:
    vault = tmp_path / "Projects" / "Study Vault"
    write(vault / "Home.md", "index\n")
    note = write(vault / "01 Foundations" / "Watershed.md", "rain\n")

    opened = resolve_open_target(
        "Study Vault/01 Foundations/Watershed.md",
        home=tmp_path,
        cwd=tmp_path / "elsewhere",
        notes_dir=tmp_path / ".ink" / "notes",
    )

    assert opened.root == vault.resolve()
    assert opened.note == note.resolve()


def test_resolve_vault_slash_note_accepts_a_missing_extension(
    tmp_path: Path,
) -> None:
    vault = tmp_path / "Projects" / "Study Vault"
    home_note = write(vault / "Home.md", "index\n")

    opened = resolve_open_target(
        "Study Vault/Home",
        home=tmp_path,
        cwd=tmp_path / "elsewhere",
        notes_dir=tmp_path / ".ink" / "notes",
    )

    assert opened.root == vault.resolve()
    assert opened.note == home_note.resolve()


def test_resolve_vault_slash_path_cannot_escape_the_vault(tmp_path: Path) -> None:
    vault = tmp_path / "Projects" / "Study Vault"
    write(vault / "Home.md", "index\n")
    outside = write(tmp_path / "Projects" / "elsewhere.md", "outside\n")

    with pytest.raises(VaultError):
        resolve_open_target(
            "Study Vault/../elsewhere.md",
            home=tmp_path,
            cwd=tmp_path,
            notes_dir=tmp_path / ".ink" / "notes",
        )

    assert outside.exists()
