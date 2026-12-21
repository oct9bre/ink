"""The live shared room: one note, two writers, quiet presence.

Pulse's session relay owns the live character tree and connection; Ink owns the
Markdown file and the Replay history. The editor hands whole-buffer changes to
``PresenceRoom``, which diffs them onto the Pulse document, records each
writer's hand for the story, and exposes the remote cursors and presence state
the TUI draws without turning them into notifications or counters.
"""

from __future__ import annotations

import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any

from recho import Recorder, Story

from ..core.share import ShareError, parse_address
from ..core.storage import atomic_write_text
from .echo import (
    record_change_for,
    remember_authors,
    save_story,
    story_authors,
    story_path_for,
)
from .theme import BLUE, CYAN, GREEN, MAGENTA, ORANGE, YELLOW

REMOTE_COLORS = (MAGENTA, YELLOW, GREEN, CYAN, ORANGE, BLUE)


def _pulse_classes() -> tuple[Any, Any]:
    try:
        from pulse.session import PulseServer, PulseSession
    except ImportError:
        raise ShareError(
            "Pulse is not installed. Ink works fine alone; to share a note, "
            "install pulse-cli."
        ) from None
    if not hasattr(PulseSession, "apply_text"):
        raise ShareError(
            "This Pulse install is too old to share a note. Update pulse-cli."
        )
    return PulseServer, PulseSession


def _lan_ip() -> str:
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = str(info[4][0])
            if not address.startswith("127."):
                return address
    except OSError:
        pass
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))
        address = str(probe.getsockname()[0])
        if not address.startswith("127."):
            return address
    except OSError:
        pass
    finally:
        probe.close()
    return "127.0.0.1"


def _new_session(name: str) -> Any:
    _server_cls, session_cls = _pulse_classes()

    class InkPulseSession(session_cls):  # type: ignore[misc, valid-type]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.on_remote_text: Callable[[str, str, str], None] | None = None

        def _actor_name(self, actor_id: object) -> str:
            if not isinstance(actor_id, str):
                return ""
            participant = self.participants.get(actor_id)
            if participant is not None and participant.name:
                return participant.name
            return actor_id

        def _handle_message(self, message: dict[str, Any]) -> None:
            before = self.document.text()
            actor_id = message.get("actor")
            super()._handle_message(message)
            after = self.document.text()
            if after != before and self.on_remote_text is not None:
                self.on_remote_text(self._actor_name(actor_id), before, after)

    return InkPulseSession(name)


