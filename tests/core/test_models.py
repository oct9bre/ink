from __future__ import annotations

from datetime import datetime

from ink.core.models import Log, Note


def test_note_slug_comes_from_the_title() -> None:
    note = Note("My First Note")

    assert note.slug == "my-first-note.md"
    assert note.space == "notes"


def test_note_slug_folds_accents() -> None:
    assert Note("Café Résumé").slug == "cafe-resume.md"


def test_note_does_not_touch_the_filesystem(ink_home) -> None:
    note = Note("Quiet")

    assert not (ink_home / ".ink").exists()
    assert note.slug == "quiet.md"


def test_log_has_an_id_and_a_timestamp() -> None:
    log = Log(content="a line")

    assert log.content == "a line"
    assert log.space == "logs"
    assert isinstance(log.created_at, datetime)


def test_logs_get_distinct_ids() -> None:
    assert Log("a").id != Log("b").id
