"""Ink's command line.

`ink log "text"` appends a line, `ink log` prints it, and piped stdin appends
one entry per line. The log command is one flat command rather than a group so
text can look like anything; read options are ordinary flags (`-n`, `-f`,
`-g`, `--today`, `--path`).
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


# --- shared rooms ---


def _launch_shared_tui(
    *,
    note: Path | None = None,
    port: int | None = None,
    bind: str = "0.0.0.0",
    name: str | None = None,
    join: str | None = None,
) -> None:
    from .tui.app import launch_shared

    launch_shared(note=note, port=port, bind=bind, name=name, join=join)


@app.command("share")
def share_command(
    title: Annotated[
        str,
        typer.Argument(help="Title or path of the note to share."),
    ],
    port: Annotated[
        int | None,
        typer.Option(
            "--port",
            "-p",
            min=1,
            max=65535,
            help="Port to listen on (default 4747 for Pulse's standalone page).",
        ),
    ] = None,
    bind: Annotated[
        str,
        typer.Option(
            "--bind",
            help="Address to listen on (default 0.0.0.0, your local network).",
        ),
    ] = "0.0.0.0",
    name: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Name shown beside your cursor (defaults to your OS username).",
        ),
    ] = None,
) -> None:
    """Open one note as a shared room for two writers."""
    from .core.config import Config
    from .core.share import (
        ShareError,
        pulse_module_available,
        resolve_name,
        resolve_share_note,
        run_pulse_host,
    )

    try:
        note = resolve_share_note(
            title,
            home=Path.home(),
            cwd=Path.cwd(),
            notes_dir=Config("notes").path,
        )
    except ShareError as exc:
        display_error(str(exc))
        raise typer.Exit(code=1) from None

    name = resolve_name(name)

    if not is_interactive():
        display_error("`ink share` needs an interactive terminal.")
        raise typer.Exit(code=1)

    if pulse_module_available():
        _launch_shared_tui(note=note, port=port, bind=bind, name=name)
        return

    try:
        code = run_pulse_host(note, port=port, bind=bind, name=name)
    except ShareError as exc:
        display_error(str(exc))
        raise typer.Exit(code=1) from None
    if code:
        raise typer.Exit(code=code)


@app.command("join")
def join_command(
    address: Annotated[
        str,
        typer.Argument(help="The address from the host's invite line."),
    ],
    name: Annotated[
        str | None,
        typer.Option(
            "--name",
            "-n",
            help="Name shown beside your cursor (defaults to your OS username).",
        ),
    ] = None,
) -> None:
    """Join someone's shared note in Ink."""
    from .core.share import (
        ShareError,
        check_reachable,
        pulse_module_available,
        resolve_name,
        run_pulse_join,
    )

    try:
        check_reachable(address)
    except ShareError as exc:
        display_error(str(exc))
        raise typer.Exit(code=1) from None

    name = resolve_name(name)

    if not is_interactive():
        display_error("`ink join` needs an interactive terminal.")
        raise typer.Exit(code=1)

    if pulse_module_available():
        _launch_shared_tui(join=address, name=name)
        return

    try:
        code = run_pulse_join(address, name=name)
    except ShareError as exc:
        display_error(str(exc))
        raise typer.Exit(code=1) from None
    if code:
        raise typer.Exit(code=code)


# --- log commands ---

# One flat command, like `logger` or `tail`: text is data, and reading is
# driven by flags rather than magic first words such as today/list/search.

_LOG_HELP = (
    "Text to append to today's log. With no text, print the log; when stdin "
    "is piped, append each line from stdin instead."
)


def _stdin_is_tty() -> bool:
    try:
        return sys.stdin.isatty()
    except (AttributeError, ValueError):
        return True


def _read_stdin() -> str:
    try:
        return sys.stdin.read()
    except (OSError, UnicodeError) as exc:
        display_error(f"Could not read stdin: {exc}")
        raise typer.Exit(code=1) from None


@app.command("log")
def log_command(
    args: Annotated[list[str] | None, typer.Argument(help=_LOG_HELP)] = None,
    count: Annotated[
        int | None,
        typer.Option(
            "-n",
            "--lines",
            min=0,
            help="Print only the last N entries.",
        ),
    ] = None,
    follow: Annotated[
        bool,
        typer.Option(
            "-f",
            "--follow",
            help="Wait for new entries as they are written.",
        ),
    ] = False,
    today: Annotated[
        bool,
        typer.Option("--today", help="Only show today's entries."),
    ] = False,
    grep: Annotated[
        str | None,
        typer.Option(
            "-g",
            "--grep",
            metavar="REGEX",
            help="Only show entries matching the regular expression.",
        ),
    ] = None,
    ignore_case: Annotated[
        bool,
        typer.Option(
            "-i",
            "--ignore-case",
            help="Make --grep case-insensitive.",
        ),
    ] = False,
    path_only: Annotated[
        bool,
        typer.Option("--path", help="Print the log file path and exit."),
    ] = False,
) -> None:
    """Append a line to the log, print it, or follow it."""
    from .log.commands.log import append_log_lines
    from .log.commands.show import (
        compile_pattern,
        follow_logs,
        log_storage,
        show_logs,
    )

    if ignore_case and grep is None:
        display_error("`--ignore-case` needs `--grep REGEX`.")
        raise typer.Exit(code=2)

    text = list(args or [])
    read_options = (
        count is not None
        or follow
        or today
        or grep is not None
    )

    if path_only:
        if text or read_options:
            display_error("`--path` cannot be combined with text or read options.")
            raise typer.Exit(code=2)
        typer.echo(str(log_storage().filepath))
        return

    if text:
        if read_options:
            display_error("Log text cannot be combined with read options.")
            raise typer.Exit(code=2)
        if text == ["-"]:
            data = _read_stdin()
            append_log_lines(
                [line for line in data.splitlines() if line.strip()]
            )
        else:
            append_log_lines([" ".join(text)])
        return

    if not read_options and not _stdin_is_tty():
        data = _read_stdin()
        if data:
            append_log_lines(
                [line for line in data.splitlines() if line.strip()]
            )
            return
        # An empty pipe behaves like a bare read.

    pattern = compile_pattern(grep, ignore_case)
    if follow:
        follow_logs(count=count, today=today, pattern=pattern)
    else:
        show_logs(count=count, today=today, pattern=pattern)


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
