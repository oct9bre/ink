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
import json
from dataclasses import dataclass
from pathlib import Path

from recho import Recorder, Story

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


def record_change_for(recorder: Recorder, new: str, actor: str) -> None:
    """Like :func:`record_change`, stamping this turn's events with ``actor``.

    Recho's data classes are plain Python objects, so the extra attribute is
    kept by Ink's story writer and ignored by readers that do not know it.
    """
    start = len(recorder.events)
    record_change(recorder, new)
    if not actor:
        return
    for event in recorder.events[start:]:
        event.actor = actor


def _story_payload(story: Story) -> dict:
    data = story.to_dict()
    authors = getattr(story.header, "authors", None)
    if authors:
        data["header"]["authors"] = [str(name) for name in authors]
    for event, item in zip(story.events, data["events"]):
        actor = getattr(event, "actor", None)
        if actor:
            item["actor"] = str(actor)
    return data


def save_story(story: Story, path: Path) -> None:
    """Write a story as JSON, keeping Ink's two-author fields when present."""
    payload = _story_payload(story)

    def write(temp_path: Path) -> None:
        temp_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, write, suffix=path.suffix)


def hydrate_story(path: Path, data: dict) -> Story:
    """Build a Recho story and attach the optional authorship metadata."""
    story = Story.from_dict(data)
    header_data = data.get("header", {})
    if isinstance(header_data, dict):
        raw_authors = header_data.get("authors")
        if isinstance(raw_authors, list):
            authors = [
                name.strip()
                for name in raw_authors
                if isinstance(name, str) and name.strip()
            ]
            if authors:
                story.header.authors = authors
    raw_events = data.get("events", [])
    if isinstance(raw_events, list):
        for event, item in zip(story.events, raw_events):
            if isinstance(item, dict):
                actor = item.get("actor")
                if isinstance(actor, str) and actor.strip():
                    event.actor = actor.strip()
    return story


def load_story(path: Path) -> Story:
    """Load a story, preserving Ink's optional two-author metadata."""
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Not a story file: {path}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Not a story file: {path}")  # noqa: TRY004
    return hydrate_story(path, data)


def story_authors(story: Story) -> list[str]:
    """Everyone whose hand appears in the story, in first-seen order."""
    writers: list[str] = []
    for name in getattr(story.header, "authors", None) or []:
        if name and name not in writers:
            writers.append(name)
    author = story.header.author
    if author and author not in writers:
        writers.insert(0, author)
    for event in story.events:
        actor = getattr(event, "actor", None)
        if actor and actor not in writers:
            writers.append(actor)
    return writers


def event_actor(story: Story, index: int) -> str:
    """The writer behind event ``index``, falling back to the header author."""
    if not 0 <= index < len(story.events):
        return ""
    event = story.events[index]
    actor = getattr(event, "actor", None)
    if isinstance(actor, str) and actor:
        return actor
    return story.header.author or ""


def remember_authors(story: Story, *names: str) -> None:
    """Record every writer named in ``names`` on the story header."""
    current = list(getattr(story.header, "authors", None) or [])
    for name in names:
        cleaned = (name or "").strip()
        if cleaned and cleaned not in current:
            current.append(cleaned)
    if current:
        story.header.authors = current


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
            story = load_story(path)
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
    if session.story is not None:
        for name in story_authors(session.story):
            remember_authors(story, name)
    path = story_path_for(session.note_path)
    save_story(story, path)
    session.story = story
    return story
