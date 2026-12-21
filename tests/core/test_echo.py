from __future__ import annotations

import os
from pathlib import Path

import pytest
from recho import ActionType, StoryStorage

from ink.tui.echo import open_session, record_change, save_session, story_path_for


def test_story_path_sits_beside_the_note(tmp_path: Path) -> None:
    assert story_path_for(tmp_path / "note.md") == tmp_path / "note.story"


def test_record_change_tracks_typing(tmp_path: Path) -> None:
    session = open_session(tmp_path / "note.md")

    record_change(session.recorder, "Hello")
    record_change(session.recorder, "Hello!")

    actions = [event.action for event in session.recorder.events]
    assert actions == [ActionType.PASTE, ActionType.INSERT]
    assert session.recorder.buffer == "Hello!"
    story = session.recorder.finalize()
    assert story.final_text == "Hello!"


def test_record_change_handles_edits_in_the_middle(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("helo world", encoding="utf-8")
    session = open_session(note)

    record_change(session.recorder, "hello world")
    record_change(session.recorder, "hello there")

    assert session.recorder.buffer == "hello there"
    assert session.recorder.finalize().final_text == "hello there"
    # The insertion landed where the typo was, not at the end.
    assert session.recorder.events[0].position == 2
    assert session.recorder.events[0].action == ActionType.INSERT


def test_record_change_handles_deletion_and_replacement(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("one two three", encoding="utf-8")
    session = open_session(note)

    record_change(session.recorder, "one three")
    first_edit = list(session.recorder.events)
    record_change(session.recorder, "one 3")

    assert session.recorder.buffer == "one 3"
    assert session.recorder.finalize().final_text == "one 3"
    assert [event.action for event in first_edit] == [ActionType.DELETE]
    assert first_edit[0].position == 3
    assert first_edit[0].content == "4"


def test_record_change_is_a_no_op_for_the_same_text(tmp_path: Path) -> None:
    session = open_session(tmp_path / "note.md")
    record_change(session.recorder, "same")

    record_change(session.recorder, "same")

    assert len(session.recorder.events) == 1


def test_replay_matches_buffer_after_many_edits(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("Draft", encoding="utf-8")
    session = open_session(note)

    for text in [
        "Draft one",
        "Draft one, edited",
        "Draft one, edited back",
        "Draft two",
        "Draft two\nwith a second line",
    ]:
        record_change(session.recorder, text)
        assert session.recorder.finalize().final_text == text

    assert session.recorder.buffer == "Draft two\nwith a second line"


def test_open_session_starts_from_existing_text(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("Dear friend,", encoding="utf-8")

    session = open_session(note)

    assert session.recorder.initial_text == "Dear friend,"
    assert session.recorder.buffer == "Dear friend,"
    assert session.story is None


def test_save_and_reopen_continues_the_same_story(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("Start", encoding="utf-8")

    first = open_session(note)
    record_change(first.recorder, "Start and more")
    note.write_text("Start and more", encoding="utf-8")
    saved = save_session(first)

    reopened = open_session(note)

    assert reopened.story is not None
    assert len(reopened.recorder.events) == len(saved.events)
    assert reopened.recorder.initial_text == "Start"
    assert reopened.recorder.buffer == "Start and more"
    assert reopened.recorder.finalize().header.created_at == saved.header.created_at
    assert reopened.recorder.finalize().final_text == "Start and more"


def test_external_edit_resets_the_story(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("first", encoding="utf-8")
    session = open_session(note)
    record_change(session.recorder, "first draft")
    note.write_text("first draft", encoding="utf-8")
    save_session(session)

    # Edited outside Ink, so the recorded history no longer matches the file.
    note.write_text("rewritten elsewhere", encoding="utf-8")
    reopened = open_session(note)

    assert reopened.story is None
    assert reopened.recorder.events == []
    assert reopened.recorder.initial_text == "rewritten elsewhere"


def test_save_session_keeps_the_previous_story_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work"
    work.mkdir()
    note = work / "note.md"
    note.write_text("Start", encoding="utf-8")
    first = open_session(note)
    record_change(first.recorder, "Start more")
    note.write_text("Start more", encoding="utf-8")
    save_session(first)
    story_path = story_path_for(note)
    previous = story_path.read_text(encoding="utf-8")

    second = open_session(note)
    record_change(second.recorder, "Start more again")
    note.write_text("Start more again", encoding="utf-8")

    def fail_replace(_source: Path, _target: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        save_session(second)

    assert story_path.read_text(encoding="utf-8") == previous
    assert sorted(entry.name for entry in work.iterdir()) == [
        "note.md",
        "note.story",
    ]


def test_round_trip_through_storage(tmp_path: Path) -> None:
    note = tmp_path / "note.md"
    note.write_text("abc", encoding="utf-8")
    session = open_session(note)
    record_change(session.recorder, "aXbc")
    note.write_text("aXbc", encoding="utf-8")
    story = save_session(session)

    loaded = StoryStorage.load(story_path_for(note))

    assert loaded.final_text == "aXbc"
    assert loaded.header.initial_text == "abc"
    assert loaded == story


def test_two_author_story_keeps_authors_and_actor_per_event(tmp_path: Path) -> None:
    from recho import Recorder

    from ink.tui.echo import (
        event_actor,
        load_story,
        record_change_for,
        remember_authors,
        save_story,
        story_authors,
    )

    story_path = tmp_path / "shared.story"
    recorder = Recorder(title="shared", buffer="Start", initial_text="Start")
    record_change_for(recorder, "Start here", "Hans")
    record_change_for(recorder, "Start there", "Amina")
    story = recorder.finalize()
    remember_authors(story, "Hans", "Amina")
    save_story(story, story_path)

    loaded = load_story(story_path)

    assert story_authors(loaded) == ["Hans", "Amina"]
    assert [event_actor(loaded, i) for i in range(len(loaded.events))] == [
        "Hans",
        "Amina",
    ]
    assert StoryStorage.load(story_path).final_text == "Start there"
    assert StoryStorage.load(story_path).events[0].content == " here"
