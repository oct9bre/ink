from __future__ import annotations

from datetime import datetime
from pathlib import Path

from ink.core.utils import (
    decode_log_line,
    display_path,
    escape_log_content,
    log_parser,
    safe_terminal_text,
    slugify,
    unescape_log_content,
)


class TestSlugify:
    def test_basic_title(self) -> None:
        assert slugify("My First Note") == "my-first-note"

    def test_special_characters(self) -> None:
        assert slugify("Hello! @World#") == "hello-world"

    def test_already_slug(self) -> None:
        assert slugify("already-slug") == "already-slug"

    def test_empty_string(self) -> None:
        assert slugify("") == ""

    def test_unicode_is_folded_not_dropped(self) -> None:
        assert slugify("Café Résumé") == "cafe-resume"

    def test_runs_of_separators_collapse(self) -> None:
        assert slugify("a  --  b") == "a-b"

    def test_leading_and_trailing_separators_are_trimmed(self) -> None:
        assert slugify("  --hello--  ") == "hello"


class TestLogParser:
    def test_formats_date_then_content(self) -> None:
        when = datetime(2026, 7, 19, 13, 49)

        assert log_parser("Today was good", when) == "2026-07-19 13:49 | Today was good"


class TestLogFidelity:
    def test_newlines_and_backslashes_round_trip(self) -> None:
        text = "first\\nsecond\nthird\r\nfourth\\"

        escaped = escape_log_content(text)

        assert "\n" not in escaped.replace("\\n", "")
        assert unescape_log_content(escaped) == text

    def test_stored_line_decodes_content(self) -> None:
        line = log_parser("one\ntwo", datetime(2026, 7, 19, 13, 49))

        assert "\n" not in line
        assert decode_log_line(line) == "2026-07-19 13:49 | one\ntwo"

    def test_safe_terminal_text_keeps_tabs_and_escapes_controls(self) -> None:
        assert safe_terminal_text("a\tb") == "a\tb"
        assert safe_terminal_text("a\x1b[31mb") == "a\\x1b[31mb"
        assert safe_terminal_text("a\nb") == "a\\nb"


def test_display_path_shortens_home(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    assert display_path(tmp_path / "notes" / "a.md") == "~/notes/a.md"


def test_display_path_leaves_other_paths_alone(tmp_path: Path) -> None:
    assert display_path(tmp_path) == str(tmp_path)
