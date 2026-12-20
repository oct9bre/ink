from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from ink.core import editor


def test_resolve_editor_prefers_visual_over_editor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VISUAL", "sh")
    monkeypatch.setenv("EDITOR", "true")

    assert editor.resolve_editor() == "sh"


def test_resolve_editor_falls_back_when_no_editor_is_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setattr(
        editor.shutil,
        "which",
        lambda name: "/usr/bin/nano" if name == "nano" else None,
    )

    assert editor.resolve_editor() == "nano"


def test_resolve_editor_does_not_hide_a_missing_configured_editor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.setenv("EDITOR", "ink-editor-that-does-not-exist")
    monkeypatch.setattr(
        editor.shutil,
        "which",
        lambda name: "/usr/bin/nano" if name == "nano" else None,
    )

    assert editor.resolve_editor() is None


def test_editor_command_explains_when_no_editor_exists(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.setattr(editor.shutil, "which", lambda _: None)

    assert editor.editor_command() is None
    assert "No editor was found" in capsys.readouterr().err


def test_launch_editor_uses_the_editor_env_var(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "note.md"
    target.write_text("hello\n", encoding="utf-8")
    calls: list[list[str]] = []

    monkeypatch.setenv("EDITOR", "true")
    monkeypatch.setattr(editor, "is_interactive", lambda: True)
    monkeypatch.setattr(
        editor.subprocess, "run", lambda cmd, check: calls.append(cmd)
    )

    assert editor.launch_editor(target) is True
    assert calls == [["true", str(target)]]


def test_launch_editor_refuses_a_non_interactive_terminal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("EDITOR", "true")
    monkeypatch.setattr(editor, "is_interactive", lambda: False)

    assert editor.launch_editor(tmp_path / "note.md") is False
    assert "interactive terminal" in capsys.readouterr().err


def test_launch_editor_reports_a_missing_editor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EDITOR", "ink-editor-that-does-not-exist")

    assert editor.launch_editor(tmp_path / "note.md") is False


def test_launch_editor_reports_a_failed_editor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EDITOR", "true")
    monkeypatch.setattr(editor, "is_interactive", lambda: True)

    def explode(cmd: list[str], check: bool) -> None:
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(editor.subprocess, "run", explode)

    assert editor.launch_editor(tmp_path / "note.md") is False
