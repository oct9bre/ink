from typing import ClassVar

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.events import MouseDown, MouseMove, MouseUp
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import ContentSwitcher, Footer, Header, Label, Static


class CommandPalette(ModalScreen):
    """A modal popup to show commands."""
    CSS = """
    CommandPalette {
        align: center middle;
    }
    #palette-container {
        width: 50%;
        height: 50%;
        background: #1f2335;
        border: solid #7aa2f7;
        padding: 1;
    }
    """
    def compose(self) -> ComposeResult:
        with Container(id="palette-container"):
            yield Label("COMMAND PALETTE (In Progress)")
            yield Static("b - Toggle Sidebar")
            yield Static("C-k - Close Palette")

    def on_key(self, event):
        if event.key == "ctrl+k" or event.key == "escape":
            self.dismiss()

class SidebarHandle(Widget):
    """A handle to resize the sidebar."""
    def render(self):
        return "│"

class InkTUI(App):
    CSS = """
    Screen { background: #1a1b26; }
    Header { background: #24283b; color: #7aa2f7; }
    
    #sidebar { 
        width: 25; 
        border-right: solid #414868; 
        background: #1f2335;
    }
    
    #sidebar.-hidden { display: none; }
    SidebarHandle.-hidden { display: none; }
    
    SidebarHandle {
        width: 1;
        background: #414868;
        &:hover { background: #7aa2f7; }
    }

    #work_area { width: 1fr; background: #1a1b26; }
    #ghost_log { height: 20%; border-top: solid #414868; background: #1f2335; padding: 0 1; }
    Footer { background: #24283b; }
    """

    BINDINGS: ClassVar[list[tuple[str, str, str]]] = [
        ("b", "toggle_sidebar", "Toggle Sidebar"),
        ("ctrl+k", "show_palette", "Commands"),
    ]

    def __init__(self):
        super().__init__()
        self.resizing = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal():
            yield Container(id="sidebar")
            yield SidebarHandle()
            with Vertical(id="work_area"):
                with ContentSwitcher(initial="home"):
                    yield Container(Static("Welcome to your HUD. Drag the handle to resize!"), id="home")
                yield Container(Static("Ghost logs..."), id="ghost_log")
        yield Footer()

    def on_mouse_down(self, event: MouseDown) -> None:
        if isinstance(event.widget, SidebarHandle):
            self.resizing = True
            self.capture_mouse()

    def on_mouse_up(self, event: MouseUp) -> None:
        self.resizing = False
        self.release_mouse()

    def on_mouse_move(self, event: MouseMove) -> None:
        if self.resizing:
            new_width = max(10, min(80, event.x))
            sidebar = self.query_one("#sidebar")
            sidebar.styles.width = new_width

    def action_toggle_sidebar(self) -> None:
        sidebar = self.query_one("#sidebar")
        handle = self.query_one(SidebarHandle)
        sidebar.toggle_class("-hidden")
        handle.toggle_class("-hidden")

    def action_show_palette(self) -> None:
        self.push_screen(CommandPalette())

if __name__ == "__main__":
    InkTUI().run()
