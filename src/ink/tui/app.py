"""Ink's terminal writing space.

Three panes: a sidebar of notes with search and tags, the ``TextArea`` editor
whose every change is fed to a Recho recorder (see ``echo.py``), and a context
pane with metadata, links and the outline. Saving writes the Markdown note and
its ``.story`` sidecar beside it. Replay opens ``ReplayScreen``.
"""

from __future__ import annotations

from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.events import MouseDown, MouseMove, MouseUp, Resize
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Input, Label, ListItem, ListView, Static, TextArea

from ..core.config import Config
from ..core.models import Note
from ..core.storage import Storage
from .context import (
    extract_headings,
    extract_links,
    extract_tags,
    format_note_date,
    format_note_time,
    word_count,
)
from .echo import Session, open_session, record_change, save_session

TAG_COLORS: tuple[str, ...] = (
    "#7aa2f7",
    "#9ece6a",
    "#e0af68",
    "#bb9af7",
    "#7dcfff",
    "#f7768e",
)


def _ink_version() -> str:
    try:
        return version("ink-cli")
    except PackageNotFoundError:
        return "dev"


def _display_path(path: Path) -> str:
    home = str(Path.home())
    text = str(path)
    if text == home:
        return "~"
    if text.startswith(home + "/"):
        return "~" + text[len(home) :]
    return text


