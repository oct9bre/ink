"""Watch a note being written, driven by Recho's event stream.

``Replayer.step()`` applies one event at a time and ``delay_for()`` says how
long to wait before the next; Textual's timers own the waiting so the screen
stays responsive and keypresses can pause or seek mid-pause.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import ClassVar

from recho import Replayer, Story
from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static


class ReplayScreen(Screen[None]):
    """Replay a story inside Ink or on its own."""

    CSS_PATH = "tui.tcss"

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("space", "toggle_pause", "Pause"),
        ("left", "seek_back", "−10"),
        ("right", "seek_forward", "+10"),
        ("r", "restart", "Restart"),
        ("q", "close", "Close"),
        ("escape", "close", "Close"),
    ]

    def __init__(self, note_path: Path, story: Story, standalone: bool = False) -> None:
        super().__init__()
        self.note_path = note_path
        self.story = story
        self.standalone = standalone
        self.replayer = Replayer(story)
        self.paused = False
        self._timer = None
        self._deadline: float | None = None
        self._remaining: float | None = None

    # --- layout ---------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="replay-body"):
            yield Static("", id="replay-meta")
            yield Static(Text(""), id="replay-text")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_view()
        self._schedule_next()

    # --- rendering ------------------------------------------------------

    def _status(self) -> str:
        if self.replayer.current_index >= len(self.story.events):
            return "Finished"
        return "Paused" if self.paused else "Playing"

    def _refresh_view(self) -> None:
        meta = self.query_one("#replay-meta", Static)
        body = self.query_one("#replay-text", Static)
        total = len(self.story.events)

        if self.story.header.title:
            title = self.story.header.title
        else:
            title = self.note_path.stem
        meta.update(
            f"{title}  ·  event {self.replayer.current_index}/{total}"
            f"  ·  {self._status()}"
        )
        body.update(Text(self.replayer.buffer))

    # --- playback -------------------------------------------------------

    def _finished(self) -> bool:
        return self.replayer.current_index >= len(self.story.events)

    def _next_delay(self) -> float | None:
        if self._finished():
            return None
        event = self.story.events[self.replayer.current_index]
        return self.replayer.delay_for(event)

    def _schedule_next(self) -> None:
        delay = self._next_delay()
        if delay is None:
            self._refresh_view()
            return
        self._schedule(delay)

    def _schedule(self, delay: float) -> None:
        self._remaining = None
        delay = max(delay, 0.0)
        self._deadline = time.monotonic() + delay
        # Timers need a positive delay; zero-delay runs are batched in _tick.
        self._timer = self.set_timer(max(delay, 0.001), self._tick)

    def _tick(self) -> None:
        self._timer = None
        self._deadline = None
        if self.paused:
            return

        while True:
            result = self.replayer.step()
            if result is None:
                self._refresh_view()
                return

            next_delay = self._next_delay()
            if next_delay is None:
                self._refresh_view()
                return
            if next_delay > 0:
                self._refresh_view()
                self._schedule(next_delay)
                return

    def action_toggle_pause(self) -> None:
        if self._finished():
            return

        self.paused = not self.paused
        if self.paused:
            if self._timer is not None:
                self._timer.stop()
                self._timer = None
            if self._deadline is not None:
                self._remaining = max(0.0, self._deadline - time.monotonic())
                self._deadline = None
        else:
            if self._remaining is not None:
                delay = self._remaining
                self._schedule(delay)
            else:
                self._schedule_next()
        self._refresh_view()

    def action_restart(self) -> None:
        self._timer = None
        self._deadline = None
        self._remaining = None
        self.paused = False
        self.replayer.jump_to(0)
        self._refresh_view()
        self._schedule_next()

    def _seek(self, offset: int) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        self._deadline = None
        self.replayer.jump_to(self.replayer.current_index + offset)
        if self.paused:
            delay = self._next_delay()
            self._remaining = delay
        else:
            self._schedule_next()
        self._refresh_view()

    def action_seek_back(self) -> None:
        self._seek(-10)

    def action_seek_forward(self) -> None:
        self._seek(10)

    def action_close(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self.standalone:
            self.app.exit()
        else:
            self.dismiss()


class ReplayApp(App):
    """Standalone replay, used by ``ink note replay``."""

    CSS_PATH = "tui.tcss"
    TITLE = "Ink Replay"

    def __init__(self, note_path: Path, story: Story) -> None:
        super().__init__()
        self.note_path = note_path
        self.story = story

    def on_mount(self) -> None:
        self.push_screen(ReplayScreen(self.note_path, self.story, standalone=True))


def run_replay(note_path: Path, story: Story) -> None:
    ReplayApp(note_path, story).run()
