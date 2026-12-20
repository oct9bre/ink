"""Shard's room-by-room reader, opened over Ink notes linked with ``[[links]]``.

Ink owns the notes and reads their wikilinks; Shard owns the movement engine
and the non-linear reading model. This screen joins the two: a transient
``SlideGraph`` is built when Explore opens, rendered in Ink's palette, and
closed back to the editor without touching any note file.

Soul playback stays optional. When ``soul-cli`` is installed the reading
column is a ``SoulStage`` and ``s`` replays the current note with its effects;
without it, or before replaying, the note is shown settled like any Ink reader.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from rich.console import Console
from rich.style import Style
from rich.text import Span, Text
from shard.core.graph import Engine
from shard.core.models import Direction
from shard.tui.soul import (
    PLAYBACK_SPEED,
    SHARD_SOUL_THEME,
    SOUL_AVAILABLE,
    CancelledClock,
    PlaybackCancelled,
    RenderContext,
    SoulOutput,
    SoulStage,
    parse_markdown,
    play_document,
)
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import (
    Horizontal,
    ScrollableContainer,
    Vertical,
    VerticalScroll,
)
from textual.css.query import NoMatches
from textual.events import Resize
from textual.screen import ModalScreen
from textual.widgets import Static

from ..core.config import Config
from ..core.soul_markup import strip_soul_markup
from ..core.vault import note_paths
from .chrome import EXPLORE_BADGE_STYLE, display_path, keybar_line
from .context import format_clock, word_count
from .explore_graph import ExploreGraph, load_explore_graph
from .explore_map import render_map
from .markdown import InkMarkdown
from .scrollbar import use_ink_scrollbar
from .theme import (
    CYAN,
    DIM,
    FAINT,
    GREEN,
    MAGENTA,
    TEXT,
    TEXT_BRIGHT,
    YELLOW,
)

if TYPE_CHECKING:
    from soul.document import Document

LABEL_MAX = 14


def note_name(node_id: str) -> str:
    """A note's stem as a readable trail label."""
    return " ".join(node_id.replace("_", " ").split())


def _clip_label(node_id: str, width: int = 18) -> str:
    name = note_name(node_id)
    if len(name) > width:
        return name[: width - 1].rstrip() + "…"
    return name


def _center(text: Text, width: int) -> Text:
    pad = max(0, width - len(text.plain))
    left = pad // 2
    return Text(" " * left) + text + Text(" " * (pad - left))


def _rjust(text: Text, width: int) -> Text:
    return Text(" " * max(0, width - len(text.plain))) + text


def _ljust(text: Text, width: int) -> Text:
    return text + Text(" " * max(0, width - len(text.plain)))


def _arrow(active: bool, glyph: str) -> Text:
    return Text(glyph, style=f"bold {CYAN}" if active else FAINT)


def _label(engine: Engine, target: str) -> Text:
    name = _clip_label(target, LABEL_MAX)
    text = Text()
    if engine.is_visited(target):
        text.append("● ", style=GREEN)
        text.append(name, style=TEXT)
    else:
        text.append("○ ", style=DIM)
        text.append(name, style=DIM)
    return text


def compass(engine: Engine) -> Text:
    """Three-line spatial compass: up / left ◆ right / down."""
    slide = engine.current_slide
    exits = slide.exits

    def one(direction: Direction, glyph: str) -> Text:
        target = exits.get(direction)
        if not target:
            return _arrow(False, glyph)
        text = Text()
        text.append_text(_arrow(True, glyph))
        text.append("  ")
        text.append_text(_label(engine, target))
        return text

    up = one(Direction.UP, "↑")
    down = one(Direction.DOWN, "↓")
    left_target = exits.get(Direction.LEFT)
    right_target = exits.get(Direction.RIGHT)

    cell = LABEL_MAX + 4
    if left_target:
        left = Text()
        left.append_text(_arrow(True, "←"))
        left.append(" ")
        left.append_text(_label(engine, left_target))
    else:
        left = _arrow(False, "←")
    if right_target:
        right = Text()
        right.append_text(_label(engine, right_target))
        right.append(" ")
        right.append_text(_arrow(True, "→"))
    else:
        right = _arrow(False, "→")

    centre = Text("◆", style=f"bold {MAGENTA}")
    middle = _rjust(left, cell) + Text("   ") + centre + Text("   ") + _ljust(right, cell)
    inner = max(cell * 2 + 7, cell + 3 + len(up.plain), cell + 3 + len(down.plain))
    up_line = Text(" " * (cell + 3)) + up
    down_line = Text(" " * (cell + 3)) + down
    up_line.append(" " * max(0, inner - len(up_line.plain)))
    down_line.append(" " * max(0, inner - len(down_line.plain)))
    lines = [up_line, _center(middle, inner), down_line]
    out = Text()
    for index, line in enumerate(lines):
        if index:
            out.append("\n")
        out.append_text(line)
    return out


