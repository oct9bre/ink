from __future__ import annotations

from pathlib import Path

from ink.core.render import InkMarkdown, display_lines, display_notes_list


def test_empty_note_list_says_so(capsys) -> None:
    display_notes_list([])

    assert "No notes found" in capsys.readouterr().out


def test_note_list_shows_stems_and_paths(tmp_path: Path, capsys) -> None:
    note = tmp_path / "a-note.md"
    note.write_text("x", encoding="utf-8")

    display_notes_list([note])

    output = capsys.readouterr().out
    assert "NOTES" in output
    assert "a-note" in output


def test_display_lines_prints_each_line(capsys) -> None:
    display_lines(["one", "two"], "empty")

    output = capsys.readouterr().out
    assert "one" in output
    assert "two" in output


def test_display_lines_uses_the_empty_message(capsys) -> None:
    display_lines([], "nothing here")

    assert "nothing here" in capsys.readouterr().out


def test_note_headings_stay_left_aligned_like_the_tui() -> None:
    heading = InkMarkdown.elements["heading_open"]

    assert heading.LEVEL_ALIGN["h1"] == "left"
    assert heading.LEVEL_ALIGN["h2"] == "left"
