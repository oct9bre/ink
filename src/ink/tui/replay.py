"""Watch a note being written, driven by Recho's event stream.

``Replayer.step()`` applies one event at a time and ``delay_for()`` says how
long to wait before the next; Textual's timers own the waiting so the screen
stays responsive and keypresses can pause or seek mid-pause.

The replay screen wears the same quiet card chrome as the main TUI. It can
show the recorded Markdown as coloured source or as a rendered preview, so the
writer's syntax and the final document are both available by choice.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import ClassVar

from recho import Replayer, Story
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.screen import Screen
from textual.widgets import Static

from ..core.soul_markup import strip_soul_markup
from .chrome import (
    REPLAY_BADGE_STYLE,
    display_path,
    ink_version,
    keybar_line,
)
from .context import format_clock
from .echo import event_actor, story_authors
from .highlight import markdown_text
from .markdown import InkMarkdown
from .scrollbar import use_ink_scrollbar
from .theme import (
    BLUE,
    CYAN,
    DIM,
    FAINT,
    GREEN,
    MAGENTA,
    ORANGE,
    TEXT,
    TEXT_BRIGHT,
    YELLOW,
)

PROGRESS_WIDTH = 28
AUTHOR_COLORS = (CYAN, MAGENTA, YELLOW, GREEN, ORANGE, BLUE)


def author_color(name: str, authors: list[str]) -> str:
    """A stable accent per writer, assigned by story order first."""
    if name in authors:
        return AUTHOR_COLORS[authors.index(name) % len(AUTHOR_COLORS)]
    index = sum(ord(char) for char in name) % len(AUTHOR_COLORS)
    return AUTHOR_COLORS[index]


def format_time(seconds: float) -> str:
    """Format a recording duration as ``mm:ss`` (or ``h:mm:ss``)."""
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class ReplayScreen(Screen[None]):
    """Replay a story inside Ink or on its own."""

    CSS_PATH = "tui.tcss"

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("space", "toggle_pause", "Pause"),
        Binding("left", "seek_back", "−10"),
        Binding("right", "seek_forward", "+10"),
        Binding("r", "restart", "Restart"),
        Binding("ctrl+t", "toggle_preview", "Preview"),
        Binding("q", "close", "Close"),
        Binding("escape", "close", "Close"),
        Binding("ctrl+c", "app.quit", "Quit", show=False, priority=True),
    ]

    def __init__(self, note_path: Path, story: Story, standalone: bool = False) -> None:
        super().__init__()
        self.note_path = note_path
        self.story = story
        self.standalone = standalone
        self.replayer = Replayer(story)
        self.paused = False
        self._previewing = False
        self._timer = None
        self._deadline: float | None = None
        self._remaining: float | None = None

    # --- layout ---------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Static(Text(""), id="replay-topbar")
        with Vertical(id="replay-card"):
            yield Static(Text(""), id="replay-title")
            yield Static(Text(""), id="replay-progress")
            with VerticalScroll(id="replay-scroll"):
                yield Static(Text(""), id="replay-text")
                yield InkMarkdown("", id="replay-preview")
        with Vertical(id="footer"):
            with Horizontal(id="status-line"):
                yield Static(Text(""), id="status-left")
                yield Static(Text(""), id="status-right")
            yield Static(Text(""), id="keybar")

    def on_mount(self) -> None:
        self.query_one("#replay-preview", InkMarkdown).display = False
        self._refresh_view()
        self._schedule_next()

    def on_resize(self, event: Resize) -> None:
        self._update_footer(event.size.width)

    # --- rendering ------------------------------------------------------

    def _title(self) -> str:
        return self.story.header.title or self.note_path.stem

    def _status(self) -> str:
        if self._finished():
            return "Finished"
        return "Paused" if self.paused else "Playing"

    def _status_style(self) -> str:
        return {"Playing": CYAN, "Paused": YELLOW, "Finished": GREEN}[
            self._status()
        ]

    def _elapsed(self) -> float:
        return sum(
            max(0.0, event.delta)
            for event in self.story.events[: self.replayer.current_index]
        )

    def _duration(self) -> float:
        return sum(max(0.0, event.delta) for event in self.story.events)

    def _topbar_text(self) -> Text:
        bar = Text()
        bar.append("✎ ", style=f"bold {BLUE}")
        bar.append("ink", style=f"bold {BLUE}")
        bar.append(f" v{ink_version()}", style=DIM)
        bar.append("   ")
        bar.append("replay", style=f"bold {GREEN}")
        bar.append("   ")
        bar.append(display_path(self.note_path), style=TEXT)
        return bar

    def _title_text(self) -> Text:
        title = Text()
        title.append("▸ ", style=FAINT)
        title.append(self._title(), style=f"bold {TEXT_BRIGHT}")
        authors = story_authors(self.story)
        if authors:
            title.append("  ·  ", style=FAINT)
            title.append("with ", style=DIM)
            for index, name in enumerate(authors):
                if index:
                    title.append(" & ", style=DIM)
                title.append(name, style=f"bold {author_color(name, authors)}")
        return title

    def _progress_text(self) -> Text:
        total = len(self.story.events)
        fraction = 1.0 if total == 0 else self.replayer.current_index / total
        filled = round(fraction * PROGRESS_WIDTH)
        bar = Text()
        bar.append("━" * filled, style=self._status_style())
        bar.append("─" * (PROGRESS_WIDTH - filled), style=FAINT)
        bar.append(f"  {fraction * 100:3.0f}%", style=DIM)
        return bar

    def _status_left_text(self) -> Text:
        status = Text()
        status.append(display_path(self.note_path), style=TEXT)
        for part in ("UTF-8", "Markdown"):
            status.append(" ")
            status.append("•", style=FAINT)
            status.append(" ")
            status.append(part, style=DIM)
        status.append(" ")
        status.append("•", style=FAINT)
        status.append(" ")
        try:
            mtime = self.note_path.stat().st_mtime
        except OSError:
            status.append("in memory", style=DIM)
        else:
            status.append("saved", style=GREEN)
            status.append(" ")
            status.append(format_clock(mtime), style=DIM)
        return status

    def _status_right_text(self) -> Text:
        total = len(self.story.events)
        status = Text()
        status.append("event ", style=DIM)
        status.append(f"{self.replayer.current_index}/{total}", style=TEXT)
        status.append("  ·  ", style=FAINT)
        status.append(format_time(self._elapsed()), style=TEXT)
        status.append(" / ", style=DIM)
        status.append(format_time(self._duration()), style=DIM)
        status.append("  ·  ", style=FAINT)
        color = self._status_style()
        status.append("● ", style=color)
        status.append(self._status().lower(), style=color)
        actor = self._current_actor()
        if actor:
            authors = story_authors(self.story)
            status.append("  ·  ", style=FAINT)
            actor_color = author_color(actor, authors)
            status.append("● ", style=actor_color)
            status.append(actor, style=actor_color)
        return status

    def _current_actor(self) -> str:
        """The writer behind the event most recently applied."""
        if self.replayer.current_index == 0:
            return ""
        return event_actor(self.story, self.replayer.current_index - 1)

    def _keybar_summary_text(self) -> Text:
        summary = Text()
        summary.append(" REPLAY ", style=REPLAY_BADGE_STYLE)
        summary.append(" ")
        summary.append(self.note_path.name, style=TEXT)
        summary.append("  ")
        total = len(self.story.events)
        label = "event" if total == 1 else "events"
        summary.append(f"{total} {label}", style=DIM)
        return summary

    def _key_hints(self) -> list[tuple[int, str, str]]:
        if self._finished():
            space = "Replay"
        else:
            space = "Resume" if self.paused else "Pause"
        return [
            (3, "Space", space),
            (2, "←", "−10"),
            (2, "→", "+10"),
            (3, "R", "Restart"),
            (1, "^T", "Source" if self._previewing else "Preview"),
            (3, "Q", "Close"),
        ]

    def _keybar_text(self, width: int | None = None) -> Text:
        total_width = self.size.width if width is None else width
        return keybar_line(self._keybar_summary_text(), self._key_hints(), total_width)

    def _update_footer(self, width: int | None = None) -> None:
        self.query_one("#status-left", Static).update(self._status_left_text())
        self.query_one("#status-right", Static).update(self._status_right_text())
        self.query_one("#keybar", Static).update(self._keybar_text(width))

    def _refresh_view(self) -> None:
        self.query_one("#replay-topbar", Static).update(self._topbar_text())
        self.query_one("#replay-title", Static).update(self._title_text())
        self.query_one("#replay-progress", Static).update(self._progress_text())
        self.query_one("#replay-text", Static).update(
            markdown_text(self.replayer.buffer)
        )
        if self._previewing:
            self.query_one("#replay-preview", InkMarkdown).update(
                strip_soul_markup(self.replayer.buffer)
            )
        self._update_footer()
        self._follow_tail()

    def _follow_tail(self) -> None:
        scroll = self.query_one("#replay-scroll", VerticalScroll)
        if scroll.is_vertical_scroll_end:
            self.call_after_refresh(lambda: scroll.scroll_end(animate=False))

    def _apply_mode(self) -> None:
        self.query_one("#replay-text", Static).display = not self._previewing
        self.query_one("#replay-preview", InkMarkdown).display = self._previewing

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
            self.action_restart()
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
        if self._timer is not None:
            self._timer.stop()
        self._timer = None
        self._deadline = None
        self._remaining = None
        self.paused = False
        self.replayer.jump_to(0)
        self._refresh_view()
        scroll = self.query_one("#replay-scroll", VerticalScroll)
        self.call_after_refresh(lambda: scroll.scroll_home(animate=False))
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

    def action_toggle_preview(self) -> None:
        self._previewing = not self._previewing
        self._apply_mode()
        self._refresh_view()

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
        use_ink_scrollbar()
        super().__init__()
        self.note_path = note_path
        self.story = story

    def on_mount(self) -> None:
        self.push_screen(ReplayScreen(self.note_path, self.story, standalone=True))


def run_replay(note_path: Path, story: Story) -> None:
    ReplayApp(note_path, story).run()
