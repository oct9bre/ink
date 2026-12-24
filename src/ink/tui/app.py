"""Ink's terminal writing space.

Three panes: a sidebar of notes with search and tags, the ``TextArea`` editor
whose every change is fed to a Recho recorder (see ``echo.py``), and a context
pane with metadata, links and the outline. Saving writes the Markdown note and
its ``.story`` sidecar beside it. Replay opens ``ReplayScreen``.
"""

from __future__ import annotations

import difflib
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import ClassVar

from rich.style import Style
from rich.text import Text
from shard.core.markup import strip_soul_markup
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import (
    Container,
    Horizontal,
    Vertical,
    VerticalScroll,
)
from textual.events import MouseDown, MouseMove, MouseUp, Resize
from textual.screen import ModalScreen, Screen
from textual.widget import Widget
from textual.widgets import Input, Label, ListItem, ListView, Static, TextArea
from textual.widgets.text_area import TextAreaTheme

from ..core import share as share_core
from ..core.config import Config
from ..core.models import Note
from ..core.storage import Storage, atomic_write_text
from ..core.utils import compact_path, elide_middle
from ..core.vault import iter_notes, note_filename, start_note
from .chrome import (
    GUEST_BADGE_STYLE,
    NORMAL_BADGE_STYLE,
    SHARED_BADGE_STYLE,
    fitted_key_hints,
    ink_version,
    keybar_line,
)
from .context import (
    extract_headings,
    extract_links,
    extract_tags,
    format_clock,
    format_note_date,
    format_note_time,
    word_count,
)
from .echo import Session, open_session, record_change, save_session
from .graph import link_graph
from .highlight import MARKDOWN_STYLES, MarkdownTextArea
from .markdown import InkMarkdown, PreviewMarkdown
from .presence import PresenceRoom
from .scrollbar import use_ink_scrollbar
from .theme import (
    BG,
    BLUE,
    CURSOR_LINE,
    CYAN,
    DIM,
    EDITOR_BG,
    FAINT,
    GREEN,
    KEY,
    MAGENTA,
    ORANGE,
    PURPLE,
    RED,
    SELECTION_BG,
    TEXT,
    TEXT_BRIGHT,
    YELLOW,
    tag_chip,
)

INK_TEXTAREA_THEME = TextAreaTheme(
    name="ink",
    base_style=Style(color=TEXT, bgcolor=EDITOR_BG),
    gutter_style=Style(color=FAINT, bgcolor=EDITOR_BG),
    cursor_style=Style(color=EDITOR_BG, bgcolor=CYAN),
    cursor_line_style=Style(bgcolor=CURSOR_LINE),
    cursor_line_gutter_style=Style(color=DIM, bgcolor=CURSOR_LINE),
    bracket_matching_style=Style(bold=True, color=YELLOW),
    selection_style=Style(color=TEXT_BRIGHT, bgcolor=SELECTION_BG),
    syntax_styles=dict(MARKDOWN_STYLES),
)

#: Zen drops the editor card, so its theme uses the page background.
INK_ZEN_TEXTAREA_THEME = TextAreaTheme(
    name="ink-zen",
    base_style=Style(color=TEXT, bgcolor=BG),
    gutter_style=Style(color=FAINT, bgcolor=BG),
    cursor_style=Style(color=BG, bgcolor=CYAN),
    # No cursor-line band in zen: the live paragraph is already the highlight.
    cursor_line_style=Style(bgcolor=BG),
    cursor_line_gutter_style=Style(color=FAINT, bgcolor=BG),
    bracket_matching_style=Style(bold=True, color=YELLOW),
    selection_style=Style(color=TEXT_BRIGHT, bgcolor=SELECTION_BG),
    syntax_styles=dict(MARKDOWN_STYLES),
)

#: Seconds allowed between two Escapes to leave zen (VS Code's double-Esc).
ZEN_ESCAPE_SECONDS = 1.2


def _index_to_location(text: str, index: int) -> tuple[int, int]:
    index = max(0, min(index, len(text)))
    row = text.count("\n", 0, index)
    line_start = text.rfind("\n", 0, index) + 1
    return row, index - line_start


def _map_index(old: str, new: str, index: int) -> int:
    """Carry a cursor index across a remote change without jumping to the end."""
    if old == new:
        return max(0, min(index, len(new)))
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    delta = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            if index <= i2:
                return max(0, min(j1 + (index - i1), len(new)))
            continue
        if index < i1:
            return max(0, min(index + delta, len(new)))
        if tag == "insert":
            if index <= i1:
                return max(0, min(index + delta, len(new)))
            delta += j2 - j1
            continue
        removed = i2 - i1
        added = j2 - j1
        if index <= i2:
            offset = index - i1
            if tag == "replace":
                return max(0, min(j1 + min(offset, added), len(new)))
            return max(0, min(j1, len(new)))
        delta += added - removed
    return max(0, min(index + delta, len(new)))


class InkInput(Input):
    """Input with Ctrl+C copying a selection, or quitting when there is none."""

    BINDINGS: ClassVar[list[Binding]] = [
        *[binding for binding in Input.BINDINGS if binding.action != "copy"],
        Binding("ctrl+c", "copy_or_quit", "Copy", show=False),
        Binding("super+c,ctrl+shift+c", "copy", "Copy", show=False),
    ]

    async def action_copy_or_quit(self) -> None:
        if self.selected_text:
            self.action_copy()
            return
        await self.app.action_quit()


class CommandPalette(ModalScreen[str | None]):
    """A small menu of the actions that matter, reachable from the keyboard."""

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("ctrl+c", "app.quit", "Quit", show=False),
    ]

    COMMANDS: ClassVar[list[tuple[str, str]]] = [
        ("new", "New note"),
        ("save", "Save note"),
        ("replay", "Replay note"),
        ("preview", "Toggle preview"),
        ("zen", "Zen mode"),
        ("explore", "Explore links"),
        ("share", "Share note"),
        ("sidebar", "Toggle sidebar"),
        ("help", "Help"),
        ("quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        with Container(id="palette-container"):
            yield Label("Commands")
            yield ListView(
                *(ListItem(Label(label, markup=False)) for _, label in self.COMMANDS),
                id="palette-list",
            )

    def on_mount(self) -> None:
        self.query_one("#palette-list", ListView).focus()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        event.stop()
        self.dismiss(self.COMMANDS[event.index][0])

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)


class InkHelpScreen(ModalScreen[None]):
    """The key map for the writing screen, in Ink's quiet modal style."""

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("escape,question_mark,q,f1", "dismiss", "Close"),
        Binding("ctrl+c", "app.quit", "Quit", show=False, priority=True),
    ]

    SECTIONS: ClassVar[list[tuple[str, list[tuple[str, str]]]]] = [
        (
            "Writing",
            [
                ("Ctrl+N", "new note"),
                ("Ctrl+S", "save note and recording"),
                ("Ctrl+Shift+C", "copy selected text"),
                ("Ctrl+C", "copy selection (quits when none)"),
                ("Ctrl+T", "toggle rendered preview"),
                ("Alt+Z", "zen mode (Esc Esc to leave)"),
                ("Ctrl+R", "replay how the note was written"),
                ("Ctrl+G", "explore linked notes"),
            ],
        ),
        (
            "Notes",
            [
                ("Ctrl+F", "search notes"),
                ("Ctrl+B", "toggle sidebar"),
            ],
        ),
        (
            "Other",
            [
                ("Esc  /  Ctrl+P", "command menu"),
                ("F1", "this help"),
                ("Ctrl+C  /  Ctrl+Q", "quit when nothing is selected (saves changes)"),
            ],
        ),
    ]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id="ink-help-box"):
            yield Static(self._help_text(), id="ink-help-text")

    def _help_text(self) -> Text:
        text = Text()
        for section, rows in self.SECTIONS:
            if text.plain:
                text.append("\n")
            text.append(section + "\n", style=f"bold {CYAN}")
            for key, description in rows:
                text.append("  ")
                text.append(f"{key:<22}", style=TEXT)
                text.append(description + "\n", style=DIM)
        return text

    async def action_dismiss(self, result: None = None) -> None:
        self.dismiss(result)


