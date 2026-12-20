"""Ink's terminal writing space.

Sidebar lists notes newest first, the editor is a Textual ``TextArea`` whose
every change is fed to a Recho recorder (see ``echo.py``). Saving writes the
Markdown note and its ``.story`` sidecar beside it. Replay opens ``ReplayScreen``.
"""

from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.events import MouseDown, MouseMove, MouseUp
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import (
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Static,
    TextArea,
)

from ..core.config import Config
from ..core.models import Note
from ..core.storage import Storage
from .echo import Session, open_session, record_change, save_session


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
        ("ctrl+n", "new_note", "New"),
        ("ctrl+s", "save_note", "Save"),
        ("ctrl+r", "replay_note", "Replay"),
        ("ctrl+p", "show_palette", "Commands"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.notes: list[Path] = []
        self.session: Session | None = None
        self.current_path: Path | None = None
        self._saved_text = ""
        self._saved_events = 0

    # --- layout ---------------------------------------------------------

    def compose(self) -> ComposeResult:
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

        yield Header()
        with Horizontal():
            with Container(id="sidebar"):
                yield ListView(
                    *(
                        ListItem(Label(path.stem, markup=False))
                        for path in self.notes
                    ),
                    id="note-list",
                )
            yield SidebarHandle()
            with Vertical(id="work_area"):
                yield TextArea(
                    id="editor",
                    soft_wrap=True,
                    placeholder="Press Ctrl+N to start a note, or pick one on the left.",
                )
                yield Static("", id="status")
        yield Footer()

    def on_mount(self) -> None:
        editor = self.query_one("#editor", TextArea)
        if self.notes:
            list_view = self.query_one("#note-list", ListView)
            list_view.index = 0
            self.load_note(self.notes[0])
        else:
            editor.disabled = True
            self._update_status()

    # --- notes ----------------------------------------------------------

    def load_note(self, path: Path) -> None:
        """Save the current note if needed, then open ``path`` in the editor."""
        self._write_current_if_dirty()

        self.session = open_session(path)
        self.current_path = path
        self._saved_text = path.read_text(encoding="utf-8") if path.exists() else ""
        self._saved_events = len(self.session.recorder.events)

        editor = self.query_one("#editor", TextArea)
        editor.disabled = False
        editor.load_text(self.session.recorder.buffer)
        editor.move_cursor(editor.document.end)
        editor.focus()
        self._update_status()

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

        has_recording = bool(self.session.recorder.events) or self.session.story is not None
        if has_recording:
            save_session(self.session)

        self._saved_text = text
        self._saved_events = len(self.session.recorder.events)
        return changed or has_recording

    def _write_current_if_dirty(self) -> None:
        if self._is_dirty():
            self._write_current()

    def _update_status(self) -> None:
        status = self.query_one("#status", Static)
        if self.current_path is None or self.session is None:
            status.update("No note selected  ·  Ctrl+N new note")
            return

        state = "unsaved" if self._is_dirty() else "saved"
        events = len(self.session.recorder.events)
        status.update(
            f"{self.current_path.name}  ·  {events} events  ·  {state}"
            "  ·  Ctrl+S save  ·  Ctrl+R replay"
        )

    # --- events ---------------------------------------------------------

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self.session is None:
            return
        record_change(self.session.recorder, event.text_area.text)
        self._update_status()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        event.stop()
        if 0 <= event.index < len(self.notes):
            self.load_note(self.notes[event.index])

    def on_unmount(self) -> None:
        # Never lose writing on quit. The dirty check keeps this cheap.
        self._write_current_if_dirty()

    # --- actions --------------------------------------------------------

    def action_toggle_sidebar(self) -> None:
        sidebar = self.query_one("#sidebar")
        handle = self.query_one(SidebarHandle)
        sidebar.toggle_class("-hidden")
        handle.toggle_class("-hidden")

    def action_save_note(self) -> None:
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return
        self._write_current()
        self._update_status()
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

        list_view = self.query_one("#note-list", ListView)
        list_view.append(ListItem(Label(path.stem, markup=False)))
        self.notes.append(path)
        list_view.index = len(self.notes) - 1
        self.load_note(path)

    def action_replay_note(self) -> None:
        if self.session is None or self.current_path is None:
            self.notify("No note open.", severity="warning")
            return

        self._write_current()
        self._update_status()
        story = self.session.story
        if story is None or not story.events:
            self.notify("Nothing recorded yet — start typing first.", severity="warning")
            return

        from .replay import ReplayScreen

        self.push_screen(ReplayScreen(self.current_path, story))

    def action_show_palette(self) -> None:
        self.push_screen(CommandPalette(), self._run_command)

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
            self.exit()


def main() -> None:
    InkTUI().run()


if __name__ == "__main__":
    main()