class CommandPalette(ModalScreen[str | None]):
    """A small menu of the actions that matter, reachable from the keyboard."""

    COMMANDS: ClassVar[list[tuple[str, str]]] = [
        ("new", "New note"),
        ("save", "Save note"),
        ("replay", "Replay note"),
        ("sidebar", "Toggle sidebar"),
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


class NewNoteScreen(ModalScreen[str | None]):
    """Ask for a title, then hand it back to the app to create and open."""

    def compose(self) -> ComposeResult:
        with Container(id="new-note-container"):
            yield Label("New note")
            yield Input(placeholder="Title", id="new-note-title")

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


class InkTUI(App):
    """The Ink writing TUI."""

    CSS_PATH = "tui.tcss"
    TITLE = "Ink"
    # We bring our own palette on ctrl+p; don't let Textual's shadow it.
    ENABLE_COMMAND_PALETTE = False

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("ctrl+b", "toggle_sidebar", "Sidebar"),
        ("ctrl+f", "focus_search", "Search"),
        ("ctrl+n", "new_note", "New"),
        ("ctrl+s", "save_note", "Save"),
        ("ctrl+r", "replay_note", "Replay"),
        ("ctrl+p", "show_palette", "Commands"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.notes: list[Path] = []
        self.visible_notes: list[Path] = []
        self.session: Session | None = None
        self.current_path: Path | None = None
        self._saved_text = ""
        self._saved_events = 0
        self._search_query = ""
        self._note_text: dict[Path, str] = {}
        self._note_tags: dict[Path, list[str]] = {}

    # --- layout ---------------------------------------------------------

    def compose(self) -> ComposeResult:
        self._scan_notes()

        yield Static(Text(""), id="topbar")
        with Horizontal():
            with Container(id="sidebar"):
                yield Label("NOTES", classes="panel-title")
                yield Input(
                    placeholder="search notes... [ctrl+f]",
                    id="note-search",
                )
                yield ListView(
                    *(
                        self._note_item(path, datetime.now())
                        for path in self.notes
                    ),
                    id="note-list",
                )
                yield Static(Text(""), id="tag-panel")
            yield SidebarHandle()
            with Vertical(id="work_area"):
                yield Label(Text(""), id="note-title")
                yield TextArea(
                    id="editor",
                    soft_wrap=True,
                    placeholder="Press Ctrl+N to start a note, or pick one on the left.",
                )
            with Vertical(id="right-panel"):
                yield Static(Text(""), id="right-content")
        yield Static(self._bottombar_text(), id="bottombar")

    def on_mount(self) -> None:
        editor = self.query_one("#editor", TextArea)
        if self.notes:
            list_view = self.query_one("#note-list", ListView)
            list_view.index = 0
            self.load_note(self.notes[0])
        else:
            editor.disabled = True
        self.visible_notes = [
            path for path in self.notes if self._matches(path)
        ]
        self._update_chrome()
        self._update_tag_panel()
        self._update_panel_visibility()

    # --- notes and their context ---------------------------------------

    def _scan_notes(self) -> None:
        directory = Config("notes").path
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
            except OSError:
                text = ""
        self._note_text[path] = text
        self._note_tags[path] = extract_tags(text)

    def _note_meta(self, path: Path, now: datetime | None = None) -> str:
        tags = self._note_tags.get(path, [])
        try:
            when = format_note_time(path.stat().st_mtime, now)
        except OSError:
            when = ""
        if tags:
            return f"{when}  " + " ".join(f"#{tag}" for tag in tags[:2])
        return when

    def _note_item(self, path: Path, now: datetime | None = None) -> ListItem:
        return ListItem(
            Vertical(
                Label(path.stem, classes="note-name", markup=False),
                Label(self._note_meta(path, now), classes="note-meta", markup=False),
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
        self.visible_notes = [
            path for path in self.notes if self._matches(path)
        ]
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
        name = self.current_path.name if self.current_path else "no note"
        self.query_one("#note-title", Label).update(Text(name))
        self.query_one("#right-content", Static).update(self._right_panel_text())

    def _topbar_text(self) -> Text:
        bar = Text()
        bar.append("✎ ink", style="bold #7aa2f7")
        bar.append(f" v{_ink_version()}", style="#7aa2f7")
        bar.append("   ")
        bar.append(_display_path(Config("notes").path), style="#c0caf5")
        if self.session is None or self.current_path is None:
            bar.append("   ● no note", style="#7a88a8")
        elif self._is_dirty():
            bar.append("   ● edited", style="#e0af68")
        else:
            bar.append("   ● saved", style="#9ece6a")
        return bar

    def _bottombar_text(self) -> Text:
        bar = Text()
        hints = (
            ("^N", "New"),
            ("^F", "Search"),
            ("^S", "Save"),
            ("^R", "Replay"),
            ("^P", "Commands"),
            ("^B", "Sidebar"),
            ("^Q", "Quit"),
        )
        for index, (key, label) in enumerate(hints):
            if index:
                bar.append("  ")
            bar.append(f"[{key}]", style="bold #7aa2f7")
            bar.append(f" {label}", style="#7a88a8")
        return bar

    def _right_panel_text(self) -> Text:
        content = Text()
        path = self.current_path
        if path is None or self.session is None:
            content.append("No note open\n", style="#7a88a8")
            content.append("Ctrl+N creates one.", style="#565f89")
            return content

        text = self.session.recorder.buffer
        stat = path.stat() if path.exists() else None

        content.append("QUICK METADATA\n", style="bold #7aa2f7")
        if stat is not None:
            created = self._created_timestamp(path, stat)
            content.append("Created   ", style="#7a88a8")
            content.append(format_note_date(created) + "\n", style="#c0caf5")
            content.append("Modified  ", style="#7a88a8")
            content.append(format_note_time(stat.st_mtime) + "\n", style="#c0caf5")
        content.append("Words     ", style="#7a88a8")
        content.append(f"{word_count(text)}\n", style="#c0caf5")

        content.append("\nLINKED NOTES\n", style="bold #7aa2f7")
        links = extract_links(text)
        known = {note.stem.casefold(): note.stem for note in self.notes}
        if links:
            content.append(f"◆ {path.stem}\n", style="bold #c0caf5")
            for index, target in enumerate(links):
                branch = "└─" if index == len(links) - 1 else "├─"
                resolved = known.get(target.casefold())
                content.append(f"  {branch} ", style="#7a88a8")
                if resolved:
                    content.append(resolved + "\n", style="#9ece6a")
                else:
                    content.append(f"{target} (missing)\n", style="#565f89")
        else:
            content.append("No linked notes\n", style="#7a88a8")
            content.append("Use [[note-name]] to link.\n", style="#565f89")

        content.append("\nOUTLINE\n", style="bold #7aa2f7")
        headings = extract_headings(text)
        if headings:
            for level, title in headings:
                content.append("  " * max(0, level - 1), style="#565f89")
                content.append("#" * level + " ", style="#7aa2f7")
                content.append(title + "\n", style="#c0caf5")
        else:
            content.append("No headings yet\n", style="#7a88a8")
        return content

    def _update_tag_panel(self) -> None:
        panel = Text()
        panel.append("TAGS\n", style="bold #7aa2f7")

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
            panel.append("No #tags yet", style="#7a88a8")
        else:
            ordered = sorted(
                counts.values(),
                key=lambda item: (-item[1], item[0].casefold()),
            )
            for index, (tag, _count) in enumerate(ordered):
                color = TAG_COLORS[index % len(TAG_COLORS)]
                panel.append(f" #{tag} ", style=f"bold {color} on #2e3c64")
                panel.append(" ")

        self.query_one("#tag-panel", Static).update(panel)

    def _update_panel_visibility(self) -> None:
        panel = self.query_one("#right-panel")
        panel.display = self.size.width >= 110

    def _created_timestamp(self, path: Path, stat) -> float:
        birth = getattr(stat, "st_birthtime", None)
        if birth is not None:
            return float(birth)
        if self.session is not None and self.session.story is not None:
            return self.session.story.header.created_at
        return stat.st_mtime

    def on_resize(self, event: Resize) -> None:
        self._update_panel_visibility()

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
        self.query_one("#editor", TextArea).focus()

    def on_key(self, event) -> None:
        if event.key != "escape":
            return
        search = self.query_one("#note-search", Input)
        if self.focused is not search:
            return
        event.stop()
        if search.value:
            search.value = ""
        else:
            self.query_one("#editor", TextArea).focus()

    # --- notes ----------------------------------------------------------

    def load_note(self, path: Path) -> None:
        """Save the current note if needed, then open ``path`` in the editor."""
        self._write_current_if_dirty()

        self.session = open_session(path)
        self.current_path = path
        self._saved_text = (
            path.read_text(encoding="utf-8") if path.exists() else ""
        )
        self._saved_events = len(self.session.recorder.events)
        self._cache_note(path, self.session.recorder.buffer)

        editor = self.query_one("#editor", TextArea)
        editor.disabled = False
        editor.load_text(self.session.recorder.buffer)
        editor.move_cursor(editor.document.end)
        editor.focus()
        self._sync_list_selection()
        self._update_chrome()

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
            path.write_text(text, encoding="utf-8")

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
        self._update_chrome()
        self._update_tag_panel()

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

    def _note_created(self, title: str | None) -> None:
        if not title:
            return

        note = Note(title)
        storage = Storage(note.slug, Config(note.space).path)
        storage.create_dir()
        storage.create_file()
        path = storage.filepath

        self._cache_note(path, "")
        self.notes.insert(0, path)
        self._search_query = ""
        search = self.query_one("#note-search", Input)
        if search.value:
            search.value = ""
        self._rebuild_note_list(select_path=path)
        self.load_note(path)
        self._update_tag_panel()

    def action_replay_note(self) -> None:
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return

        self._write_current()
        self._update_chrome()
        story = self.session.story
        if story is None or not story.events:
            self.notify("Nothing recorded yet — start typing first.", severity="warning")
            return

        from .replay import ReplayScreen

        self.push_screen(ReplayScreen(self.current_path, story))

    def action_show_palette(self) -> None:
        self.push_screen(CommandPalette(), self._run_command)

    def action_quit(self) -> None:
        self.exit()

    def _run_command(self, command: str | None) -> None:
        if command == "new":
            self.action_new_note()
        elif command == "save":
            self.action_save_note()
        elif command == "replay":
            self.action_replay_note()
        elif command == "sidebar":
            self.action_toggle_sidebar()
        elif command == "quit":
            self.action_quit()


def main() -> None:
    InkTUI().run()


if __name__ == "__main__":
    main()
