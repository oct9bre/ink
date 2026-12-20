from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import Result


@pytest.fixture
def fake_editor(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Keep `note new` from launching a real editor; record what it opened."""
    opened: list[Path] = []

    def fake_launch(path: Path) -> bool:
        opened.append(path)
        return True

    monkeypatch.setattr("ink.note.commands.new.launch_editor", fake_launch)
    monkeypatch.setattr("ink.note.commands.new.resolve_editor", lambda: "true")
    monkeypatch.setattr("ink.note.commands.new.is_interactive", lambda: True)
    return opened


def test_help_lists_the_command_groups(invoke: Callable[..., Result]) -> None:
    result = invoke("--help")

    assert result.exit_code == 0
    assert "note" in result.output
    assert "log" in result.output
    assert "tui" in result.output


def test_bare_ink_prints_help_without_a_terminal(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: False)
    launched: list[object] = []
    monkeypatch.setattr(
        "ink.cli._launch_tui", lambda note=None: launched.append(note)
    )

    result = invoke()

    assert result.exit_code == 0
    assert "tui" in result.output
    assert launched == []


def test_bare_ink_opens_the_tui_in_a_terminal(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    launched: list[object] = []
    monkeypatch.setattr(
        "ink.cli._launch_tui", lambda note=None: launched.append(note)
    )

    result = invoke()

    assert result.exit_code == 0
    assert launched == [None]


def test_note_new_creates_the_file_and_opens_it(
    invoke: Callable[..., Result], ink_home: Path, fake_editor: list[Path]
) -> None:
    result = invoke("note", "new", "First Thought")

    note_path = ink_home / ".ink" / "notes" / "first-thought.md"
    assert result.exit_code == 0
    assert note_path.exists()
    assert "Created new note" in result.output
    assert fake_editor == [note_path]


def test_note_new_says_so_when_the_note_exists(
    invoke: Callable[..., Result], ink_home: Path, fake_editor: list[Path]
) -> None:
    invoke("note", "new", "First Thought")
    result = invoke("note", "new", "First Thought")

    assert result.exit_code == 0
    assert "already exists" in result.output


def test_note_new_without_a_terminal_exits_nonzero(
    invoke: Callable[..., Result], ink_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.note.commands.new.is_interactive", lambda: False)

    result = invoke("note", "new", "No Terminal")

    assert result.exit_code == 1
    assert "interactive terminal" in result.output
    assert not (ink_home / ".ink" / "notes" / "no-terminal.md").exists()


def test_note_new_falls_back_to_the_tui_without_an_editor(
    invoke: Callable[..., Result], ink_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.note.commands.new.is_interactive", lambda: True)
    monkeypatch.setattr("ink.note.commands.new.resolve_editor", lambda: None)
    launched: list[object] = []
    monkeypatch.setattr("ink.tui.app.launch_tui", launched.append)

    result = invoke("note", "new", "Fallback Note")

    note_path = ink_home / ".ink" / "notes" / "fallback-note.md"
    assert result.exit_code == 0
    assert note_path.exists()
    assert launched == [note_path]


def test_note_list_shows_created_notes(
    invoke: Callable[..., Result], fake_editor: list[Path]
) -> None:
    invoke("note", "new", "Meeting Notes")

    result = invoke("note", "list")

    assert result.exit_code == 0
    assert "meeting-notes" in result.output


def test_note_list_is_quiet_when_empty(invoke: Callable[..., Result]) -> None:
    result = invoke("note", "list")

    assert result.exit_code == 0
    assert "No notes found" in result.output


def test_note_read_shows_the_body(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    (notes / "hello.md").write_text("# Hello\n\nbody text\n", encoding="utf-8")

    result = invoke("note", "read", "Hello")

    assert result.exit_code == 0
    assert "body text" in result.output


def test_note_read_missing_note_exits_nonzero(invoke: Callable[..., Result]) -> None:
    result = invoke("note", "read", "Ghost")

    assert result.exit_code == 1
    assert "not found" in result.output


def test_note_delete_refuses_non_interactively_without_yes(
    invoke: Callable[..., Result], ink_home: Path, fake_editor: list[Path]
) -> None:
    invoke("note", "new", "Temporary")
    note_path = ink_home / ".ink" / "notes" / "temporary.md"

    result = invoke("note", "delete", "Temporary")

    assert result.exit_code == 1
    assert note_path.exists()
    assert "--yes" in result.output


def test_note_delete_removes_the_file_with_yes(
    invoke: Callable[..., Result], ink_home: Path, fake_editor: list[Path]
) -> None:
    invoke("note", "new", "Temporary")
    note_path = ink_home / ".ink" / "notes" / "temporary.md"

    result = invoke("note", "delete", "--yes", "Temporary")

    assert result.exit_code == 0
    assert not note_path.exists()
    assert "Deleted note" in result.output


def test_note_delete_missing_note_exits_nonzero(invoke: Callable[..., Result]) -> None:
    result = invoke("note", "delete", "Ghost")

    assert result.exit_code == 1
    assert "no note named" in result.output


def test_note_edit_missing_note_exits_nonzero(invoke: Callable[..., Result]) -> None:
    result = invoke("note", "edit", "Ghost")

    assert result.exit_code == 1
    assert "does not exist" in result.output


def test_note_edit_falls_back_to_the_tui_without_an_editor(
    invoke: Callable[..., Result], ink_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    note_path = notes / "existing.md"
    note_path.write_text("already here", encoding="utf-8")
    monkeypatch.setattr("ink.note.commands.edit.is_interactive", lambda: True)
    monkeypatch.setattr("ink.note.commands.edit.resolve_editor", lambda: None)
    launched: list[object] = []
    monkeypatch.setattr("ink.tui.app.launch_tui", launched.append)

    result = invoke("note", "edit", "Existing")

    assert result.exit_code == 0
    assert launched == [note_path]


def test_note_glow_without_glow_installed_exits_nonzero(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.note.commands.glow.shutil.which", lambda _: None)

    result = invoke("note", "glow", "Anything")

    assert result.exit_code == 1
    assert "not installed" in result.output


def test_log_writes_a_line_and_bare_log_reads_it_back(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    write = invoke("log", "a quick line")
    read = invoke("log")

    log_file = ink_home / ".ink" / "logs" / "logging.txt"
    assert write.exit_code == 0
    assert "a quick line" in log_file.read_text(encoding="utf-8")
    assert read.exit_code == 0
    assert "a quick line" in read.output


def test_log_empty_read_is_quiet(
    invoke: Callable[..., Result],
) -> None:
    result = invoke("log")

    assert result.exit_code == 0
    assert result.output == ""


def test_log_today_filters_by_the_stored_date(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    logs = ink_home / ".ink" / "logs"
    logs.mkdir(parents=True)
    (logs / "logging.txt").write_text(
        "2020-01-01 09:00 | old line\n", encoding="utf-8"
    )
    invoke("log", "today's line")

    result = invoke("log", "--today")

    assert result.exit_code == 0
    assert "today's line" in result.output
    assert "old line" not in result.output


def test_log_read_subcommand_words_are_plain_text(
    invoke: Callable[..., Result],
) -> None:
    invoke("log", "today")
    invoke("log", "list")
    invoke("log", "search")

    result = invoke("log")

    assert result.exit_code == 0
    assert "| today" in result.output
    assert "| list" in result.output
    assert "| search" in result.output


def test_log_limit_and_grep(invoke: Callable[..., Result]) -> None:
    invoke("log", "bought milk")
    invoke("log", "fixed the parser")
    invoke("log", "Fixed the parser again")

    limited = invoke("log", "-n", "1")
    found = invoke("log", "-g", "parser")
    sensitive = invoke("log", "-g", "Fixed")
    insensitive = invoke("log", "-i", "-g", "fixed")
    missing = invoke("log", "-g", "nothing-matches")

    assert limited.exit_code == 0
    assert "Fixed the parser again" in limited.output
    assert "bought milk" not in limited.output
    assert len(limited.output.splitlines()) == 1
    assert found.exit_code == 0
    assert "fixed the parser" in found.output
    assert "bought milk" not in found.output
    assert sensitive.exit_code == 0
    assert "Fixed the parser again" in sensitive.output
    assert "fixed the parser\n" not in sensitive.output
    assert insensitive.exit_code == 0
    assert "fixed the parser" in insensitive.output
    assert "Fixed the parser again" in insensitive.output
    assert missing.exit_code == 1
    assert missing.output == ""


def test_log_grep_rejects_an_invalid_pattern(
    invoke: Callable[..., Result],
) -> None:
    result = invoke("log", "-g", "[")

    assert result.exit_code == 2
    assert "Invalid search pattern" in result.output


def test_log_rejects_read_options_with_text(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    result = invoke("log", "--today", "hello")

    assert result.exit_code == 2
    assert "cannot be combined" in result.output
    assert not (ink_home / ".ink" / "logs" / "logging.txt").exists()


def test_log_reads_stdin_lines(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    result = invoke("log", input="from pipe\n\nsecond line\n")

    log_file = ink_home / ".ink" / "logs" / "logging.txt"
    stored = log_file.read_text(encoding="utf-8")
    assert result.exit_code == 0
    assert len(stored.splitlines()) == 2
    assert "| from pipe" in stored
    assert "| second line" in stored
    assert "| \n" not in stored


def test_log_dash_reads_stdin(invoke: Callable[..., Result]) -> None:
    result = invoke("log", "-", input="dash entry\n")

    read = invoke("log")
    assert result.exit_code == 0
    assert "dash entry" in read.output


def test_log_follow_streams_new_entries_and_exits_on_interrupt(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime

    from ink.core.utils import log_parser

    log_file = ink_home / ".ink" / "logs" / "logging.txt"
    log_file.parent.mkdir(parents=True)
    calls = 0

    def fake_sleep(_seconds: float) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            with log_file.open("a", encoding="utf-8") as handle:
                handle.write(log_parser("while following", datetime.now()) + "\n")
            return
        raise KeyboardInterrupt

    monkeypatch.setattr("ink.log.commands.show.time.sleep", fake_sleep)

    result = invoke("log", "-f", "-n", "0")

    assert result.exit_code == 130
    assert "while following" in result.output


def test_log_path_prints_the_file_without_creating_it(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    result = invoke("log", "--path")

    path = ink_home / ".ink" / "logs" / "logging.txt"
    assert result.exit_code == 0
    assert result.output.strip() == str(path)
    assert not path.exists()


def test_log_double_dash_appends_text_that_looks_like_an_option(
    invoke: Callable[..., Result],
) -> None:
    result = invoke("log", "--", "-n")
    read = invoke("log")

    assert result.exit_code == 0
    assert "| -n" in read.output


def test_log_path_rejects_combining_read_flags(
    invoke: Callable[..., Result],
) -> None:
    result = invoke("log", "--path", "--today")

    assert result.exit_code == 2
    assert "cannot be combined" in result.output


def test_log_ignore_case_requires_grep(invoke: Callable[..., Result]) -> None:
    result = invoke("log", "-i")

    assert result.exit_code == 2
    assert "needs `--grep REGEX`" in result.output


def test_log_help_lists_unix_options(invoke: Callable[..., Result]) -> None:
    result = invoke("log", "--help")

    assert result.exit_code == 0
    for option in ("--lines", "--follow", "--today", "--grep", "--path"):
        assert option in result.output


def test_tui_refuses_a_non_interactive_terminal(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)

    result = invoke("tui")

    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_tui_launches_when_interactive(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    launched: list[object] = []
    monkeypatch.setattr(
        "ink.cli._launch_tui", lambda note=None: launched.append(note)
    )

    result = invoke("tui")

    assert result.exit_code == 0
    assert launched == [None]


def test_note_replay_missing_note_exits_nonzero(invoke: Callable[..., Result]) -> None:
    result = invoke("note", "replay", "Ghost")

    assert result.exit_code == 1
    assert "not found" in result.output


def test_note_replay_without_a_recording_exits_nonzero(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    (notes / "silent.md").write_text("never recorded", encoding="utf-8")

    result = invoke("note", "replay", "Silent")

    assert result.exit_code == 1
    assert "No recording" in result.output


def test_note_replay_refuses_a_non_interactive_terminal(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from recho import ActionType, EchoEvent, Story, StoryHeader, StoryStorage

    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    note = notes / "written.md"
    note.write_text("a", encoding="utf-8")
    StoryStorage.save(
        Story(
            header=StoryHeader(title="written"),
            events=[EchoEvent(0.0, ActionType.INSERT, "a", position=0)],
        ),
        note.with_suffix(".story"),
    )

    result = invoke("note", "replay", "Written")

    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_top_level_version_option(invoke: Callable[..., Result]) -> None:
    result = invoke("--version")

    assert result.exit_code == 0
    assert result.output.startswith("ink ")


def test_note_read_invalid_encoding_exits_cleanly(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    (notes / "bad.md").write_bytes(b"\xff\xfe not utf8")

    result = invoke("note", "read", "Bad")

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Could not read note" in result.output


def test_note_read_directory_path_exits_cleanly(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    notes = ink_home / ".ink" / "notes"
    (notes / "dir.md").mkdir(parents=True)

    result = invoke("note", "read", "Dir")

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Could not read note" in result.output


def test_note_delete_directory_path_exits_cleanly(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    notes = ink_home / ".ink" / "notes"
    (notes / "dir.md").mkdir(parents=True)

    result = invoke("note", "delete", "--yes", "Dir")

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Could not delete note" in result.output


def test_log_invalid_encoding_exits_cleanly(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    logs = ink_home / ".ink" / "logs"
    logs.mkdir(parents=True)
    (logs / "logging.txt").write_bytes(b"\xff\xfe bad")

    result = invoke("log")

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Could not read log" in result.output


def test_log_directory_path_exits_cleanly(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    logs = ink_home / ".ink" / "logs"
    (logs / "logging.txt").mkdir(parents=True)

    result = invoke("log")

    assert result.exit_code == 1
    assert "Traceback" not in result.output
    assert "Could not read log" in result.output


def test_log_keeps_entries_one_physical_line(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    result = invoke("log", "line one\nline two")

    log_file = ink_home / ".ink" / "logs" / "logging.txt"
    assert result.exit_code == 0
    assert len(log_file.read_text(encoding="utf-8").splitlines()) == 1
    listed = invoke("log")
    assert listed.exit_code == 0
    assert len(listed.output.splitlines()) == 1
    assert "line two" in listed.output


def test_log_list_preserves_literal_markup_and_tabs(
    invoke: Callable[..., Result],
) -> None:
    text = "tabs\there [bold red]markup[/bold red]"
    invoke("log", text)

    result = invoke("log")

    assert result.exit_code == 0
    assert "\t" in result.output
    assert "[bold red]markup[/bold red]" in result.output


def test_log_list_does_not_pass_ansi_escapes_through(
    invoke: Callable[..., Result],
) -> None:
    invoke("log", "ansi \x1b[31mred\x1b[0m")

    result = invoke("log")

    assert result.exit_code == 0
    assert "\x1b[" not in result.output
    assert "\\x1b[31mred\\x1b[0m" in result.output


def test_log_rejects_an_over_long_entry(
    invoke: Callable[..., Result], ink_home: Path
) -> None:
    result = invoke("log", "x" * 4097)

    assert result.exit_code == 2
    assert "too long" in result.output
    assert not (ink_home / ".ink" / "logs" / "logging.txt").exists()


def test_note_select_without_fzf_exits_nonzero(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.note.commands.select.shutil.which", lambda _: None)

    result = invoke("note", "select")

    assert result.exit_code == 1
    assert "not installed" in result.output


def test_help_lists_explore(invoke: Callable[..., Result]) -> None:
    result = invoke("--help")

    assert result.exit_code == 0
    assert "explore" in result.output


def test_explore_missing_note_exits_nonzero(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)

    result = invoke("explore", "Ghost")

    assert result.exit_code == 1
    assert "not found" in result.output


def test_explore_without_notes_exits_nonzero(
    invoke: Callable[..., Result], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)

    result = invoke("explore")

    assert result.exit_code == 1
    assert "No notes found" in result.output


def test_explore_refuses_a_non_interactive_terminal(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    (notes / "welcome.md").write_text("Welcome\n", encoding="utf-8")
    monkeypatch.setattr("ink.cli.is_interactive", lambda: False)

    result = invoke("explore", "Welcome")

    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_explore_launches_on_the_named_note(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    (notes / "welcome.md").write_text("See [[journal]]\n", encoding="utf-8")
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    launched: list[tuple[Path, str]] = []
    monkeypatch.setattr(
        "ink.tui.explore.run_explore",
        lambda notes_dir, start_id: launched.append((notes_dir, start_id)),
    )

    result = invoke("explore", "Welcome")

    assert result.exit_code == 0
    assert launched == [(notes, "welcome")]


def test_explore_without_a_title_picks_the_newest_note(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os

    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    older = notes / "older.md"
    newer = notes / "newer.md"
    older.write_text("old\n", encoding="utf-8")
    newer.write_text("new\n", encoding="utf-8")
    os.utime(older, (1_000, 1_000))
    os.utime(newer, (2_000, 2_000))
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    launched: list[tuple[Path, str]] = []
    monkeypatch.setattr(
        "ink.tui.explore.run_explore",
        lambda notes_dir, start_id: launched.append((notes_dir, start_id)),
    )

    result = invoke("explore")

    assert result.exit_code == 0
    assert launched == [(notes, "newer")]


def _write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_bare_ink_opens_a_directory_as_a_vault(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "Projects" / "Study Vault"
    home_note = _write(vault / "Home.md", "# Home\n")
    _write(vault / "01 Foundations" / "Watershed.md", "rain\n")
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke(str(vault))

    assert result.exit_code == 0
    assert launched == [(home_note, vault)]


def test_bare_ink_opens_a_vault_by_name(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "Documents" / "Study Vault"
    home_note = _write(vault / "Home.md", "# Home\n")
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke("Study Vault")

    assert result.exit_code == 0
    assert launched == [(home_note, vault)]


def test_bare_ink_opens_a_note_path_in_its_folder(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "vault"
    note = _write(vault / "02 Rainfall" / "IDF.md", "# IDF\n")
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke(str(note))

    assert result.exit_code == 0
    assert launched == [(note, note.parent)]


def test_bare_ink_rejects_an_unknown_name(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    launched: list[object] = []
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append(note),
    )

    result = invoke("nothing-here")

    assert result.exit_code == 1
    assert "No note, directory, or vault named 'nothing-here'" in result.output
    assert launched == []


def test_bare_ink_refuses_a_vault_without_a_terminal(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "vault"
    _write(vault / "Home.md", "# Home\n")
    monkeypatch.setattr("ink.cli.is_interactive", lambda: False)

    result = invoke(str(vault))

    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_ink_open_named_note_from_ink_notes(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    note = _write(ink_home / ".ink" / "notes" / "first-thought.md", "hello\n")
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke("open", "First Thought")

    assert result.exit_code == 0
    assert launched == [(note, None)]


def test_explore_accepts_a_directory_and_resolves_a_vault_note(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "Projects" / "Study Vault"
    _write(
        vault / "Home.md",
        "# Home\n\nSee [[Watershed and the Hydrologic Cycle]].\n",
    )
    _write(
        vault / "01 Foundations" / "Watershed and the Hydrologic Cycle.md",
        "rain\n",
    )
    launched: list[tuple[Path, str]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.tui.explore.run_explore",
        lambda notes_dir, start_id: launched.append((notes_dir, start_id)),
    )

    result = invoke("explore", "--dir", str(vault), "Watershed and the Hydrologic Cycle")

    assert result.exit_code == 0
    assert launched == [(vault.resolve(), "Watershed and the Hydrologic Cycle")]


def test_explore_dir_without_notes_exits_nonzero(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    empty = ink_home / "empty"
    empty.mkdir()
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)

    result = invoke("explore", "--dir", str(empty))

    assert result.exit_code == 1
    assert "No notes found" in result.output


def test_ink_open_without_a_target_opens_inks_tui(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke("open")

    assert result.exit_code == 0
    assert launched == [(None, None)]


def test_ink_open_without_a_target_refuses_without_a_terminal(
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: False)

    result = invoke("open")

    assert result.exit_code == 1
    assert "interactive terminal" in result.output


def test_ink_open_resolves_a_note_named_under_a_vault(
    invoke: Callable[..., Result],
    ink_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vault = ink_home / "Projects" / "Study Vault"
    _write(vault / "Home.md", "# Home\n")
    note = _write(vault / "01 Foundations" / "Watershed.md", "# Watershed\n")
    launched: list[tuple[Path | None, Path | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_tui",
        lambda note=None, root=None: launched.append((note, root)),
    )

    result = invoke("open", "Study Vault/01 Foundations/Watershed.md")

    assert result.exit_code == 0
    assert launched == [(note.resolve(), vault.resolve())]
