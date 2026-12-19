from __future__ import annotations

from datetime import datetime

from ink.core.utils import log_parser, slugify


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
