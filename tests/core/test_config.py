from __future__ import annotations

from pathlib import Path

from ink.core.config import Config, fzf_options


def test_namespace_resolves_under_the_home_directory(ink_home: Path) -> None:
    config = Config("notes")

    assert config.namespace == "notes"
    assert config.base_dir == ink_home / ".ink"
    assert config.path == ink_home / ".ink" / "notes"


def test_different_namespaces_share_the_base_directory(ink_home: Path) -> None:
    notes = Config("notes")
    logs = Config("logs")

    assert notes.base_dir == logs.base_dir
    assert notes.path != logs.path


def test_fzf_preview_points_at_the_notes_directory(tmp_path: Path) -> None:
    options = fzf_options(tmp_path)

    preview = options[options.index("--preview") + 1]
    assert str(tmp_path) in preview
    assert "glow" in preview


def test_fzf_prompt_uses_the_quiet_ink_voice(tmp_path: Path) -> None:
    options = fzf_options(tmp_path)

    assert options[options.index("--prompt") + 1] == "▸ Select note: "