def links_line(explore: ExploreGraph, active_id: str) -> Text:
    """Extra links that could not become one of four spatial exits."""
    line = Text()
    extra = explore.overflow.get(active_id, ())
    missing = explore.missing.get(active_id, ())
    if extra:
        line.append("also linked: ", style=DIM)
        shown = extra[:9]
        for index, target in enumerate(shown):
            if index:
                line.append("  ", style=FAINT)
            line.append(f"[{index + 1}]", style=f"bold {CYAN}")
            line.append(" ")
            line.append(_clip_label(target, 22), style=TEXT)
        if len(extra) > len(shown):
            line.append(f"  +{len(extra) - len(shown)} more", style=FAINT)
    if missing:
        if line.plain:
            line.append("   ", style=FAINT)
        line.append("not yet written: ", style=FAINT)
        names = ", ".join(missing[:4])
        if len(missing) > 4:
            names += f" +{len(missing) - 4}"
        line.append(names, style=DIM)
    return line


class ExploreBody(InkMarkdown):
    """Settled Markdown reading area for the current note."""


class ExploreHelpScreen(ModalScreen[None]):
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("escape,question_mark,q", "dismiss", "Close"),
        Binding("ctrl+c", "app.quit", "Quit", show=False, priority=True),
    ]

    def __init__(self, use_soul: bool = False) -> None:
        super().__init__()
        self.use_soul = use_soul

    SECTIONS: ClassVar[list[tuple[str, list[tuple[str, str]]]]] = [
        (
            "Movement",
            [
                ("↑ ↓ ← →  /  h j k l", "move between linked notes"),
                ("b  /  backspace", "go back the way you came"),
                ("r", "restart at the starting note"),
                ("1 … 9", "jump to an extra link under the note"),
            ],
        ),
        (
            "Reading",
            [
                ("PageUp  /  PageDown", "scroll a long note"),
                ("mouse wheel", "scroll a long note"),
            ],
        ),
        (
            "Other",
            [
                ("tab", "map of discovered notes"),
                ("?", "this help"),
                ("q  /  Esc", "return to Ink"),
            ],
        ),
    ]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="explore-help-box"):
            yield Static(self._help_text(), id="explore-help-text")

    def _help_text(self) -> Text:
        sections: list[tuple[str, list[tuple[str, str]]]] = []
        for section, rows in self.SECTIONS:
            rows = list(rows)
            if section == "Reading" and self.use_soul:
                rows.extend(
                    [
                        ("space", "skip the Soul playback"),
                        ("s", "replay this note with Soul"),
                    ]
                )
            sections.append((section, rows))

        text = Text()
        for section, rows in sections:
            if text.plain:
                text.append("\n")
            text.append(section + "\n", style=f"bold {CYAN}")
            for key, description in rows:
                text.append("  ")
                text.append(f"{key:<22}", style=TEXT)
                text.append(description + "\n", style=DIM)
        text.append("\n")
        text.append("●", style=GREEN)
        text.append(" visited   ", style=DIM)
        text.append("○", style=DIM)
        text.append(" not visited   ", style=DIM)
        text.append("◆", style=MAGENTA)
        text.append(" you are here", style=DIM)
        return text

    async def action_dismiss(self, result: None = None) -> None:
        self.dismiss(result)


