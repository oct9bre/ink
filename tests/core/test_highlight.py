from __future__ import annotations

from ink.tui.app import INK_TEXTAREA_THEME
from ink.tui.highlight import markdown_spans


def test_markdown_spans_colour_headings_and_inline() -> None:
    text = (
        "# Title with #tag\n"
        "**bold** *italic* `code` [[some-link]]\n"
        "- [x] done\n"
        "> quoted\n"
    )
    lines = text.split("\n")
    rows = markdown_spans(text)

    names = [[name for _start, _end, name in row] for row in rows]
    assert "md.h1" in names[0]
    assert any(name.startswith("md.tag_") for name in names[0])
    assert {"md.bold", "md.italic", "md.code", "md.link"} <= set(names[1])
    assert "md.task_done" in names[2]
    assert "md.quote" in names[3]

    for line, row in zip(lines, rows):
        for start, end, name in row:
            assert 0 <= start <= end <= len(line)
            assert name in INK_TEXTAREA_THEME.syntax_styles


def test_markdown_spans_ignore_syntax_inside_fenced_code() -> None:
    text = "```\n# not a heading\n#not-a-tag **plain**\n```\n# real heading\n"
    rows = markdown_spans(text)
    names = [[name for _start, _end, name in row] for row in rows]

    assert names[0] == ["md.fence"]
    assert names[1] == ["md.codeblock"]
    assert names[2] == ["md.codeblock"]
    assert names[3] == ["md.fence"]
    assert names[4] == ["md.h1"]