class NewNoteScreen(ModalScreen[str | None]):
    """Ask for a title, then hand it back to the app to create and open."""

    def compose(self) -> ComposeResult:
        with Container(id="new-note-container"):
            yield Label("New note")
            yield InkInput(placeholder="Title", id="new-note-title")

    def on_mount(self) -> None:
        self.query_one("#new-note-title", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        title = event.value.strip()
        self.dismiss(title or None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.dismiss(None)


@dataclass(frozen=True)
class ShareChoice:
    """What the share dialog asks for: a name, and host or join."""

    mode: str
    name: str
    address: str | None = None


class ShareScreen(ModalScreen[ShareChoice | None]):
    """Ask who you are and whether to open a room or join one.

    The first time no name has been configured (via ``--name`` or an earlier
    dialog) the focus starts in the name field; afterwards it starts on the
    host/join choices.
    """

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("escape", "dismiss", "Close"),
        Binding("ctrl+c", "app.quit", "Quit", show=False),
    ]

    def __init__(self, *, name: str, name_configured: bool) -> None:
        super().__init__()
        self.initial_name = name
        self.name_configured = name_configured

    def compose(self) -> ComposeResult:
        with Container(id="share-container"):
            yield Label("Share this note", id="share-title", markup=False)
            yield Label("Your name", classes="share-label", markup=False)
            yield InkInput(
                value=self.initial_name,
                placeholder="Your name",
                id="share-name",
            )
            yield Label("Room", classes="share-label", markup=False)
            yield ListView(
                ListItem(
                    Label(
                        "Host this note — open a room for someone to join",
                        markup=False,
                    )
                ),
                ListItem(
                    Label(
                        "Join a room — enter the host's address",
                        markup=False,
                    )
                ),
                id="share-choices",
            )
            yield Label(
                "Address (for Join)", classes="share-label", markup=False
            )
            yield InkInput(
                placeholder="192.168.1.20:4747",
                id="share-address",
            )
            yield Static(Text(""), id="share-hint")

    def on_mount(self) -> None:
        if self.name_configured:
            choices = self.query_one("#share-choices", ListView)
            choices.index = 0
            choices.focus()
        else:
            name_input = self.query_one("#share-name", Input)
            name_input.focus()

    def _chosen_name(self) -> str | None:
        name_input = self.query_one("#share-name", Input)
        name = " ".join(name_input.value.split()).strip()
        if not name:
            self._hint("Enter your name first — people see it beside your cursor.")
            name_input.focus()
            return None
        return name

    def _hint(self, message: str) -> None:
        self.query_one("#share-hint", Static).update(Text(message, style=DIM))

    def _choose(self, mode: str) -> None:
        name = self._chosen_name()
        if name is None:
            return
        if mode == "host":
            share_core.save_name(name)
            self.dismiss(ShareChoice(mode="host", name=name))
            return
        address_input = self.query_one("#share-address", Input)
        address = address_input.value.strip()
        if not address:
            self._hint("Enter the host's address, for example 192.168.1.20:4747.")
            address_input.focus()
            return
        share_core.save_name(name)
        self.dismiss(ShareChoice(mode="join", name=name, address=address))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if event.input.id == "share-name":
            choices = self.query_one("#share-choices", ListView)
            choices.index = 0
            choices.focus()
        elif event.input.id == "share-address":
            self._choose("join")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        event.stop()
        self._choose("host" if event.index == 0 else "join")

    def action_dismiss(self, result: None = None) -> None:
        self.dismiss(None)


class SidebarHandle(Widget):
    """A draggable divider that sets the sidebar width.

    The handle captures the mouse for the duration of the drag so a pointer
    that wanders past the 1-column divider keeps resizing instead of jumping.
    ``Widget.capture_mouse()``/``release_mouse()`` are the Textual 8 API;
    ``App`` only has ``capture_mouse(widget)`` and no ``release_mouse``.
    """

    def render(self) -> str:
        return "│"

    def on_mouse_down(self, event: MouseDown) -> None:
        if event.button != 1:
            return
        event.stop()
        self.capture_mouse()

    def on_mouse_move(self, event: MouseMove) -> None:
        if self.app.mouse_captured is not self or event.screen_x is None:
            return
        sidebar = self.app.query_one("#sidebar")
        width = round(event.screen_x) - sidebar.region.x
        sidebar.styles.width = max(10, min(80, width))

    def on_mouse_up(self, event: MouseUp) -> None:
        if self.app.mouse_captured is not self:
            return
        event.stop()
        self.release_mouse()


class InkMainScreen(Screen):
    """The base writing screen.

    Search consumes Escape first (clear, then leave the box); anywhere else
    Escape opens the command menu. A base-screen handler, not an app-level
    one, so closing a modal with Escape cannot bubble back into a reopen.
    """

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("ctrl+c", "app.quit", "Quit", show=False),
    ]

    def on_key(self, event) -> None:
        if event.key != "escape":
            return
        if self.app._zen:
            event.stop()
            self.app._zen_escape()
            return
        search = self.query_one("#note-search", Input)
        if self.focused is search:
            event.stop()
            if search.value:
                search.value = ""
            elif self.app._previewing:
                self.query_one("#preview", InkMarkdown).focus()
            else:
                self.query_one("#editor", TextArea).focus()
            return
        event.stop()
        self.app.action_show_palette()


