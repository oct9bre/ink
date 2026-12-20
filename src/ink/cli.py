"""Ink's command line.

`ink log "text"` appends a line; `ink log today` shows the day. `log` is one
command that dispatches on its first word rather than a group, because a group
callback argument would swallow the subcommand names.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Annotated

import typer

from .core.render import display_error, style_typer_help
from .core.terminal import is_interactive
from .core.version import ink_version

style_typer_help()


class InkGroup(typer.core.TyperGroup):
    """Let ``ink <path|vault>`` fall through to ``ink open``.

    A positional argument on the root callback would swallow subcommand names —
    the same reason ``ink log`` dispatches on its first word. So the fallback
    lives here: a first token that is not a command becomes ``open``'s
    argument. Options are still parsed by Click before this runs, so
    ``--version`` and unknown flags behave exactly as before.
    """

    def resolve_command(self, ctx, args):
        if args and not args[0].startswith("-") and args[0] not in self.commands:
            return super().resolve_command(ctx, ["open", *args])
        return super().resolve_command(ctx, args)


app = typer.Typer(
    name="ink",
    help="Ink CLI: a quiet place for notes and logs in the terminal.",
    add_completion=True,
    cls=InkGroup,
)

note_app = typer.Typer(
    help="Create, read, edit and delete notes.",
    no_args_is_help=True,
)
app.add_typer(note_app, name="note")


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=lambda value: _show_version(value),
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Ink CLI: a quiet place for notes and logs in the terminal."""
    if ctx.invoked_subcommand is None:
        if is_interactive():
            _launch_tui()
        else:
            typer.echo(ctx.get_help())


def _show_version(value: bool) -> None:
    if value:
        typer.echo(f"ink {ink_version()}")
        raise typer.Exit()


# --- note commands ---


@note_app.command("new")
def note_new(name: str = typer.Argument(..., help="Title of the note to create.")):
    """Create a note and open it in your editor."""
    from .note.commands.new import create_note

    create_note(name)


@note_app.command("edit")
def note_edit(title: str = typer.Argument(..., help="Title of the note to edit.")):
    """Open an existing note in your editor."""
    from .note.commands.edit import edit_file

    edit_file(title)


@note_app.command("delete")
def note_delete(
    title: str = typer.Argument(..., help="Title of the note to delete."),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Delete without asking for confirmation.",
    ),
):
    """Delete a note."""
    from .note.commands.delete import delete_file

    delete_file(title, yes=yes)


@note_app.command("read")
def note_read(title: str = typer.Argument(..., help="Title of the note to read.")):
    """Read a note in the terminal."""
    from .note.commands.read import read_file

    read_file(title)


@note_app.command("glow")
def note_glow(title: str = typer.Argument(..., help="Title of the note to render.")):
    """Render a note with glow."""
    from .note.commands.glow import glow_file

    glow_file(title)


@note_app.command("select")
def note_select():
    """Pick a note with fzf and render it."""
    from .note.commands.select import fuzzy_select

    fuzzy_select()


@note_app.command("list")
def note_list():
    """List all notes in a table."""
    from .note.commands.list import list_all

    list_all()


@note_app.command("replay")
def note_replay(title: str = typer.Argument(..., help="Title of the note to replay.")):
    """Replay how a note was written."""
    from .note.commands.replay import replay_note

    replay_note(title)


# --- explore ---


@app.command("explore")
def explore(
    title: Annotated[
        str | None,
        typer.Argument(help="Note to start from (newest note when omitted)."),
    ] = None,
    directory: Annotated[
        str | None,
        typer.Option(
            "--dir",
            "-d",
            help="Directory of Markdown to explore instead of ~/.ink/notes.",
        ),
    ] = None,
):
    """Explore notes connected by \\[\\[wikilinks]]."""
    from .core.config import Config
    from .core.render import display_error
    from .core.utils import display_path
    from .core.vault import find_note, iter_notes, newest_note

    notes_dir = (
        Path(directory).expanduser().resolve()
        if directory is not None
        else Config("notes").path
    )

    if title is not None:
        start = find_note(notes_dir, title)
        if start is None:
            display_error(f"Note '{title}' not found in {display_path(notes_dir)}.")
            raise typer.Exit(code=1)
    else:
        start = newest_note(iter_notes(notes_dir))
        if start is None:
            display_error(
                f"No notes found to explore in {display_path(notes_dir)}."
            )
            raise typer.Exit(code=1)

    if not is_interactive():
        display_error("`ink explore` needs an interactive terminal.")
        raise typer.Exit(code=1)

    from .tui.explore import run_explore

    run_explore(notes_dir, start.stem)


# --- log commands ---

# One command rather than a group: `ink log "text"` has to accept arbitrary
# text, and a group callback argument would swallow `today`/`list`/`search`.

_LOG_HELP = (
    "Text to append to today's log. Use `ink log today`, `ink log list`, "
    "or `ink log search QUERY` to read it back."
)


@app.command("log")
def log_command(
    ctx: typer.Context,
    args: Annotated[list[str] | None, typer.Argument(help=_LOG_HELP)] = None,
):
    """Append a line to the log, or read it back."""
    if not args:
        typer.echo(ctx.get_help())
        return

    action, rest = args[0], args[1:]

    if action == "today" and not rest:
        from .log.commands.today import show_output

        show_output()
    elif action == "list" and not rest:
        from .log.commands.show import list_logs

        list_logs()
    elif action == "search":
        if not rest:
            display_error("`ink log search` needs a query.")
            raise typer.Exit(code=2)
        from .log.commands.show import search_logs

        search_logs(" ".join(rest))
    else:
        from .log.commands.log import get_logging

        get_logging(" ".join(args))


# --- app commands ---


def _launch_tui(note: Path | None = None, root: Path | None = None) -> None:
    from .tui.app import launch_tui

    launch_tui(note, root)


@app.command("open")
def open_target(
    target: Annotated[
        str | None,
        typer.Argument(
            help="A directory, a vault name, or a note title. Omit to open Ink's TUI."
        ),
    ] = None,
):
    """Open a note, a directory of Markdown, or a vault name in the TUI."""
    from .core.config import Config
    from .core.vault import VaultError, resolve_open_target

    if target is None:
        if not is_interactive():
            display_error("`ink open` needs an interactive terminal.")
            raise typer.Exit(code=1)
        _launch_tui()
        return

    try:
        opened = resolve_open_target(
            target,
            home=Path.home(),
            cwd=Path.cwd(),
            notes_dir=Config("notes").path,
        )
    except VaultError as exc:
        display_error(str(exc))
        raise typer.Exit(code=1) from None

    if not is_interactive():
        display_error("`ink open` needs an interactive terminal.")
        raise typer.Exit(code=1)
    _launch_tui(opened.note, opened.root)


@app.command("tui")
def tui():
    """Launch the interactive TUI."""
    if not is_interactive():
        display_error("`ink tui` needs an interactive terminal.")
        raise typer.Exit(code=1)

    _launch_tui()


def _silence_broken_pipe() -> None:
    try:
        sys.stdout.flush()
    except (BrokenPipeError, OSError):
        pass
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, sys.stdout.fileno())
    os.close(devnull)


def main() -> None:
    """Console-script entry point that leaves quietly when stdout closes."""
    try:
        app()
    except BrokenPipeError:
        _silence_broken_pipe()
        raise SystemExit(0) from None
