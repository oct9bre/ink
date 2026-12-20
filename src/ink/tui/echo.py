"""Bridge between Ink's editor buffer and Recho's recording engine.

The editor hands us the new text of the whole buffer. ``record_change`` diffs
it against what the recorder already holds and emits position-aware Recho
events, so replay follows edits made anywhere in a note, not just at the end.

A note keeps its history in a sidecar ``<slug>.story`` next to the Markdown.
If the note was edited outside Ink (an external editor, another machine) and no
longer matches the recorded text, the session starts fresh from the current
text so the replay is never a lie.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

from recho import Recorder, Story, StoryStorage

from ..core.storage import atomic_write


def story_path_for(note_path: Path) -> Path:
    """Where a note's recording lives: first-thought.md -> first-thought.story."""
    return note_path.with_suffix(".story")


def record_change(recorder: Recorder, new: str) -> None:
    """Emit INSERT/DELETE/PASTE events turning the recorder's buffer into ``new``.

    The recorder's buffer is the source of truth for the previous text, so a
    stale copy cannot skew the offsets.
    """
    old = recorder.buffer
    if old == new:
        return

    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    # Offsets are indices into ``old``; applying the rightmost change first
    # keeps every earlier offset valid as the buffer grows and shrinks.
    for tag, i1, i2, j1, j2 in reversed(matcher.get_opcodes()):
        if tag == "equal":
            continue
        if tag in ("delete", "replace"):
            recorder.delete(i2 - i1, position=i1)
        if tag in ("insert", "replace"):
            added = new[j1:j2]
            if len(added) == 1:
                recorder.insert(added, position=i1)
            else:
                recorder.paste(added, position=i1)


@dataclass
class Session:
    """One note being edited, with its recorder and any existing story."""

    note_path: Path
    recorder: Recorder
    story: Story | None


def open_session(note_path: Path) -> Session:
    text = note_path.read_text(encoding="utf-8") if note_path.exists() else ""

    story = None
    path = story_path_for(note_path)
    if path.exists():
        try:
            story = StoryStorage.load(path)
        except (ValueError, OSError):
            story = None

    if story is not None and story.final_text == text:
        recorder = Recorder.from_story(story, buffer=text)
        return Session(note_path=note_path, recorder=recorder, story=story)

    recorder = Recorder(title=note_path.stem, buffer=text, initial_text=text)
    return Session(note_path=note_path, recorder=recorder, story=None)


def save_session(session: Session) -> Story:
    """Write the story sidecar; the recorder keeps the story's creation time."""
    story = session.recorder.finalize()
    path = story_path_for(session.note_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(
        path,
        lambda temp_path: StoryStorage.save(story, temp_path),
        suffix=path.suffix,
    )
    session.story = story
    return story