class InkTUI(App):
    """The Ink writing TUI."""

    CSS_PATH = "tui.tcss"
    TITLE = "Ink"
    # We bring our own palette on ctrl+p; don't let Textual's shadow it.
    ENABLE_COMMAND_PALETTE = False

    BINDINGS: ClassVar[list[Binding]] = [
        Binding("ctrl+b", "toggle_sidebar", "Sidebar"),
        Binding("ctrl+f", "focus_search", "Search"),
        Binding("ctrl+n", "new_note", "New"),
        Binding("ctrl+s", "save_note", "Save"),
        Binding("ctrl+r", "replay_note", "Replay"),
        Binding("ctrl+t", "toggle_preview", "Preview"),
        Binding("alt+z", "toggle_zen", "Zen"),
        Binding("ctrl+g", "explore_note", "Explore"),
        Binding("ctrl+p", "show_palette", "Commands"),
        Binding("f1", "help", "Help"),
        Binding("f2", "share_key", "Share", show=False),
        Binding("ctrl+c", "quit", "Quit", show=False),
        Binding("ctrl+q", "quit", "Quit"),
    ]

    def __init__(
        self,
        initial_note: Path | None = None,
        root: Path | None = None,
        *,
        share_note: Path | None = None,
        share_port: int | None = None,
        share_bind: str = "0.0.0.0",
        share_name: str | None = None,
        join_address: str | None = None,
    ) -> None:
        use_ink_scrollbar()
        super().__init__()
        self.initial_note = initial_note
        # None keeps Ink's own flat notes space. A root opens somebody else's
        # directory as a vault: recursive, read as-is, never converted.
        self.root = root if root is not None else Config("notes").path
        self.vault_mode = root is not None
        self.notes: list[Path] = []
        self.visible_notes: list[Path] = []
        self.session: Session | None = None
        self.current_path: Path | None = None
        self._saved_text = ""
        self._saved_events = 0
        self._search_query = ""
        self._note_text: dict[Path, str] = {}
        self._note_tags: dict[Path, list[str]] = {}
        self._previewing = False
        self._zen = False
        self._zen_escape_at: float | None = None
        self.share_note = share_note
        self.share_port = share_port
        self.share_bind = share_bind
        saved_name = share_core.load_saved_name()
        self._share_name_configured = bool(share_name or saved_name)
        self.share_name = (
            share_name or saved_name or share_core.default_writer_name()
        )
        self.join_address = join_address
        self.room: PresenceRoom | None = None
        self._shared_mode = share_note is not None or join_address is not None
        self._launched_for_share = self._shared_mode
        self._shared_error: str | None = None
        self._updating_room = False
        self._synced_editor_text = ""
        self._closing_room = False
        self._return_note: Path | None = None

    def get_default_screen(self) -> Screen:
        return InkMainScreen(id="_default")

    # --- layout ---------------------------------------------------------

    def compose(self) -> ComposeResult:
        self._scan_notes()

        yield Static(Text(""), id="topbar")
        with Horizontal(id="main-panes"):
            with Container(id="sidebar"):
                yield Label(
                    Text.assemble(("▤ ", FAINT), ("NOTES", f"bold {DIM}")),
                    classes="panel-title",
                )
                yield InkInput(
                    placeholder="search notes...  [ctrl+f]",
                    id="note-search",
                )
                yield ListView(
                    *(self._note_item(path, datetime.now()) for path in self.notes),
                    id="note-list",
                )
                yield Static(Text(""), id="tag-panel")
            yield SidebarHandle()
            with Vertical(id="work_area"):
                yield Label(Text(""), id="note-title")
                yield MarkdownTextArea(
                    id="editor",
                    soft_wrap=True,
                    placeholder="Press Ctrl+N to start a note, or pick one on the left.",
                )
                yield PreviewMarkdown("", id="preview")
            with Vertical(id="right-panel"):
                yield Static(Text(""), id="meta-content")
                with VerticalScroll(id="links-window"):
                    yield Static(Text(""), id="links-content")
                with VerticalScroll(id="outline-window"):
                    yield Static(Text(""), id="outline-content")
        with Vertical(id="footer"):
            with Horizontal(id="status-line"):
                yield Static(Text(""), id="status-left")
                yield Static(Text(""), id="status-right")
            yield Static(Text(""), id="keybar")

    async def on_mount(self) -> None:
        editor = self.query_one("#editor", TextArea)
        editor.register_theme(INK_TEXTAREA_THEME)
        editor.register_theme(INK_ZEN_TEXTAREA_THEME)
        editor.theme = "ink"
        self.query_one("#preview", InkMarkdown).display = False
        if self.join_address is not None or self.share_note is not None:
            self._enter_shared_layout()
            if self.join_address is not None:
                await self._start_guest_room(self.join_address)
            elif self.share_note is not None:
                await self._start_shared_note(self.share_note)
            self.visible_notes = []
            self._update_chrome()
            self._update_panel_visibility()
            return
        if self.notes:
            target = self.notes[0]
            if self.vault_mode:
                target = start_note(self.root) or target
            if self.initial_note is not None:
                initial = next(
                    (
                        path
                        for path in self.notes
                        if path.resolve() == self.initial_note.resolve()
                    ),
                    None,
                )
                if initial is not None:
                    target = initial
            list_view = self.query_one("#note-list", ListView)
            list_view.index = self.notes.index(target)
            self.load_note(target)
        else:
            editor.disabled = True
        self.visible_notes = [path for path in self.notes if self._matches(path)]
        self._update_chrome()
        self._update_tag_panel()
        self._update_panel_visibility()

    # --- notes and their context ---------------------------------------

    def _scan_notes(self) -> None:
        if self.vault_mode:
            paths = iter_notes(self.root)
        else:
            directory = self.root
            paths = (
                sorted(
                    directory.glob("*.md"),
                    key=lambda path: path.stat().st_mtime,
                    reverse=True,
                )
                if directory.exists()
                else []
            )
        self.notes = paths
        if self.initial_note is not None:
            try:
                initial = self.initial_note.resolve()
            except OSError:
                initial = self.initial_note
            if initial.is_file() and not any(
                path.resolve() == initial for path in self.notes
            ):
                # An explicitly opened file may be a plain-text note without
                # a .md suffix; keep it first in the list so it is selectable.
                self.notes.insert(0, initial)
        self._note_text = {}
        self._note_tags = {}
        for path in self.notes:
            self._cache_note(path)

    def _cache_note(self, path: Path, text: str | None = None) -> None:
        if text is None:
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                text = ""
        self._note_text[path] = text
        self._note_tags[path] = extract_tags(text)

    def _vault_folder(self, path: Path) -> str:
        """The folder a vault note sits in, relative to the vault root."""
        try:
            relative = path.relative_to(self.root)
        except ValueError:
            return ""
        folder = " / ".join(relative.parts[:-1])
        if len(folder) > 22:
            folder = folder[:21].rstrip() + "…"
        return folder

    def _note_meta(self, path: Path, now: datetime | None = None) -> Text:
        meta = Text()
        folder = self._vault_folder(path) if self.vault_mode else ""
        when = ""
        if not folder:
            try:
                when = format_note_time(path.stat().st_mtime, now)
            except OSError:
                when = ""
        label = folder or when
        if label:
            meta.append(label, style=DIM)
        tags = self._note_tags.get(path, [])[: 1 if folder else 2]
        if label and tags:
            meta.append("  ")
        for index, tag in enumerate(tags):
            if index:
                meta.append(" ")
            meta.append(f" #{tag} ", style=tag_chip(tag))
        return meta

    def _note_item(self, path: Path, now: datetime | None = None) -> ListItem:
        return ListItem(
            Vertical(
                Horizontal(
                    Label("▸", classes="note-icon", markup=False),
                    Label(path.stem, classes="note-name", markup=False),
                    classes="note-row",
                ),
                Static(self._note_meta(path, now), classes="note-meta"),
                classes="note-body",
            )
        )

    def _matches(self, path: Path) -> bool:
        terms = self._search_query.casefold().split()
        if not terms:
            return True
        haystack = "\n".join(
            [
                path.stem,
                " ".join(self._note_tags.get(path, [])),
                self._note_text.get(path, ""),
            ]
        ).casefold()
        return all(term in haystack for term in terms)

    def _rebuild_note_list(self, select_path: Path | None = None) -> None:
        list_view = self.query_one("#note-list", ListView)
        list_view.clear()
        self.visible_notes = [path for path in self.notes if self._matches(path)]
        now = datetime.now()
        if self.visible_notes:
            list_view.extend(
                [self._note_item(path, now) for path in self.visible_notes]
            )
        if select_path in self.visible_notes:
            list_view.index = self.visible_notes.index(select_path)
        elif self.visible_notes:
            list_view.index = 0

    def _sync_list_selection(self) -> None:
        if self.current_path not in self.visible_notes:
            return
        list_view = self.query_one("#note-list", ListView)
        index = self.visible_notes.index(self.current_path)
        if list_view.index != index:
            list_view.index = index

    # --- rendering ------------------------------------------------------

    def _update_chrome(self) -> None:
        self.query_one("#topbar", Static).update(self._topbar_text())
        self._update_footer()
        title = Text()
        title.append("▸ ", style=FAINT)
        if self._shared_mode:
            name = elide_middle(self._shared_note_name(), 64)
            title.append(name, style=f"bold {TEXT}")
        elif self.current_path is None:
            title.append("no note", style=DIM)
        else:
            color = YELLOW if self._is_dirty() else TEXT
            name = elide_middle(self.current_path.name, 64)
            title.append(name, style=f"bold {color}")
        self.query_one("#note-title", Label).update(title)
        if not self._shared_mode:
            self._update_right_panel()

    def _shared_is_guest(self) -> bool:
        if self.room is not None:
            return self.room.mode == "guest"
        return self.join_address is not None

    def _shared_accent(self) -> str:
        """Cyan when hosting, purple when writing in someone else's room."""
        return PURPLE if self._shared_is_guest() else CYAN

    def _shared_topbar_text(self) -> Text:
        bar = Text()
        accent = self._shared_accent()
        bar.append("✎ ", style=f"bold {BLUE}")
        bar.append("ink", style=f"bold {BLUE}")
        bar.append(f" v{ink_version()}", style=DIM)
        bar.append("   ")
        bar.append("shared", style=f"bold {accent}")
        bar.append("   ")
        if self._shared_error is not None:
            bar.append(self._shared_error, style=f"bold {RED}")
            return bar
        name = elide_middle(self._shared_note_name(), 48)
        bar.append(name, style=TEXT)
        bar.append("   ")
        if self.room is None or not self.room.connected:
            bar.append("◦ disconnected", style=f"bold {RED}")
            return bar
        others = self.room.others()
        if others:
            bar.append("◦ ", style=others[0][1])
            for index, (participant, color) in enumerate(others):
                if index:
                    bar.append(", ", style=DIM)
                bar.append(participant.name, style=color)
                if participant.veil:
                    bar.append(" (veiled)", style=DIM)
        else:
            bar.append("◦ waiting", style=DIM)
        if self.room.veiled:
            bar.append("   ·   veiled", style=YELLOW)
        if self.room.invite and not others:
            bar.append("   ·   ", style=FAINT)
            bar.append(self.room.invite, style=f"bold {accent}")
        return bar

    def _topbar_text(self) -> Text:
        if self._shared_mode:
            return self._shared_topbar_text()
        bar = Text()
        bar.append("✎ ", style=f"bold {BLUE}")
        bar.append("ink", style=f"bold {BLUE}")
        bar.append(f" v{ink_version()}", style=DIM)
        bar.append("   ")
        bar.append(compact_path(self.root, 96), style=TEXT)
        bar.append("   ")
        if self.session is None or self.current_path is None:
            bar.append("● no note", style=DIM)
        elif self._is_dirty():
            bar.append("● edited", style=YELLOW)
        else:
            bar.append("● saved", style=GREEN)
        return bar

    def _update_footer(self, width: int | None = None) -> None:
        self.query_one("#status-left", Static).update(self._status_left_text())
        self.query_one("#status-right", Static).update(self._status_right_text())
        self.query_one("#keybar", Static).update(self._keybar_text(width))

    def _update_status_right(self) -> None:
        self.query_one("#status-right", Static).update(self._status_right_text())

    def _status_left_text(self) -> Text:
        if self._shared_mode:
            return self._shared_status_left_text()
        status = Text()
        path = self.current_path
        if path is None:
            status.append("no note open", style=DIM)
            return status

        status.append(compact_path(path, 96), style=TEXT)
        for part in ("UTF-8", "Markdown"):
            status.append(" ")
            status.append("•", style=FAINT)
            status.append(" ")
            status.append(part, style=DIM)
        status.append(" ")
        status.append("•", style=FAINT)
        status.append(" ")

        if self.session is None:
            status.append("no note", style=DIM)
        elif self._is_dirty():
            status.append("edited", style=YELLOW)
        elif not path.exists():
            status.append("unsaved", style=YELLOW)
        else:
            status.append("saved", style=GREEN)
            status.append(" ", style="")
            try:
                mtime = path.stat().st_mtime
            except OSError:
                status.append("just now", style=DIM)
            else:
                status.append(format_clock(mtime), style=DIM)
        return status

    def _shared_status_left_text(self) -> Text:
        status = Text()
        accent = self._shared_accent()
        if self._shared_error is not None:
            status.append("shared room unavailable", style=DIM)
            return status
        room = self.room
        if room is None:
            status.append("connecting", style=DIM)
            return status
        name = elide_middle(room.note_name or "shared note", 56)
        status.append(name, style=TEXT)
        status.append(" ")
        status.append("•", style=FAINT)
        status.append(" ")
        status.append("shared", style=accent)
        status.append(" ")
        status.append("•", style=FAINT)
        status.append(" ")
        if not room.connected:
            status.append("disconnected", style=f"bold {RED}")
            if room.mode == "guest":
                status.append(
                    " — this note is not saved here", style=DIM
                )
        elif room.mode == "guest":
            status.append("guest", style=f"bold {accent}")
        elif room.veiled:
            status.append("veiled", style=YELLOW)
        else:
            status.append("host", style=DIM)
        return status

    def _status_right_text(self) -> Text:
        status = Text()
        line = column = 1
        percent = 0
        editor = self.query_one("#editor", TextArea)
        location = editor.cursor_location
        line = location[0] + 1
        column = location[1] + 1
        document = editor.document
        text = document.text
        if text:
            index = document.get_index_from_location(location)
            percent = round(index / max(1, len(text) - 1) * 100)
            percent = max(0, min(100, percent))

        status.append("Ln ", style=DIM)
        status.append(str(line), style=TEXT)
        status.append(", ", style=DIM)
        status.append("Col ", style=DIM)
        status.append(str(column), style=TEXT)
        status.append("  ")
        status.append(f"({percent}%)", style=DIM)
        status.append("  ")
        status.append("[Esc]", style=KEY)
        status.append(" ")
        status.append("menu", style=DIM)
        return status

    def _keybar_summary_text(self) -> Text:
        if self._shared_mode:
            return self._shared_keybar_summary_text()
        summary = Text()
        summary.append(" NORMAL ", style=NORMAL_BADGE_STYLE)
        summary.append(" ")
        path = self.current_path
        if path is None:
            summary.append("no note", style=DIM)
            return summary

        total = len(self.notes)
        index = self.notes.index(path) + 1 if path in self.notes else 1
        summary.append(f"{index}/{total}", style=f"bold {BLUE}")
        summary.append(": ", style=FAINT)
        summary.append(path.name, style=TEXT)
        summary.append("  ")
        text = self.session.recorder.buffer if self.session is not None else ""
        summary.append(f"{word_count(text)} words", style=DIM)
        return summary

    def _shared_keybar_summary_text(self) -> Text:
        summary = Text()
        badge = (
            GUEST_BADGE_STYLE if self._shared_is_guest() else SHARED_BADGE_STYLE
        )
        summary.append(" SHARED ", style=badge)
        summary.append(" ")
        summary.append(elide_middle(self._shared_note_name(), 48), style=TEXT)
        summary.append("  ")
        text = self.room.text if self.room is not None else ""
        summary.append(f"{word_count(text)} words", style=DIM)
        return summary

    def _key_hints(self) -> list[tuple[int, str, str]]:
        if self._shared_mode:
            veil = "Reveal" if self.room is not None and self.room.veiled else "Veil"
            hints: list[tuple[int, str, str]] = [(3, "F2", veil)]
            if self.room is not None and self.room.mode == "host":
                hints.append((3, "^S", "Save"))
            hints.append((3, "^Q", "Leave"))
            return hints
        return [
            (3, "^N", "New"),
            (3, "^F", "Find"),
            (3, "^S", "Save"),
            (3, "^T", "Edit" if self._previewing else "Preview"),
            (2, "^R", "Replay"),
            (1, "Alt+Z", "Zen"),
            (2, "F2", "Share"),
            (1, "^G", "Explore"),
            (3, "^P", "Cmds"),
            (0, "^B", "Sidebar"),
            (3, "^Q", "Quit"),
        ]

    def _fitted_key_hints(self, budget: int) -> list[tuple[str, str]]:
        return fitted_key_hints(self._key_hints(), budget)

    def _keybar_text(self, width: int | None = None) -> Text:
        total_width = self.size.width if width is None else width
        return keybar_line(
            self._keybar_summary_text(), self._key_hints(), total_width
        )

    def _update_right_panel(self) -> None:
        meta, links, outline = self._right_panel_texts()
        self.query_one("#meta-content", Static).update(meta)
        self.query_one("#links-content", Static).update(links)
        self.query_one("#outline-content", Static).update(outline)

    def _right_panel_texts(self) -> tuple[Text, Text, Text]:
        """The three right-pane sections, each in its own window.

        Metadata is short and never scrolls; links and outline are separate
        scroll windows so a long link graph or a deep heading tree gets Ink's
        hairline scrollbar without pushing the other section off-screen.
        """
        path = self.current_path
        if path is None or self.session is None:
            meta = Text()
            meta.append("No note open\n", style=f"bold {TEXT}")
            meta.append("Ctrl+N creates one.", style=FAINT)
            return meta, Text(), Text()

        text = self.session.recorder.buffer
        stat = path.stat() if path.exists() else None
        section = f"bold {DIM}"

        meta = Text()
        meta.append("QUICK METADATA\n", style=section)
        if stat is not None:
            created = self._created_timestamp(path, stat)
            meta.append("Created    ", style=DIM)
            meta.append(format_note_date(created) + "\n", style=TEXT)
            meta.append("Modified   ", style=DIM)
            meta.append(format_note_time(stat.st_mtime) + "\n", style=TEXT)
        meta.append("Word Count: ", style=DIM)
        meta.append(f"{word_count(text)} words\n", style=TEXT)

        links = Text()
        links.append("LINKED NOTES\n", style=section)
        extracted = extract_links(text)
        known = {note.stem.casefold(): note.stem for note in self.notes}
        if extracted:
            links.append_text(
                link_graph(path.stem, extracted, known, max_width=30, max_links=4)
            )
        else:
            links.append("No linked notes\n", style=DIM)
            links.append("Use [[note-name]] to link.\n", style=FAINT)

        outline = Text()
        outline.append("OUTLINE\n", style=section)
        headings = extract_headings(text)
        if headings:
            level_colors = (BLUE, CYAN, MAGENTA, GREEN, YELLOW, ORANGE)
            for level, title in headings:
                color = level_colors[min(level, 6) - 1]
                outline.append("  " * max(0, level - 1), style=FAINT)
                outline.append("#" * level + " ", style=f"bold {color}")
                style = f"bold {TEXT}" if level == 1 else TEXT
                outline.append(title + "\n", style=style)
        else:
            outline.append("No headings yet\n", style=DIM)
        return meta, links, outline

    def _update_tag_panel(self) -> None:
        panel = Text()
        panel.append("◈ TAGS\n", style=f"bold {DIM}")

        counts: dict[str, tuple[str, int]] = {}
        for path in self.notes:
            for tag in self._note_tags.get(path, []):
                key = tag.casefold()
                if key in counts:
                    original, count = counts[key]
                    counts[key] = (original, count + 1)
                else:
                    counts[key] = (tag, 1)

        if not counts:
            panel.append("No #tags yet", style=DIM)
        else:
            ordered = sorted(
                counts.values(),
                key=lambda item: (-item[1], item[0].casefold()),
            )
            for index, (tag, _count) in enumerate(ordered):
                if index:
                    panel.append(" ")
                panel.append(f" #{tag} ", style=tag_chip(tag))

        self.query_one("#tag-panel", Static).update(panel)

    def _update_panel_visibility(self, width: int | None = None) -> None:
        panel = self.query_one("#right-panel")
        if self._shared_mode or self._zen:
            panel.display = False
            return
        total_width = self.size.width if width is None else width
        panel.display = total_width >= 110

    def _created_timestamp(self, path: Path, stat) -> float:
        birth = getattr(stat, "st_birthtime", None)
        if birth is not None:
            return float(birth)
        if self.session is not None and self.session.story is not None:
            return self.session.story.header.created_at
        return stat.st_mtime

    def on_resize(self, event: Resize) -> None:
        self._update_panel_visibility(event.size.width)
        self._update_footer(event.size.width)

    # --- search ---------------------------------------------------------

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "note-search":
            self._search_query = event.value
            self._rebuild_note_list(select_path=self.current_path)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "note-search":
            event.stop()
            self._open_search_selection()

    def _open_search_selection(self) -> None:
        if not self.visible_notes:
            return
        list_view = self.query_one("#note-list", ListView)
        index = list_view.index
        if index is None or not 0 <= index < len(self.visible_notes):
            index = 0
        self.load_note(self.visible_notes[index])
        if self._previewing:
            self.query_one("#preview", InkMarkdown).focus()
        else:
            self.query_one("#editor", TextArea).focus()

    # --- notes ----------------------------------------------------------

    def load_note(self, path: Path) -> None:
        """Save the current note if needed, then open ``path`` in the editor."""
        if self._shared_mode:
            return
        self._write_current_if_dirty()

        try:
            session = open_session(path)
        except (OSError, UnicodeError) as exc:
            self.notify(f"Could not open {path.name}: {exc}", severity="error")
            return
        self.session = session
        self.current_path = path
        self._saved_text = path.read_text(encoding="utf-8") if path.exists() else ""
        self._saved_events = len(self.session.recorder.events)
        self._cache_note(path, self.session.recorder.buffer)

        editor = self.query_one("#editor", TextArea)
        editor.disabled = False
        editor.load_text(self.session.recorder.buffer)
        editor.move_cursor(editor.document.end)
        if self._previewing:
            self._refresh_preview()
            preview = self.query_one("#preview", InkMarkdown)
            if preview.display:
                preview.focus()
        else:
            editor.focus()
        self._sync_list_selection()
        self._update_chrome()
        self._reset_right_panel_scroll()

    def _reset_right_panel_scroll(self) -> None:
        """A newly opened note starts at the top of its links and outline."""
        for widget_id in ("#links-window", "#outline-window"):
            widget = self.query_one(widget_id, VerticalScroll)
            widget.scroll_home(animate=False)

    def _is_dirty(self) -> bool:
        if self.session is None or self.current_path is None:
            return False
        return (
            self.session.recorder.buffer != self._saved_text
            or len(self.session.recorder.events) != self._saved_events
        )

    def _write_current(self) -> bool:
        """Write the note and its story sidecar. Returns whether anything was saved."""
        if self.session is None or self.current_path is None:
            return False

        path = self.current_path
        text = self.session.recorder.buffer
        changed = text != self._saved_text or not path.exists()
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(path, text)

        has_recording = (
            bool(self.session.recorder.events) or self.session.story is not None
        )
        if has_recording:
            save_session(self.session)

        self._saved_text = text
        self._saved_events = len(self.session.recorder.events)
        self._cache_note(path, text)
        return changed or has_recording

    def _write_current_if_dirty(self) -> None:
        if self._is_dirty():
            self._write_current()

    # --- events ---------------------------------------------------------

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self.room is not None:
            if self._updating_room or event.text_area.id != "editor":
                return
            text = event.text_area.text
            if text == self.room.text:
                return
            if not self.room.connected:
                return
            cursor_index = event.text_area.document.get_index_from_location(
                event.text_area.cursor_location
            )
            self._synced_editor_text = text
            self.room.local_changed(text, cursor_index)
            if self._previewing:
                self._refresh_preview()
            self._update_chrome()
            return
        if self.session is None or self.current_path is None:
            return
        text = event.text_area.text
        record_change(self.session.recorder, text)
        self._note_text[self.current_path] = text
        self._note_tags[self.current_path] = extract_tags(text)
        if self._previewing:
            self._refresh_preview()
        self._update_chrome()
        self._update_tag_panel()

    def on_text_area_selection_changed(self, event: TextArea.SelectionChanged) -> None:
        if event.text_area.id == "editor":
            if (
                self.room is not None
                and not self._updating_room
                and event.text_area is not None
            ):
                index = event.text_area.document.get_index_from_location(
                    event.text_area.cursor_location
                )
                self.room.local_cursor(index)
            self._update_status_right()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        event.stop()
        if self._shared_mode:
            return
        if 0 <= event.index < len(self.visible_notes):
            self.load_note(self.visible_notes[event.index])

    def on_unmount(self) -> None:
        if self.room is not None:
            if self.room.mode == "host":
                try:
                    self.room.save_host()
                except OSError:
                    pass
            return
        # Never lose writing on quit. The dirty check keeps this cheap.
        self._write_current_if_dirty()

    # --- shared room ----------------------------------------------------

    def _enter_shared_layout(self) -> None:
        if self._zen:
            # Shared rooms bring their own chrome; zen does not survive them.
            self._leave_zen()
        self._shared_mode = True
        if self._shared_is_guest():
            try:
                self.screen.add_class("guest-room")
            except Exception:  # noqa: BLE001, S110 - before the screen is attached
                pass
        self.query_one("#sidebar").add_class("-hidden")
        self.query_one(SidebarHandle).add_class("-hidden")
        self.query_one("#right-panel").display = False
        self.query_one("#preview", InkMarkdown).display = False
        self.query_one("#editor", TextArea).display = True
        self._previewing = False

    def _leave_shared_layout(self) -> None:
        self._shared_mode = False
        try:
            self.screen.remove_class("guest-room")
        except Exception:  # noqa: BLE001, S110 - during teardown
            pass
        self.query_one("#sidebar").remove_class("-hidden")
        self.query_one(SidebarHandle).remove_class("-hidden")
        self._update_panel_visibility()

    def _shared_note_name(self) -> str:
        if self.room is not None and self.room.note_name:
            return self.room.note_name
        if self.current_path is not None:
            return self.current_path.name
        return "shared note"

    async def _start_shared_note(self, note_path: Path) -> None:
        self._shared_error = None
        try:
            session = open_session(note_path)
        except (OSError, UnicodeError) as exc:
            self._shared_error = f"Could not open {note_path.name}: {exc}"
            self._disconnect_shared_editor()
            self._update_chrome()
            return
        self.session = session
        self.current_path = note_path
        self.share_note = note_path
        self._saved_text = session.recorder.buffer
        self._saved_events = len(session.recorder.events)
        self._cache_note(note_path, session.recorder.buffer)
        await self._begin_host_room(note_path, session)

    def _shared_start_failed(self, message: str) -> None:
        self._shared_error = message
        self.room = None
        self.notify(message, severity="error")
        if self._launched_for_share:
            self._disconnect_shared_editor()
        else:
            self._return_note = None
            self._leave_shared_layout()
        self._update_chrome()

    async def _begin_host_room(self, note_path: Path, session: Session) -> None:
        self._shared_mode = True
        self._shared_error = None
        try:
            room = await PresenceRoom.host(
                note_path,
                session.recorder.buffer,
                name=self.share_name,
                recorder=session.recorder,
                existing_story=session.story,
                bind=self.share_bind,
                port=self.share_port or 0,
                on_change=self._render_shared_state,
            )
        except share_core.ShareError as exc:
            self._shared_start_failed(str(exc))
            return
        self.room = room
        self._shared_mode = True
        self._enter_shared_layout()
        editor = self.query_one("#editor", TextArea)
        editor.disabled = False
        editor.read_only = False
        self._updating_room = True
        try:
            editor.load_text(room.text)
            editor.move_cursor(editor.document.end)
        finally:
            self._updating_room = False
        self._synced_editor_text = room.text
        editor.focus()
        self._render_shared_state()

    async def _start_guest_room(self, address: str) -> None:
        self._shared_error = None
        try:
            room = await PresenceRoom.join(
                address,
                name=self.share_name,
                on_change=self._render_shared_state,
            )
        except share_core.ShareError as exc:
            self._shared_start_failed(str(exc))
            return
        self.room = room
        self.current_path = None
        self.session = None
        self._shared_mode = True
        self._enter_shared_layout()
        editor = self.query_one("#editor", TextArea)
        editor.disabled = False
        editor.read_only = False
        self._updating_room = True
        try:
            editor.load_text(room.text)
            editor.move_cursor(editor.document.end)
        finally:
            self._updating_room = False
        self._synced_editor_text = room.text
        editor.focus()
        self._render_shared_state()

    def _disconnect_shared_editor(self) -> None:
        try:
            editor = self.query_one("#editor", TextArea)
        except Exception:  # noqa: BLE001 - layout may not be mounted yet
            return
        editor.read_only = True
        editor.disabled = True
        editor.set_remote_cursors([])

    def _render_shared_state(self) -> None:
        if self.room is None:
            self._update_chrome()
            return
        editor = self.query_one("#editor", TextArea)
        room = self.room
        editor.read_only = not room.connected and room.mode == "guest"
        text = room.text
        if editor.text != text and editor.text == self._synced_editor_text:
            # Only adopt the room's text when the editor holds nothing newer.
            # A cursor move can call us just after a keystroke has been laid
            # into the widget but before TextArea.Changed has been handled;
            # reloading then would silently erase that keystroke.
            old = editor.text
            old_index = editor.document.get_index_from_location(editor.cursor_location)
            new_index = _map_index(old, text, old_index)
            self._updating_room = True
            try:
                editor.load_text(text)
                editor.move_cursor(_index_to_location(text, new_index))
            finally:
                self._updating_room = False
            self._synced_editor_text = text
        if room.connected:
            cursors = []
            for index, color, veiled in room.remote_cursors():
                row, col = _index_to_location(text, index)
                cursors.append((row, col, color, veiled))
            editor.set_remote_cursors(cursors)
        else:
            editor.set_remote_cursors([])
        if self.current_path is not None:
            self._note_text[self.current_path] = text
            self._note_tags[self.current_path] = extract_tags(text)
        if self._previewing:
            self._refresh_preview()
        self._update_chrome()
        self._update_tag_panel()

    async def _close_room(self, *, save: bool = True) -> bool:
        if self.room is None or self._closing_room:
            return True
        room = self.room
        self._closing_room = True
        try:
            if save and room.mode == "host":
                try:
                    room.save_host()
                except OSError as exc:
                    self.notify(
                        f"Could not save the shared note: {exc}", severity="error"
                    )
                    return False
            await room.close()
            self.room = None
            self._shared_mode = False
            self._synced_editor_text = ""
            self._leave_shared_layout()
            if room.mode == "host":
                # The room saved the note and its two-author story. Drop the
                # ordinary session so a later teardown write cannot replace
                # that story with a single-author one.
                self.current_path = None
                self.session = None
                if not self._launched_for_share and room.note_path is not None:
                    self.load_note(room.note_path)
            elif room.mode == "guest" and self._return_note is not None:
                # Joining from the writing screen borrowed it for the room;
                # leaving returns to the note that was open before.
                return_note = self._return_note
                self._return_note = None
                if return_note.exists():
                    self.load_note(return_note)
            self._update_chrome()
            return True
        finally:
            self._closing_room = False

    async def _share_with_pulse_cli(self, note_path: Path) -> None:
        bind = self.share_bind if self.share_bind != "0.0.0.0" else None
        try:
            share_core.pulse_host_command(
                note_path, port=self.share_port, bind=bind, name=self.share_name
            )
        except share_core.ShareError as exc:
            self.notify(str(exc), severity="error")
            return
        self._write_current()
        with self.suspend():
            code = share_core.run_pulse_host(
                note_path, port=self.share_port, bind=bind, name=self.share_name
            )
        if code:
            self.notify(f"Pulse exited with status {code}.", severity="warning")
        self.load_note(note_path)

    async def action_share_note(self) -> None:
        if self.room is not None:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self._write_current()
        self._update_chrome()
        note_path = self.current_path
        self._return_note = None
        if share_core.pulse_module_available():
            await self._begin_host_room(note_path, self.session)
        else:
            await self._share_with_pulse_cli(note_path)

    def action_share_dialog(self) -> None:
        """Open the share dialog: confirm your name, then host or join."""
        if self.room is not None or self._shared_mode:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self.push_screen(
            ShareScreen(
                name=self.share_name,
                name_configured=self._share_name_configured,
            ),
            self._share_choice,
        )

    def _share_choice(self, choice: ShareChoice | None) -> None:
        if choice is None:
            return
        self.run_worker(self._apply_share_choice(choice), exclusive=True)

    async def _apply_share_choice(self, choice: ShareChoice) -> None:
        self.share_name = choice.name
        self._share_name_configured = True
        if choice.mode == "host":
            await self.action_share_note()
            return
        if self._shared_mode or self.room is not None:
            return
        # Joining leaves the current note untouched on disk first; the way
        # back is remembered so leaving the room returns to it.
        self._write_current_if_dirty()
        self._return_note = self.current_path
        await self._start_guest_room(choice.address or "")

    def action_toggle_veil(self) -> None:
        if self.room is None:
            return
        self.room.toggle_veil()
        self._render_shared_state()

    async def action_share_key(self) -> None:
        if self.room is not None:
            self.action_toggle_veil()
        else:
            self.action_share_dialog()

    # --- actions --------------------------------------------------------

    def action_toggle_sidebar(self) -> None:
        if self._shared_mode:
            return
        sidebar = self.query_one("#sidebar")
        handle = self.query_one(SidebarHandle)
        if self._zen:
            # In zen the sidebar is gone; asking for it means leaving zen
            # with it open, not toggling a panel you cannot see.
            self._leave_zen()
            sidebar.remove_class("-hidden")
            handle.remove_class("-hidden")
            return
        sidebar.toggle_class("-hidden")
        handle.toggle_class("-hidden")

    def action_focus_search(self) -> None:
        if self._shared_mode:
            return
        if self._zen:
            # Search lives in the sidebar; it cannot take focus while hidden.
            self._leave_zen()
        sidebar = self.query_one("#sidebar")
        handle = self.query_one(SidebarHandle)
        sidebar.remove_class("-hidden")
        handle.remove_class("-hidden")
        self.query_one("#note-search", Input).focus()

    def action_save_note(self) -> None:
        if self.room is not None:
            if self.room.mode != "host":
                self.notify("The host keeps this note.")
                return
            try:
                self.room.save_host()
            except OSError as exc:
                self.notify(f"Could not save: {exc}", severity="error")
                return
            self.notify(f"Saved {self._shared_note_name()}")
            self._update_chrome()
            return
        if self._shared_mode:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self._write_current()
        self._rebuild_note_list(select_path=self.current_path)
        self._update_chrome()
        self._update_tag_panel()
        self.notify(f"Saved {self.current_path.name}")

    def action_new_note(self) -> None:
        if self._shared_mode:
            return
        self.push_screen(NewNoteScreen(), self._note_created)

    def _create_vault_note(self, title: str) -> Path | None:
        """A vault note keeps its title as the filename; an existing file is opened."""
        path = self.root / note_filename(title)
        if path.is_dir():
            self.notify(f"{path.name} is a directory.", severity="error")
            return None
        if not path.exists():
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                atomic_write_text(path, "")
            except OSError as exc:
                self.notify(f"Could not create note: {exc}", severity="error")
                return None
        self.notes = iter_notes(self.root)
        self._cache_note(path)
        return path

    def _note_created(self, title: str | None) -> None:
        if not title:
            return

        if self.vault_mode:
            path = self._create_vault_note(title)
            if path is None:
                return
        else:
            note = Note(title)
            storage = Storage(note.slug, Config(note.space).path)
            storage.create_dir()
            storage.create_file()
            path = storage.filepath
            self._cache_note(path, "")
            self.notes.insert(0, path)

        if self._previewing:
            self.action_toggle_preview()
        self._search_query = ""
        search = self.query_one("#note-search", Input)
        if search.value:
            search.value = ""
        self._rebuild_note_list(select_path=path)
        self.load_note(path)
        self._update_tag_panel()

    def _refresh_preview(self) -> None:
        if self.room is not None:
            text = self.room.text
        elif self.session is not None:
            text = self.session.recorder.buffer
        else:
            return
        self.query_one("#preview", InkMarkdown).update(strip_soul_markup(text))

    def action_toggle_preview(self) -> None:
        if self._shared_mode:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self._previewing = not self._previewing
        editor = self.query_one("#editor", TextArea)
        preview = self.query_one("#preview", InkMarkdown)
        editor.display = not self._previewing
        preview.display = self._previewing
        if self._previewing:
            self._refresh_preview()
            preview.focus()
        else:
            editor.focus()
        self._update_chrome()

    def action_toggle_zen(self) -> None:
        if self._shared_mode or not isinstance(self.screen, InkMainScreen):
            return
        if self._zen:
            self._leave_zen()
        else:
            self._enter_zen()

    def _enter_zen(self) -> None:
        self._zen = True
        self._zen_escape_at = None
        self.screen.add_class("zen")
        editor = self.query_one("#editor", MarkdownTextArea)
        editor.theme = "ink-zen"
        editor.set_zen_focus(True)
        self._update_panel_visibility()
        if self._previewing:
            self.query_one("#preview", InkMarkdown).focus()
        else:
            editor.focus()
        self.notify("Zen — Esc Esc to leave", timeout=2)

    def _leave_zen(self) -> None:
        self._zen = False
        self._zen_escape_at = None
        self.screen.remove_class("zen")
        editor = self.query_one("#editor", MarkdownTextArea)
        editor.theme = "ink"
        editor.set_zen_focus(False)
        self._update_panel_visibility()
        self._update_chrome()
        if self._previewing:
            self.query_one("#preview", InkMarkdown).focus()
        else:
            editor.focus()

    def _zen_escape(self) -> None:
        """First Escape arms the exit, a second within the window leaves."""
        now = time.monotonic()
        last = self._zen_escape_at
        if last is not None and now - last <= ZEN_ESCAPE_SECONDS:
            self._leave_zen()
            return
        self._zen_escape_at = now
        self.notify("Esc again to leave zen", timeout=1.5)

    def action_replay_note(self) -> None:
        if self._shared_mode:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return

        self._write_current()
        self._update_chrome()
        story = self.session.story
        if story is None or not story.events:
            self.notify(
                "Nothing recorded yet — start typing first.", severity="warning"
            )
            return

        from .replay import ReplayScreen

        self.push_screen(ReplayScreen(self.current_path, story))

    def action_explore_note(self) -> None:
        if self._shared_mode:
            return
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return

        self._write_current()
        self._update_chrome()

        from .explore import ExploreScreen
        from .explore_graph import load_explore_graph

        try:
            explore = load_explore_graph(self.root, self.current_path.stem)
        except (KeyError, ValueError) as exc:
            self.notify(f"Could not explore links: {exc}", severity="warning")
            return
        self.push_screen(
            ExploreScreen(explore, self.current_path.stem, notes_dir=self.root)
        )

    def action_show_palette(self) -> None:
        self.push_screen(CommandPalette(), self._run_command)

    def action_help(self) -> None:
        self.push_screen(InkHelpScreen())

    async def action_quit(self) -> None:
        if self.room is not None:
            if await self._close_room(save=True):
                self.exit()
            return
        if self._shared_mode:
            self.exit()
            return
        self._write_current_if_dirty()
        self.exit()

    def _run_command(self, command: str | None) -> None:
        if command == "new":
            self.action_new_note()
        elif command == "save":
            self.action_save_note()
        elif command == "replay":
            self.action_replay_note()
        elif command == "preview":
            if not self._shared_mode:
                self.action_toggle_preview()
        elif command == "zen":
            if not self._shared_mode:
                self.action_toggle_zen()
        elif command == "explore":
            self.action_explore_note()
        elif command == "share":
            self.action_share_dialog()
        elif command == "sidebar":
            self.action_toggle_sidebar()
        elif command == "help":
            self.action_help()
        elif command == "quit":
            self.run_worker(self.action_quit())


def launch_tui(note_path: Path | None = None, root: Path | None = None) -> None:
    """Open Ink's writing space, optionally on a note or rooted at a vault."""
    InkTUI(initial_note=note_path, root=root).run()


def launch_shared(
    *,
    note: Path | None = None,
    port: int | None = None,
    bind: str = "0.0.0.0",
    name: str | None = None,
    join: str | None = None,
) -> None:
    """Open Ink directly in a shared Pulse room, hosting or joining."""
    InkTUI(
        initial_note=note,
        share_note=note,
        share_port=port,
        share_bind=bind,
        share_name=name,
        join_address=join,
    ).run()


def main() -> None:
    launch_tui()


if __name__ == "__main__":
    main()
