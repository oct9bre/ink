"""The package version, resolved from installed metadata."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version


def ink_version() -> str:
    try:
        return version("ink-cli")
    except PackageNotFoundError:
        return "dev"