class ExploreMapScreen(ModalScreen[None]):
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("escape,tab,q", "dismiss", "Close"),
        Binding("ctrl+c", "app.quit", "Quit", show=False, priority=True),
    ]

    def __init__(
        self,
        engine: Engine,
        world_name: str,
        positions: dict[str, tuple[int, int]],
    ) -> None:
        super().__init__()
        self.engine = engine
        self.world_name = world_name
        self.positions = positions

    def _brand(self) -> Text:
        text = Text()
        text.append("map", style=f"bold {MAGENTA}")
        text.append("  ")
        text.append(_clip_label(self.world_name, 24), style=DIM)
        return text

    def _meta(self) -> Text:
        text = Text()
        text.append(
            f"{len(self.engine.visited)}/{len(self.engine.graph.nodes)}",
            style=TEXT,
        )
        text.append(" visited", style=DIM)
        return text

    def _legend(self) -> Text:
        text = Text()
        text.append("●", style=GREEN)
        text.append(" visited", style=DIM)
        text.append("   ")
        text.append("○", style=DIM)
        text.append(" not visited", style=DIM)
        text.append("   ")
        text.append("◆", style=MAGENTA)
        text.append(" here", style=DIM)
        return text

    def _keys(self) -> Text:
        text = Text()
        text.append("tab", style=TEXT)
        text.append(" close", style=DIM)
        return text

    def compose(self) -> ComposeResult:
        with Horizontal(id="explore-map-topbar"):
            yield Static(self._brand(), id="explore-map-brand")
            yield Static(self._meta(), id="explore-map-meta")
        yield Static(id="explore-map-rule-top")
        with ScrollableContainer(id="explore-map-scroll"):
            yield Static(
                render_map(self.engine, self.positions),
                id="explore-map-canvas",
            )
        yield Static(id="explore-map-rule-bottom")
        with Horizontal(id="explore-map-foot"):
            yield Static(self._legend(), id="explore-map-legend")
            yield Static(self._keys(), id="explore-map-keys")

    async def action_dismiss(self, result: None = None) -> None:
        self.dismiss(result)


def _resolve_style(console: Console, name: str) -> Style:
    """Resolve a Soul semantic style, tolerating inline directive names."""
    try:
        return console.get_style(name)
    except Exception:  # noqa: BLE001 - unknown inline tags stay plain text
        return Style()


def _resolve_screen(screen: Text, console: Console) -> Text:
    resolved = Text(screen.plain)
    if screen.style:
        resolved.style = _resolve_style(console, screen.style)
    for span in screen.spans:
        style = _resolve_style(console, span.style) if span.style else Style()
        resolved.spans.append(Span(span.start, span.end, style))
    return resolved


class _ExploreSoulOutput(SoulOutput):
    """SoulOutput whose frames tolerate inline tags without a theme style.

    Soul marks an inline directive such as ``[fade]...[/fade]`` inside a
    paragraph with a ``soul.fade`` span. There is no theme entry for that
    marker (the prose renders without animation), and Shard's own resolver
    raises MissingStyle on it. Resolve unknown styles to plain text instead.
    """

    def _screen(self) -> Text:
        screen = Text()
        lines = list(self.lines)
        if self.current.plain or not lines:
            lines.append(self.current)
        for index, line in enumerate(lines):
            if index:
                screen.append("\n")
            screen.append_text(line)
        return _resolve_screen(screen, self.console)


