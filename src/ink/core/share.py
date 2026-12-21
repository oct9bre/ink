"""Open one Ink note as a Pulse room, or join someone else's.

Pulse is an optional door: Ink works offline without it. When the ``pulse``
package is importable Ink opens its own shared room with Pulse's engine;
otherwise it falls back to the ``pulse`` executable if one is installed. Only
the host ever sees the note's path; a guest receives the note's base name and
a live connection.
"""

from __future__ import annotations

import getpass
import json
import shutil
import socket
import subprocess
from pathlib import Path

from .storage import atomic_write_text
from .utils import display_path
from .vault import VaultError, is_note_file, is_text_file, resolve_open_target

DEFAULT_PULSE_PORT = 4747


class ShareError(Exception):
    """A note or room that cannot be shared, with a message for the terminal."""


def default_writer_name() -> str:
    """The name shown beside a cursor when nothing has been configured."""
    try:
        name = getpass.getuser()
    except Exception:  # noqa: BLE001 - fall back to a quiet generic name
        name = ""
    return name.strip() or "writer"


def config_path() -> Path:
    """Ink's small share settings file (currently only the writer's name)."""
    return Path.home() / ".ink" / "share.json"


def _clean_name(name: object) -> str | None:
    if not isinstance(name, str):
        return None
    cleaned = " ".join(name.split()).strip()
    return cleaned or None


def load_saved_name() -> str | None:
    """The writer name configured by an earlier ``--name`` or dialog."""
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return _clean_name(data.get("name"))


def save_name(name: str) -> str | None:
    """Persist the writer name as the default for later rooms."""
    cleaned = _clean_name(name)
    if cleaned is None:
        return None
    path = config_path()
    data: dict[str, object] = {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data = loaded
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    data["name"] = cleaned
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            path, json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        )
    except OSError:
        # A read-only home must not stop a room from opening.
        pass
    return cleaned


def resolve_name(explicit: str | None = None) -> str | None:
    """Resolve CLI/dialog name, remembering an explicit choice.

    Returns ``None`` when nothing has been configured so the caller can keep
    its own default (and the TUI can ask on first use). An explicit ``--name``
    is saved so the next room started without one keeps the same signature.
    """
    if explicit is not None:
        cleaned = save_name(explicit)
        if cleaned is not None:
            return cleaned
    return load_saved_name()


def parse_address(address: str) -> tuple[str, int]:
    """Parse ``HOST`` or ``HOST:PORT`` the same way Pulse does."""
    text = address.strip()
    if not text:
        raise ShareError("Give the address from the host's invite line.")
    if any(character.isspace() for character in text):
        raise ShareError("An address cannot contain spaces.")
    if ":" in text:
        host, raw_port = text.rsplit(":", 1)
        if not host or not raw_port.isdigit():
            raise ShareError("Use HOST or HOST:PORT, for example 192.168.1.20:4747.")
        port = int(raw_port)
        if not 1 <= port <= 65535:
            raise ShareError("Port must be between 1 and 65535.")
        return host, port
    return text, DEFAULT_PULSE_PORT


def check_reachable(address: str, *, timeout: float = 3.0) -> tuple[str, int]:
    """Fail early with a clear message when no room answers at ``address``."""
    host, port = parse_address(address)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise ShareError(f"Cannot reach {host}:{port}: {reason}") from None
    return host, port


def resolve_share_note(
    target: str,
    *,
    home: Path,
    cwd: Path,
    notes_dir: Path,
) -> Path:
    """Resolve one existing Markdown note to share, never a whole vault."""
    raw = target.strip()
    if not raw:
        raise ShareError("Name the note to share.")

    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = cwd / candidate
    try:
        if candidate.is_dir():
            path = candidate.resolve()
            raise ShareError(
                f"{display_path(path)} is a directory. Name one note to share."
            )
    except OSError:
        pass

    try:
        opened = resolve_open_target(
            raw,
            home=home,
            cwd=cwd,
            notes_dir=notes_dir,
        )
    except VaultError as exc:
        raise ShareError(str(exc)) from None

    note = opened.note
    if (
        note is None
        or not note.is_file()
        or not (is_note_file(note) or is_text_file(note))
    ):
        raise ShareError(f"No note named '{raw}' to share.")
    return note


def pulse_module_available() -> bool:
    """Whether Pulse's shared-document engine can be imported in-process."""
    try:
        from pulse.session import PulseServer, PulseSession
    except ImportError:
        return False
    return hasattr(PulseSession, "apply_text") and hasattr(PulseServer, "start")


def _pulse_executable() -> str | None:
    return shutil.which("pulse")


def pulse_host_command(
    note: Path,
    *,
    port: int | None = None,
    bind: str | None = None,
    name: str | None = None,
) -> list[str]:
    """Build the standalone ``pulse host --note`` command."""
    executable = _pulse_executable()
    if executable is None:
        raise ShareError(
            "Pulse is not installed. Ink works fine alone; to share a note, "
            "install pulse-cli and make sure `pulse` is on your PATH."
        )
    command = [executable, "host", "--note", str(note)]
    if port is not None:
        command.extend(["--port", str(port)])
    if bind is not None:
        command.extend(["--bind", bind])
    if name is not None:
        command.extend(["--name", name])
    return command


def pulse_join_command(address: str, *, name: str | None = None) -> list[str]:
    """Build the standalone ``pulse join`` command."""
    executable = _pulse_executable()
    if executable is None:
        raise ShareError(
            "Pulse is not installed. Ink works fine alone; to join a shared "
            "note, install pulse-cli and make sure `pulse` is on your PATH."
        )
    command = [executable, "join", address]
    if name is not None:
        command.extend(["--name", name])
    return command


def _run(command: list[str]) -> int:
    try:
        completed = subprocess.run(command, check=False)
    except OSError as exc:
        raise ShareError(f"Could not launch Pulse: {exc}") from None
    return completed.returncode


def run_pulse_host(
    note: Path,
    *,
    port: int | None = None,
    bind: str | None = None,
    name: str | None = None,
) -> int:
    """Open the note in Pulse's standalone shared page."""
    return _run(pulse_host_command(note, port=port, bind=bind, name=name))


def run_pulse_join(address: str, *, name: str | None = None) -> int:
    """Join a room in Pulse's standalone shared page."""
    return _run(pulse_join_command(address, name=name))


__all__ = [
    "DEFAULT_PULSE_PORT",
    "ShareError",
    "check_reachable",
    "config_path",
    "default_writer_name",
    "load_saved_name",
    "parse_address",
    "pulse_host_command",
    "pulse_join_command",
    "pulse_module_available",
    "resolve_name",
    "resolve_share_note",
    "run_pulse_host",
    "run_pulse_join",
    "save_name",
]
