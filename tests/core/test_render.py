from __future__ import annotations

from pathlib import Path

from ink.core.render import (
    InkMarkdown,
    display_lines,
    display_note_content,
    display_notes_list,
)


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


def test_display_note_content_hides_soul_directives(capsys) -> None:
    display_note_content(
        "soul.md",
        (
            "::: pulse duration=1 beats=2 colour=#bb9af7\n"
            "Prose line.\n"
            ":::\n\n"
            "Before [fade:from=#4e586d;to=#c6cedd]this phrase[/fade] after.\n"
        ),
    )

    output = capsys.readouterr().out
    assert "Prose line." in output
    assert "Before this phrase after." in output
    assert "bb9af7" not in output
    assert "fade" not in output


def test_display_note_content_draws_tables_as_ink_cards(capsys) -> None:
    display_note_content(
        "rain.md",
        "| Return period | Depth (mm) |\n"
        "| :--- | ---: |\n"
        "| 10 years | 54.2 |\n",
    )

    output = capsys.readouterr().out
    assert "Return period" in output
    assert "Depth (mm)" in output
    assert "10 years" in output
    assert "54.2" in output
    assert "╭" in output and "┬" in output and "╰" in output
