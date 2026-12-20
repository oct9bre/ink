from __future__ import annotations

from ink.tui.app import INK_TEXTAREA_THEME
from ink.tui.highlight import MARKDOWN_STYLES, markdown_spans, markdown_text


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


def test_markdown_spans_ignore_soul_colour_values_and_markers() -> None:
    text = (
        "::: pulse duration=1 beats=2 colour=#bb9af7\n"
        "Body [fade:from=#4e586d;to=#c6cedd]**bold**[/fade] #real\n"
        ":::\n"
    )
    lines = text.split("\n")
    rows = markdown_spans(text)

    tagged = [
        lines[row_index][start:end]
        for row_index, row in enumerate(rows)
        for start, end, name in row
        if name.startswith("md.tag_")
    ]
    assert tagged == ["#real"]
    bold = lines[1].index("**bold**")
    assert any(
        start == bold
        and end == bold + len("**bold**")
        and name == "md.bold"
        for start, end, name in rows[1]
    )


def test_markdown_text_applies_the_editor_styles_to_plain_source() -> None:
    text = "# Title #tag\n- [x] done [[link]]\n"
    styled = markdown_text(text)

    assert styled.plain == text
    assert INK_TEXTAREA_THEME.syntax_styles == MARKDOWN_STYLES
    first_line_end = text.index("\n")
    spans = {(span.start, span.end): span.style for span in styled.spans}
    assert spans[(0, first_line_end)] == MARKDOWN_STYLES["md.h1"]
    tag_start = text.index("#tag")
    assert spans[(tag_start, tag_start + len("#tag"))] in MARKDOWN_STYLES.values()
    assert any(
        span.style == MARKDOWN_STYLES["md.task_done"] for span in styled.spans
    )
    link_start = text.index("[[link]]")
    assert spans[(link_start, link_start + len("[[link]]"))] == MARKDOWN_STYLES["md.link"]