class _SoulHost:
    """Bridge ``SoulOutput``'s app contract to an ExploreScreen inside any App."""

    def __init__(self, screen: ExploreScreen) -> None:
        self._screen = screen
        self._app = screen.app

    @property
    def generation(self) -> int:
        return self._screen.generation

    def show_output(self, stage: SoulStage, screen: Text, generation: int) -> None:
        self._screen.show_output(stage, screen, generation)

    def call_from_thread(
        self, callback: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        return self._app.call_from_thread(callback, *args, **kwargs)


class ExploreScreen(ModalScreen[None]):
    """A full-screen Shard reader over the current note's linked component."""

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("up,k", "move_up", "Up", show=False, priority=True),
        Binding("down,j", "move_down", "Down", show=False, priority=True),
        Binding("left,h", "move_left", "Left", show=False, priority=True),
        Binding("right,l", "move_right", "Right", show=False, priority=True),
        Binding("pageup", "scroll_up", "Scroll up", show=False),
        Binding("pagedown", "scroll_down", "Scroll down", show=False),
        Binding("b,backspace", "go_back", "Back"),
        Binding("r", "restart", "Restart"),
        Binding("space", "skip", "Skip", show=False, priority=True),
        Binding("s", "replay", "Replay", show=False, priority=True),
        Binding("tab", "map", "Map", show=False, priority=True),
        Binding("question_mark", "help", "Help"),
        Binding("escape,q", "leave", "Back"),
    ]

    def __init__(
        self,
        explore: ExploreGraph,
        world_name: str | None = None,
        *,
        soul: bool | None = None,
        standalone: bool = False,
        notes_dir: Path | None = None,
    ) -> None:
        super().__init__()
        self.explore = explore
        self.engine = Engine(explore.graph)
        self.world_name = world_name or explore.start_id
        self.use_soul = SOUL_AVAILABLE if soul is None else bool(soul and SOUL_AVAILABLE)
        self.standalone = standalone
        self.notes_dir = notes_dir if notes_dir is not None else Config("notes").path
        self._note_paths = note_paths(self.notes_dir)
        self._overflow = False
        self._generation = 0
        self._cancel = threading.Event()
        self._playing = False
        self._played: set[str] = set()
        self._ui_ready = False
        self._last_size: tuple[int, int] | None = None
        self._last_follow = 0.0
        self._soul_error: str | None = None

    # ---- layout ----

    def compose(self) -> ComposeResult:
        with Horizontal(id="explore-topbar"):
            yield Static(id="explore-brand")
            yield Static(id="explore-trail")
        yield Static(id="explore-rule-top")
        with VerticalScroll(id="explore-scroll"):
            if self.use_soul:
                yield SoulStage(id="explore-body", classes="soul-stage")
            else:
                yield ExploreBody(id="explore-body")
        yield Static(id="explore-rule-bottom")
        yield Static(id="explore-links")
        yield Static(id="explore-compass")
        with Vertical(id="footer"):
            with Horizontal(id="status-line"):
                yield Static(Text(""), id="status-left")
                yield Static(Text(""), id="status-right")
            yield Static(Text(""), id="keybar")

    def on_mount(self) -> None:
        self.render_state()

    def on_unmount(self) -> None:
        self._cancel_playback()

    def on_resize(self, event: Resize) -> None:
        if self.use_soul and self._ui_ready:
            size = (self.size.width, self.size.height)
            if size != self._last_size:
                self._last_size = size
                self._cancel_playback()
                self._play_slide(instant=True)
        self.render_chrome(event.size.width)
        self.call_after_refresh(self._after_layout)

    def _after_layout(self) -> None:
        try:
            scroller = self.query_one("#explore-scroll", VerticalScroll)
        except NoMatches:
            return
        self._overflow = scroller.max_scroll_y > 1
        self._render_status()

    # ---- rendering ----

    def render_state(self) -> None:
        if not self._ui_ready:
            self._ui_ready = True
            self._last_size = (self.size.width, self.size.height)
        self.render_chrome()
        if self.use_soul:
            self._start_current_slide()
            return
        self.run_worker(
            self._update_content(self.engine.current_slide.content),
            group="explore-content",
            exclusive=True,
        )

    def render_chrome(self, width: int | None = None) -> None:
        self._render_brand()
        self._render_trail()
        self._render_links()
        self._render_compass()
        self._render_status(width)

    async def _update_content(self, content: str) -> None:
        body = self.query_one("#explore-body")
        if not isinstance(body, ExploreBody):
            return
        await body.update(strip_soul_markup(content))
        scroller = self.query_one("#explore-scroll", VerticalScroll)
        scroller.scroll_home(animate=False)
        self.call_after_refresh(self._after_layout)

    def _render_brand(self) -> None:
        text = Text()
        text.append("explore", style=f"bold {MAGENTA}")
        text.append("  ")
        text.append(_clip_label(self.world_name, 28), style=DIM)
        self.query_one("#explore-brand", Static).update(text)

    def _render_trail(self) -> None:
        path = self.engine.history + [self.engine.active_id]
        names = [_clip_label(node) for node in path]
        hidden = 0
        if len(names) > 4:
            hidden = len(names) - 3
            names = names[-3:]
        text = Text()
        if hidden:
            text.append("…  ", style=DIM)
        for index, name in enumerate(names):
            if index:
                text.append("  ›  ", style=FAINT)
            current = index == len(names) - 1
            text.append(name, style=TEXT_BRIGHT if current else DIM)
        self.query_one("#explore-trail", Static).update(text)

    def _render_links(self) -> None:
        self.query_one("#explore-links", Static).update(
            links_line(self.explore, self.engine.active_id)
        )

    def _render_compass(self) -> None:
        self.query_one("#explore-compass", Static).update(compass(self.engine))

    def _status_left_text(self) -> Text:
        status = Text()
        path = self._note_paths.get(
            self.engine.active_id, self.notes_dir / f"{self.engine.active_id}.md"
        )
        status.append(display_path(path), style=TEXT)
        for part in ("UTF-8", "Markdown"):
            status.append(" ")
            status.append("•", style=FAINT)
            status.append(" ")
            status.append(part, style=DIM)
        status.append(" ")
        status.append("•", style=FAINT)
        status.append(" ")
        try:
            mtime = path.stat().st_mtime
        except OSError:
            status.append("in memory", style=DIM)
        else:
            status.append("saved", style=GREEN)
            status.append(" ")
            status.append(format_clock(mtime), style=DIM)
        return status

    def _status_right_text(self) -> Text:
        total = len(self.engine.graph.nodes)
        seen = len(self.engine.visited)
        depth = len(self.engine.history)
        stats = Text()
        stats.append(f"step {depth}", style=DIM)
        stats.append("  ·  ", style=FAINT)
        stats.append(f"{seen}/{total} visited", style=DIM)
        if self._playing:
            stats.append("  ·  ", style=FAINT)
            stats.append("soul playing", style=YELLOW)
        if self._soul_error:
            stats.append("  ·  ", style=FAINT)
            stats.append("soul error", style=YELLOW)
        if not self.engine.current_slide.exits:
            stats.append("  ·  ", style=FAINT)
            stats.append("end of the path", style=YELLOW)
        if self._overflow:
            stats.append("  ·  ", style=FAINT)
            stats.append("PageDown to scroll", style=YELLOW)
        return stats

    def _keybar_summary_text(self) -> Text:
        summary = Text()
        summary.append(" EXPLORE ", style=EXPLORE_BADGE_STYLE)
        summary.append(" ")
        total = len(self.engine.graph.nodes)
        seen = len(self.engine.visited)
        summary.append(f"{seen}/{total}", style=f"bold {MAGENTA}")
        summary.append(": ", style=FAINT)
        summary.append(f"{self.engine.active_id}.md", style=TEXT)
        summary.append("  ")
        words = word_count(self.engine.current_slide.content)
        summary.append(f"{words} words", style=DIM)
        return summary

    def _key_hints(self) -> list[tuple[int, str, str]]:
        hints: list[tuple[int, str, str]] = []
        if self.use_soul:
            if self._playing:
                hints.append((3, "Space", "Skip"))
            else:
                hints.append((3, "S", "Replay"))
        hints.extend(
            [
                (3, "B", "Back"),
                (3, "Tab", "Map"),
                (2, "R", "Restart"),
                (1, "?", "Help"),
                (4, "Q", "Back"),
            ]
        )
        return hints

    def _keybar_text(self, width: int | None = None) -> Text:
        total_width = self.size.width if width is None else width
        return keybar_line(self._keybar_summary_text(), self._key_hints(), total_width)

    def _render_status(self, width: int | None = None) -> None:
        self.query_one("#status-left", Static).update(self._status_left_text())
        self.query_one("#status-right", Static).update(self._status_right_text())
        self.query_one("#keybar", Static).update(self._keybar_text(width))

    # ---- Soul playback (on demand) ----

    @property
    def generation(self) -> int:
        return self._generation

    @property
    def playing(self) -> bool:
        return self._playing

    def _cancel_playback(self) -> None:
        self._cancel.set()
        self._generation += 1
        self._cancel = threading.Event()
        self._playing = False

    def _warn(self, message: str) -> None:
        self._soul_error = message

    def show_output(self, stage: SoulStage, screen: Text, generation: int) -> None:
        """Paint an output frame only if its playback is still current."""
        if generation != self._generation:
            return
        # SoulStage.show(..., follow=True) asks the running App for
        # follow_output(); Explore is a screen inside Ink or ExploreApp, so
        # follow from here where the scroller lives.
        stage.show(screen)
        if self._playing:
            self.follow_output()

    def _start_current_slide(self) -> None:
        # Exploration stays quiet: the note is already legible on arrival.
        # Pressing `s` replays it with Soul's effects on demand.
        self._played.add(self.engine.active_id)
        self._play_slide(instant=True)

    def _show_fallback(self, content: str, message: str) -> None:
        stage = self.query_one("#explore-body", SoulStage)
        screen = Text()
        screen.append("Soul could not play this note.\n", style=YELLOW)
        screen.append(f"{message}\n\n", style=DIM)
        screen.append(strip_soul_markup(content), style=TEXT)
        stage.show(screen)
        self._soul_error = message
        self._playing = False
        self._render_status()
        self.call_after_refresh(self._scroll_home)
        self.call_after_refresh(self._after_layout)

    def _play_slide(self, *, instant: bool) -> None:
        assert SHARD_SOUL_THEME is not None
        self._cancel_playback()
        self._soul_error = None
        generation = self._generation
        stage = self.query_one("#explore-body", SoulStage)
        console = Console(
            width=stage.content_width,
            force_terminal=False,
            color_system="truecolor",
            theme=SHARD_SOUL_THEME.rich_theme(),
            highlight=False,
        )
        content = self.engine.current_slide.content
        try:
            document = parse_markdown(content)
        except Exception as exc:  # noqa: BLE001 - malformed notes stay readable
            self._show_fallback(content, str(exc))
            return

        host = _SoulHost(self)
        output = _ExploreSoulOutput(host, stage, console, generation)
        context = RenderContext(
            output=output,
            theme=SHARD_SOUL_THEME,
            clock=CancelledClock(self._cancel),
            instant=instant,
            speed=PLAYBACK_SPEED,
            fps=30,
            warn=self._warn,
        )

        if instant:
            try:
                play_document(document, context)
            except PlaybackCancelled:
                pass
            except Exception as exc:  # noqa: BLE001 - fall back to plain prose
                self._show_fallback(content, str(exc))
                return
            self._playing = False
            self._render_status()
            self.call_after_refresh(self._scroll_home)
            self.call_after_refresh(self._after_layout)
            return

        self._playing = True
        self._render_status()
        self.run_worker(
            lambda: self._run_playback(document, context, generation, host),
            thread=True,
            group="explore-soul-playback",
            exclusive=True,
        )

    def _run_playback(
        self,
        document: Document,
        context: RenderContext,
        generation: int,
        host: _SoulHost,
    ) -> None:
        try:
            play_document(document, context)
        except PlaybackCancelled:
            return
        except Exception as exc:  # noqa: BLE001 - a bad effect must not kill Ink
            try:
                host.call_from_thread(self._playback_failed, str(exc), generation)
            except Exception:  # noqa: BLE001 - the app may be closing
                return
            return
        if generation == host.generation:
            try:
                host.call_from_thread(self._finish_playback, generation)
            except Exception:  # noqa: BLE001 - the app may be closing
                return

    def _playback_failed(self, message: str, generation: int) -> None:
        if generation != self._generation:
            return
        self._show_fallback(self.engine.current_slide.content, message)

    def _finish_playback(self, generation: int) -> None:
        if generation != self._generation:
            return
        self._playing = False
        self._render_status()
        self.call_after_refresh(self._after_layout)

    def follow_output(self) -> None:
        now = time.monotonic()
        if now - self._last_follow < 0.08:
            return
        self._last_follow = now
        self.call_after_refresh(self._scroll_end)

    def _scroll_end(self) -> None:
        try:
            self.query_one("#explore-scroll", VerticalScroll).scroll_end(
                animate=False
            )
        except NoMatches:
            return

    def _scroll_home(self) -> None:
        try:
            self.query_one("#explore-scroll", VerticalScroll).scroll_home(
                animate=False
            )
        except NoMatches:
            return

    def _settle(self) -> None:
        if self._playing:
            self._cancel_playback()
            self._play_slide(instant=True)

    # ---- actions ----

    def _is_active(self) -> bool:
        return self.app.screen is self

    def _try_move(self, direction: Direction) -> None:
        if not self._is_active():
            return
        if self.use_soul:
            if self.engine.current_slide.get_exit(direction) is None:
                return
            self._cancel_playback()
        if self.engine.navigate(direction):
            self.render_state()

    def action_move_up(self) -> None:
        self._try_move(Direction.UP)

    def action_move_down(self) -> None:
        self._try_move(Direction.DOWN)

    def action_move_left(self) -> None:
        self._try_move(Direction.LEFT)

    def action_move_right(self) -> None:
        self._try_move(Direction.RIGHT)

    def action_go_back(self) -> None:
        if not self._is_active() or not self.engine.history:
            return
        if self.use_soul:
            self._cancel_playback()
        self.engine.back()
        self.render_state()

    def action_restart(self) -> None:
        if not self._is_active():
            return
        if self.use_soul:
            self._cancel_playback()
            self._played.clear()
        self.engine.restart()
        self.render_state()

    def _page(self, *, up: bool) -> None:
        try:
            scroller = self.query_one("#explore-scroll", VerticalScroll)
        except NoMatches:
            return
        if up:
            scroller.scroll_page_up()
        else:
            scroller.scroll_page_down()

    def action_scroll_up(self) -> None:
        if not self._is_active():
            return
        if self._playing:
            self._settle()
            self.call_after_refresh(lambda: self._page(up=True))
            return
        self._page(up=True)

    def action_scroll_down(self) -> None:
        if not self._is_active():
            return
        if self._playing:
            self._settle()
            self.call_after_refresh(lambda: self._page(up=False))
            return
        self._page(up=False)

    def action_skip(self) -> None:
        if not self._is_active() or not self._playing:
            return
        self._cancel_playback()
        self._play_slide(instant=True)

    def action_replay(self) -> None:
        if not self._is_active() or not self.use_soul:
            return
        self._cancel_playback()
        self._play_slide(instant=False)

    def action_help(self) -> None:
        if not self._is_active():
            return
        self._settle()
        self.app.push_screen(ExploreHelpScreen(use_soul=self.use_soul))

    def action_map(self) -> None:
        if self.app.screen is not self:
            return
        self._settle()
        self.app.push_screen(
            ExploreMapScreen(self.engine, self.world_name, self.explore.positions)
        )

    def action_leave(self) -> None:
        if not self._is_active():
            return
        self._cancel_playback()
        if self.standalone:
            self.app.exit()
        else:
            self.dismiss(None)

    def on_key(self, event) -> None:
        if not self._is_active():
            return
        if len(event.key) == 1 and event.key in "123456789":
            index = int(event.key) - 1
            extra = self.explore.overflow.get(self.engine.active_id, ())
            if index < len(extra):
                event.stop()
                target = extra[index]
                self._cancel_playback()
                self.engine.history.append(self.engine.active_id)
                self.engine.active_id = target
                self.engine.visited.add(target)
                self.render_state()


class ExploreApp(App[None]):
    """Standalone Explore window, used by ``ink explore``."""

    CSS_PATH = "tui.tcss"
    TITLE = "Ink Explore"

    def __init__(
        self,
        explore: ExploreGraph,
        world_name: str | None = None,
        *,
        soul: bool | None = None,
        notes_dir: Path | None = None,
    ) -> None:
        use_ink_scrollbar()
        super().__init__()
        self.explore = explore
        self.world_name = world_name or explore.start_id
        self.soul = soul
        self.notes_dir = notes_dir

    def on_mount(self) -> None:
        self.push_screen(
            ExploreScreen(
                self.explore,
                self.world_name,
                soul=self.soul,
                standalone=True,
                notes_dir=self.notes_dir,
            )
        )


def run_explore(
    notes_dir: Path,
    start_id: str,
    *,
    soul: bool | None = None,
) -> None:
    """Open Explore on ``start_id`` from the shell."""
    explore = load_explore_graph(notes_dir, start_id)
    ExploreApp(explore, start_id, soul=soul, notes_dir=notes_dir).run()
