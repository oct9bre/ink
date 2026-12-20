from __future__ import annotations

from ink.core.soul_markup import mask_soul_markup, strip_soul_markup


def test_strip_soul_markup_keeps_prose_and_removes_directives() -> None:
    text = (
        "# Note\n\n"
        "::: fade duration=1.1 from=#0b1020 to=#c6cedd\n"
        "This line resolves out of the dark.\n"
        ":::\n\n"
        "Inline [fade:duration=0.8;from=#4e586d;to=#c6cedd]phrase[/fade] here.\n\n"
        "::: pause 0.8\n"
        ":::\n"
    )

    assert strip_soul_markup(text) == (
        "# Note\n\n"
        "This line resolves out of the dark.\n\n"
        "Inline phrase here.\n\n"
    )


def test_strip_soul_markup_preserves_code_and_unknown_brackets() -> None:
    text = (
        "Inline `[fade]stays[/fade]` and [not-soul]stays[/not-soul].\n\n"
        "```\n"
        "::: fade duration=1 from=#111111\n"
        "[pulse]code[/pulse]\n"
        ":::\n"
        "```\n\n"
        "[echo]nested [fade]tags[/fade][/echo]\n\n"
        "[type:duration=1]\n"
        "across lines\n"
        "[/type]\n"
    )

    assert strip_soul_markup(text) == (
        "Inline `[fade]stays[/fade]` and [not-soul]stays[/not-soul].\n\n"
        "```\n"
        "::: fade duration=1 from=#111111\n"
        "[pulse]code[/pulse]\n"
        ":::\n"
        "```\n\n"
        "nested tags\n\n"
        "across lines\n"
    )


def test_mask_soul_markup_preserves_length_and_prose_positions() -> None:
    text = "::: pulse colour=#bb9af7\nBody [fade:from=#4e586d]word[/fade] #tag\n:::\n"
    masked = mask_soul_markup(text)

    assert len(masked) == len(text)
    assert masked.count("\n") == text.count("\n")
    word_at = text.index("word")
    tag_at = text.index("#tag")
    assert masked[word_at : word_at + len("word")] == "word"
    assert masked[tag_at : tag_at + len("#tag")] == "#tag"
    assert "#bb9af7" not in masked
    assert "[fade:from=#4e586d]" not in masked
    assert "[/fade]" not in masked
