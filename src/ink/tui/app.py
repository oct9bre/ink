"""Ink's terminal writing space.

Three panes: a sidebar of notes with search and tags, the ``TextArea`` editor
whose every change is fed to a Recho recorder (see ``echo.py``), and a context
pane with metadata, links and the outline. Saving writes the Markdown note and
its ``.story`` sidecar beside it. Replay opens ``ReplayScreen``.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import ClassVar

from rich.style import Style
from rich.text import Text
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

from ..core.config import Config
from ..core.models import Note
from ..core.soul_markup import strip_soul_markup
from ..core.storage import Storage, atomic_write_text
from ..core.vault import iter_notes, note_filename, start_note
from .chrome import (
    NORMAL_BADGE_STYLE,
    display_path,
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
from .scrollbar import use_ink_scrollbar
from .theme import (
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


class InkInput(Input):
    """Input with copy kept on Ctrl+Shift+C while Ctrl+C quits the app."""

    BINDINGS: ClassVar[list[Binding]] = [
        *Input.BINDINGS,
        Binding("ctrl+shift+c", "copy", "Copy", show=False),
    ]


class CommandPalette(ModalScreen[str | None]):
    """A small menu of the actions that matter, reachable from the keyboard."""

    COMMANDS: ClassVar[list[tuple[str, str]]] = [
        ("new", "New note"),
        ("save", "Save note"),
        ("replay", "Replay note"),
        ("preview", "Toggle preview"),
        ("explore", "Explore links"),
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
                ("Ctrl+T", "toggle rendered preview"),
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
                ("Ctrl+C  /  Ctrl+Q", "quit (saves changes)"),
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

    def on_key(self, event) -> None:
        if event.key != "escape":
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
        Binding("ctrl+g", "explore_note", "Explore"),
        Binding("ctrl+p", "show_palette", "Commands"),
        Binding("f1", "help", "Help"),
        Binding("ctrl+c", "quit", "Quit", show=False, priority=True),
        Binding("ctrl+q", "quit", "Quit"),
    ]

    def __init__(
        self,
        initial_note: Path | None = None,
        root: Path | None = None,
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

    def on_mount(self) -> None:
        editor = self.query_one("#editor", TextArea)
        editor.register_theme(INK_TEXTAREA_THEME)
        editor.theme = "ink"
        self.query_one("#preview", InkMarkdown).display = False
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
        if self.current_path is None:
            title.append("no note", style=DIM)
        else:
            color = YELLOW if self._is_dirty() else TEXT
            title.append(self.current_path.name, style=f"bold {color}")
        self.query_one("#note-title", Label).update(title)
        self._update_right_panel()

    def _topbar_text(self) -> Text:
        bar = Text()
        bar.append("✎ ", style=f"bold {BLUE}")
        bar.append("ink", style=f"bold {BLUE}")
        bar.append(f" v{ink_version()}", style=DIM)
        bar.append("   ")
        bar.append(display_path(self.root), style=TEXT)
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
        status = Text()
        path = self.current_path
        if path is None:
            status.append("no note open", style=DIM)
            return status

        status.append(display_path(path), style=TEXT)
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

    def _key_hints(self) -> list[tuple[int, str, str]]:
        return [
            (3, "^N", "New"),
            (3, "^F", "Find"),
            (3, "^S", "Save"),
            (3, "^T", "Edit" if self._previewing else "Preview"),
            (2, "^R", "Replay"),
            (1, "^G", "Explore"),
            (3, "^P", "Cmds"),
            (0, "^B", "Sidebar"),
            (3, "^Q", "Quit"),
        ]

    def _fitted_key_hints(self, budget: int) -> list[tuple[str, str]]:
        return fitted_key_hints(self._key_hints(), budget)

    def _keybar_text(self, width: int | None = None) -> Text:
        total_width = self.size.width if width is None else width
        return keybar_line(self._keybar_summary_text(), self._key_hints(), total_width)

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
            self._update_status_right()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        event.stop()
        if 0 <= event.index < len(self.visible_notes):
            self.load_note(self.visible_notes[event.index])

    def on_unmount(self) -> None:
        # Never lose writing on quit. The dirty check keeps this cheap.
        self._write_current_if_dirty()

    # --- actions --------------------------------------------------------

    def action_toggle_sidebar(self) -> None:
        sidebar = self.query_one("#sidebar")
        handle = self.query_one(SidebarHandle)
        sidebar.toggle_class("-hidden")
        handle.toggle_class("-hidden")

    def action_focus_search(self) -> None:
        self.query_one("#note-search", Input).focus()

    def action_save_note(self) -> None:
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self._write_current()
        self._rebuild_note_list(select_path=self.current_path)
        self._update_chrome()
        self._update_tag_panel()
        self.notify(f"Saved {self.current_path.name}")

    def action_new_note(self) -> None:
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
        if self.session is None:
            return
        self.query_one("#preview", InkMarkdown).update(
            strip_soul_markup(self.session.recorder.buffer)
        )

    def action_toggle_preview(self) -> None:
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

    def action_replay_note(self) -> None:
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

    def action_quit(self) -> None:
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
            self.action_toggle_preview()
        elif command == "explore":
            self.action_explore_note()
        elif command == "sidebar":
            self.action_toggle_sidebar()
        elif command == "help":
            self.action_help()
        elif command == "quit":
            self.action_quit()


def launch_tui(note_path: Path | None = None, root: Path | None = None) -> None:
    """Open Ink's writing space, optionally on a note or rooted at a vault."""
    InkTUI(initial_note=note_path, root=root).run()


def main() -> None:
    launch_tui()


if __name__ == "__main__":
    main()
