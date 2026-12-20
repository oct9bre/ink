from __future__ import annotations

from datetime import datetime

from ink.tui.context import (
    extract_headings,
    extract_links,
    extract_tags,
    format_note_date,
    format_note_time,
    word_count,
)


def test_extract_tags_ignores_headings_and_code() -> None:
    text = (
        "# Title #project\n"
        "Body #Alpha and `#nope` and #pfe.\n"
        "```\n"
        "#fenced\n"
        "```\n"
        "Again #alpha and #pfe.\n"
    )
    assert extract_tags(text) == ["project", "Alpha", "pfe"]


def test_extract_tags_ignores_soul_directive_colours() -> None:
    text = (
        "# Soul\n\n"
        "::: fade duration=1.1 from=#0b1020 to=#c6cedd\n"
        "Inside prose #realtag.\n"
        ":::\n\n"
        "::: pulse duration=1.0 beats=2 colour=#bb9af7\n"
        "Another line.\n"
        ":::\n\n"
        "Inline [fade:duration=0.8;from=#4e586d;to=#c6cedd]phrase[/fade].\n"
    )

    assert extract_tags(text) == ["realtag"]


def test_extract_headings_skips_fences_and_keeps_csharp() -> None:
    text = "# Title\n## Sub ##\n```\n# not\n```\n### C#\n#nohash\n"
    assert extract_headings(text) == [(1, "Title"), (2, "Sub"), (3, "C#")]


def test_extract_links_reads_wikilinks_and_local_markdown_links() -> None:
    text = (
        "See [[basin-map|Map]], [[runoff-coeff#runoff]] and "
        "[idf](notes/idf-curves.md). Ignore [web](https://example.com), "
        "`[[nope]]` and [section](#top).\n"
    )
    assert extract_links(text) == ["basin-map", "runoff-coeff", "idf-curves"]


def test_word_count_is_whitespace_delimited() -> None:
    assert word_count("") == 0
    assert word_count("one two\nthree") == 3


def test_format_note_time_shortens_old_notes() -> None:
    now = datetime(2026, 12, 20, 12, 0)
    today = datetime(2026, 12, 20, 9, 5).timestamp()
    three_days = datetime(2026, 12, 17, 9, 5).timestamp()
    two_weeks = datetime(2026, 12, 6, 9, 5).timestamp()
    old = datetime(2026, 11, 10, 9, 5).timestamp()

    assert format_note_time(today, now) == "09:05am"
    assert format_note_time(three_days, now) == "3d ago"
    assert format_note_time(two_weeks, now) == "2w ago"
    assert format_note_time(old, now) == "2026-11-10"
    assert format_note_date(old) == "2026-11-10"
