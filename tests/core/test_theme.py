from __future__ import annotations

from ink.tui.theme import TAG_PALETTE, tag_chip, tag_colors


def test_tag_colours_are_stable_and_tinted() -> None:
    foreground, background = tag_colors("hydrology")

    assert (foreground, background) in TAG_PALETTE
    assert tag_colors("Hydrology") == (foreground, background)
    assert tag_colors("hydrology") == (foreground, background)
    assert tag_chip("hydrology") == f"{foreground} on {background}"