class PresenceRoom:
    """One writer's attachment to a shared note."""

    def __init__(
        self,
        *,
        mode: str,
        name: str,
        session: Any,
        server: Any | None = None,
        note_path: Path | None = None,
        note_name: str | None = None,
        original_text: str = "",
        recorder: Recorder | None = None,
        existing_story: Story | None = None,
        invite: str | None = None,
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self.mode = mode
        self.name = name
        self.session = session
        self.server = server
        self.note_path = note_path
        self.note_name = note_name
        self.original_text = original_text
        self.recorder = recorder
        self.existing_story = existing_story
        self.invite = invite
        self.on_change = on_change
        self.authors: list[str] = []
        self._closed = False
        if existing_story is not None:
            for author in story_authors(existing_story):
                self._remember_author(author)
        self._remember_author(name)
        session.on_remote_text = self._remote_changed
        session.on_change = self._notify

    # --- opening --------------------------------------------------------

    @classmethod
    async def host(
        cls,
        note_path: Path,
        text: str,
        *,
        name: str,
        recorder: Recorder | None = None,
        existing_story: Story | None = None,
        bind: str = "0.0.0.0",
        port: int = 0,
        on_change: Callable[[], None] | None = None,
    ) -> PresenceRoom:
        server_cls, _session_cls = _pulse_classes()
        server = server_cls(seed=text, note_name=note_path.name)
        try:
            await server.start(bind, port)
        except OSError as exc:
            reason = exc.strerror or str(exc)
            raise ShareError(f"Cannot open port {port}: {reason}") from None
        local_host = "127.0.0.1" if bind in ("0.0.0.0", "::", "") else bind
        session = _new_session(name)
        room = cls(
            mode="host",
            name=name,
            session=session,
            server=server,
            note_path=note_path,
            note_name=note_path.name,
            original_text=text,
            recorder=recorder,
            existing_story=existing_story,
            on_change=on_change,
        )
        try:
            await session.connect(local_host, server.port)
        except (OSError, ConnectionError, TimeoutError) as exc:
            await server.stop()
            raise ShareError(f"Could not open the room: {exc}") from None
        advertise = _lan_ip() if bind in ("0.0.0.0", "::", "") else bind
        room.invite = f"ink join {advertise}:{server.port}"
        room._collect_authors()
        room._notify()
        return room

    @classmethod
    async def join(
        cls,
        address: str,
        *,
        name: str,
        on_change: Callable[[], None] | None = None,
    ) -> PresenceRoom:
        host, port = parse_address(address)
        session = _new_session(name)
        room = cls(
            mode="guest",
            name=name,
            session=session,
            on_change=on_change,
        )
        try:
            await session.connect(host, port)
        except (OSError, ConnectionError, TimeoutError) as exc:
            reason = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
            raise ShareError(f"Cannot reach {host}:{port}: {reason}") from None
        room.note_name = session.note_name
        room.original_text = session.document.text()
        room._collect_authors()
        room._notify()
        return room

    # --- state ----------------------------------------------------------

    @property
    def text(self) -> str:
        return self.session.document.text()

    @property
    def connected(self) -> bool:
        return bool(self.session.connected)

    @property
    def veiled(self) -> bool:
        return bool(self.session.veiled)

    def _remember_author(self, name: str) -> None:
        cleaned = " ".join(str(name).split()).strip()
        if cleaned and cleaned not in self.authors:
            self.authors.append(cleaned)

    def _collect_authors(self) -> None:
        for participant in self.session.participants.values():
            if participant.name:
                self._remember_author(participant.name)

    def others(self) -> list[tuple[Any, str]]:
        """Other people in the room with the accent Ink uses for each."""
        ordered = [
            (participant_id, participant)
            for participant_id, participant in sorted(self.session.participants.items())
            if participant_id != self.session.client_id
        ]
        return [
            (participant, REMOTE_COLORS[index % len(REMOTE_COLORS)])
            for index, (_participant_id, participant) in enumerate(ordered)
        ]

    def remote_cursors(self) -> list[tuple[int, str, bool]]:
        """Each other writer's cursor as a visible index, colour, veil state."""
        cursors: list[tuple[int, str, bool]] = []
        for participant, color in self.others():
            index = self.session.document.cursor_index(participant.cursor)
            cursors.append((index, color, bool(participant.veil)))
        return cursors

    def _notify(self) -> None:
        self._collect_authors()
        if self.on_change is not None:
            try:
                self.on_change()
            except Exception:  # noqa: BLE001, S110 - a redraw must not stop the room
                pass

    # --- editing and presence -------------------------------------------

    def local_changed(self, new_text: str, cursor: int) -> None:
        """Feed the editor's new buffer to Pulse and to the story recorder."""
        if self._closed:
            return
        old_text = self.session.document.text()
        if new_text == old_text:
            return
        if self.recorder is not None:
            record_change_for(self.recorder, new_text, self.name)
        self._remember_author(self.name)
        self.session.apply_text(new_text, cursor=cursor)

    def _remote_changed(self, actor: str, _before: str, after: str) -> None:
        if self._closed:
            return
        who = actor or "someone"
        self._remember_author(who)
        if self.recorder is not None:
            record_change_for(self.recorder, after, who)

    def local_cursor(self, index: int) -> None:
        if self._closed:
            return
        if self.session.cursor == index:
            return
        self.session.move_cursor(index)

    def toggle_veil(self) -> None:
        if not self._closed:
            self.session.toggle_veil()

    # --- saving and closing ---------------------------------------------

    def build_story(self) -> Story | None:
        """The story so far, naming every hand in the room."""
        if self.recorder is None:
            return None
        story = self.recorder.finalize()
        self._collect_authors()
        for author in self.authors:
            remember_authors(story, author)
        if self.existing_story is not None:
            for author in story_authors(self.existing_story):
                remember_authors(story, author)
        if self.authors and not story.header.author:
            # An existing note keeps the author its history was written under;
            # otherwise the writer who opened the room is the story's author.
            story.header.author = self.authors[0]
        if not story.events and self.existing_story is None:
            return None
        return story

    def save_host(self) -> bool:
        """Write the converged note and its two-author story atomically."""
        if self.mode != "host" or self.note_path is None:
            return False
        path = self.note_path
        text = self.text
        changed = text != self.original_text or not path.exists()
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(path, text)
            self.original_text = text
        story = self.build_story()
        if story is not None:
            save_story(story, story_path_for(path))
            self.existing_story = story
        return changed or story is not None

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.session.on_change = lambda: None
        self.session.on_remote_text = None
        try:
            await self.session.close()
        finally:
            if self.server is not None:
                await self.server.stop()
                self.server = None


__all__ = ["REMOTE_COLORS", "PresenceRoom"]
