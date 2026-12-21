from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import Result

from ink.core import share


def test_parse_address_accepts_host_and_host_port() -> None:
    assert share.parse_address("192.168.1.20") == ("192.168.1.20", 4747)
    assert share.parse_address(" 10.0.0.5:5000 ") == ("10.0.0.5", 5000)


@pytest.mark.parametrize(
    "address", ["", "   ", "host name", "host:abc", ":4747", "host:0", "host:99999"]
)
def test_parse_address_rejects_nonsense(address: str) -> None:
    with pytest.raises(share.ShareError):
        share.parse_address(address)


def test_resolve_share_note_finds_one_note_by_title_or_path(
    ink_home: Path,
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    note = notes / "letter.md"
    note.write_text("Dear old friend", encoding="utf-8")

    by_title = share.resolve_share_note(
        "letter", home=ink_home, cwd=ink_home, notes_dir=notes
    )
    by_path = share.resolve_share_note(
        str(note), home=ink_home, cwd=ink_home, notes_dir=notes
    )
    assert by_title == note
    assert by_path == note


def test_resolve_share_note_refuses_directories_and_missing_notes(
    ink_home: Path,
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    with pytest.raises(share.ShareError, match="directory"):
        share.resolve_share_note(
            str(notes), home=ink_home, cwd=ink_home, notes_dir=notes
        )
    with pytest.raises(share.ShareError, match="No note"):
        share.resolve_share_note(
            "missing", home=ink_home, cwd=ink_home, notes_dir=notes
        )


def test_pulse_commands_use_the_host_note_and_never_a_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(share, "_pulse_executable", lambda: "/usr/bin/pulse")
    note = tmp_path / "letter.md"

    host = share.pulse_host_command(note, port=5000, bind="127.0.0.1", name="Hans")
    join = share.pulse_join_command("192.168.1.20:5000", name="Amina")

    assert host == [
        "/usr/bin/pulse",
        "host",
        "--note",
        str(note),
        "--port",
        "5000",
        "--bind",
        "127.0.0.1",
        "--name",
        "Hans",
    ]
    assert join == [
        "/usr/bin/pulse",
        "join",
        "192.168.1.20:5000",
        "--name",
        "Amina",
    ]


def test_pulse_commands_explain_when_pulse_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(share, "_pulse_executable", lambda: None)

    with pytest.raises(share.ShareError, match="Pulse is not installed"):
        share.pulse_host_command(tmp_path / "letter.md")
    with pytest.raises(share.ShareError, match="Pulse is not installed"):
        share.pulse_join_command("127.0.0.1:4747")


def test_check_reachable_reports_a_closed_port() -> None:
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with pytest.raises(share.ShareError, match="Cannot reach"):
        share.check_reachable(f"127.0.0.1:{port}", timeout=0.2)


def _write_note(home: Path, title: str) -> Path:
    notes = home / ".ink" / "notes"
    notes.mkdir(parents=True, exist_ok=True)
    path = notes / f"{title}.md"
    path.write_text("Dear old friend", encoding="utf-8")
    return path


def test_share_command_requires_a_note_and_a_terminal(
    ink_home: Path,
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = invoke("share", "missing")
    assert result.exit_code == 1
    assert "No note" in result.output

    _write_note(ink_home, "letter")
    monkeypatch.setattr("ink.cli.is_interactive", lambda: False)
    result = invoke("share", "letter")
    assert result.exit_code == 1
    assert "needs an interactive terminal" in result.output


def test_share_command_launches_the_ink_room_when_pulse_is_available(
    ink_home: Path,
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    note = _write_note(ink_home, "letter")
    calls: list[dict[str, object]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr("ink.core.share.pulse_module_available", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_shared_tui", lambda **kwargs: calls.append(kwargs)
    )

    result = invoke("share", "letter", "--port", "5000", "--name", "Hans")

    assert result.exit_code == 0
    assert calls == [
        {"note": note, "port": 5000, "bind": "0.0.0.0", "name": "Hans"}
    ]


def test_share_command_falls_back_to_the_pulse_page_without_the_module(
    ink_home: Path,
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    note = _write_note(ink_home, "letter")
    launched: list[tuple[Path, int | None, str | None, str | None]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr("ink.core.share.pulse_module_available", lambda: False)
    monkeypatch.setattr(
        "ink.core.share.run_pulse_host",
        lambda note_path, *, port=None, bind=None, name=None: (
            launched.append((note_path, port, bind, name)) or 0
        ),
    )

    result = invoke("share", "letter")

    assert result.exit_code == 0
    assert launched == [(note, None, "0.0.0.0", None)]


def test_join_command_rejects_bad_addresses_before_opening_anything(
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    result = invoke("join", "not an address")
    assert result.exit_code == 1
    assert "cannot contain spaces" in result.output


def test_join_command_opens_the_ink_room_when_the_host_answers(
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, object]] = []
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr("ink.core.share.check_reachable", lambda address: None)
    monkeypatch.setattr("ink.core.share.pulse_module_available", lambda: True)
    monkeypatch.setattr(
        "ink.cli._launch_shared_tui", lambda **kwargs: calls.append(kwargs)
    )

    result = invoke("join", "127.0.0.1:5000", "--name", "Amina")

    assert result.exit_code == 0
    assert calls == [{"join": "127.0.0.1:5000", "name": "Amina"}]


def test_resolve_share_note_accepts_plain_text_without_md_suffix(
    ink_home: Path,
) -> None:
    notes = ink_home / ".ink" / "notes"
    notes.mkdir(parents=True)
    plain = notes / "letter"
    plain.write_text("# Just Markdown\n", encoding="utf-8")

    assert (
        share.resolve_share_note(
            str(plain), home=ink_home, cwd=ink_home, notes_dir=notes
        )
        == plain
    )


def test_writer_name_is_saved_and_reused_across_rooms(ink_home: Path) -> None:
    assert share.load_saved_name() is None
    assert share.resolve_name("Hans") == "Hans"
    assert share.load_saved_name() == "Hans"
    assert share.resolve_name(None) == "Hans"
    assert share.config_path() == ink_home / ".ink" / "share.json"


def test_share_and_join_cli_remember_an_explicit_name(
    ink_home: Path,
    invoke: Callable[..., Result],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    note = _write_note(ink_home, "letter")
    monkeypatch.setattr("ink.cli.is_interactive", lambda: True)
    monkeypatch.setattr("ink.core.share.pulse_module_available", lambda: True)
    monkeypatch.setattr("ink.core.share.check_reachable", lambda address: None)
    launched: list[dict[str, object]] = []
    monkeypatch.setattr(
        "ink.cli._launch_shared_tui", lambda **kwargs: launched.append(kwargs)
    )

    assert invoke("share", "letter", "--name", "Hans").exit_code == 0
    assert share.load_saved_name() == "Hans"
    assert invoke("join", "127.0.0.1:5000", "--name", "Amina").exit_code == 0
    assert share.load_saved_name() == "Amina"

    # The next room started without --name keeps the saved signature.
    assert invoke("share", "letter").exit_code == 0
    assert launched[-1]["name"] == "Amina"
    assert note.exists()
