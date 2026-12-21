"""Open somebody else's directory of Markdown as a vault.

Ink's own notes live flat in ``~/.ink/notes``. A vault is any directory of
Markdown — an Obsidian vault, a study folder, a repository of notes. Nothing
is converted and no frontmatter is added, so the rules here are only about
*finding* things: read recursively, skip dot-directories (``.obsidian``,
``.git``, ``.trash``), and never mistake a ``.story`` sidecar for a note.

The module is pure with respect to the terminal: it reads the filesystem and
returns paths, and the CLI decides what to say about them.
"""

from __future__ import annotations

import codecs
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .utils import display_path, slugify

# Where a bare vault name is looked for. Only names are searched; an explicit
# path is taken exactly as given, so guessing never overrides a decision.
SEARCH_BASES = ("Documents", "Projects", "Desktop", "Notes", "vaults")
SEARCH_DEPTH = 2

# Characters a filename cannot carry on the platforms Ink runs on. Spaces are
# kept: a vault is titled the way its author titles it, not slugified.
_UNSAFE_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


class VaultError(Exception):
    """A target that cannot be opened, with a message fit for the terminal."""


class AmbiguousVault(VaultError):
    """A bare name that matches more than one directory holding notes."""

    def __init__(self, name: str, candidates: list[Path]) -> None:
        self.name = name
        self.candidates = candidates
        listed = ", ".join(display_path(path) for path in candidates)
        super().__init__(
            f"'{name}' matches more than one vault: {listed}. Give a path."
        )


@dataclass(frozen=True)
class OpenTarget:
    """What ``ink <target>`` should open.

    ``root`` is the vault to read; ``None`` means Ink's own notes space.
    """

    root: Path | None = None
    note: Path | None = None

    @property
    def is_vault(self) -> bool:
        return self.root is not None


def is_note_file(path: Path) -> bool:
    """A Markdown note by extension, not a sidecar or a hidden file."""
    return path.suffix.lower() == ".md" and not path.name.startswith(".")


def is_text_file(path: Path, *, sample_size: int = 8192) -> bool:
    """Whether an arbitrary file reads as plain text, whatever its suffix.

    Markdown usually ends in ``.md``, but a note dragged in as ``letter`` or
    ``draft.txt`` is still Markdown inside. An explicit path is accepted on
    its content; vault listings stay on :func:`is_note_file` so a folder of
    source code or logs does not become an accidental notebook. Ink's own
    ``.story`` sidecars are never notes.
    """
    if path.name.startswith(".") or path.suffix.lower() == ".story":
        return False
    try:
        with path.open("rb") as handle:
            chunk = handle.read(sample_size)
    except OSError:
        return False
    if not chunk:
        return True
    if b"\x00" in chunk:
        return False
    try:
        decoded = codecs.getincrementaldecoder("utf-8")().decode(chunk, final=False)
    except UnicodeDecodeError:
        return False
    if not decoded:
        return True
    controls = sum(
        1
        for char in decoded
        if ord(char) < 0x20 and char not in "\t\n\r"
    )
    return controls / len(decoded) < 0.05


def _walk(root: Path) -> Iterator[tuple[Path, list[str], list[str]]]:
    """``os.walk`` without dot-directories and without following symlinks."""
    if not root.is_dir():
        return
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
        yield Path(directory), dirnames, filenames


def iter_notes(root: Path, *, recursive: bool = True) -> list[Path]:
    """Markdown notes under ``root``, sorted by their path inside it."""
    if not root.is_dir():
        return []
    if not recursive:
        try:
            entries = [path for path in root.iterdir() if is_note_file(path)]
        except OSError:
            return []
        return sorted(
            (path for path in entries if path.is_file()),
            key=lambda path: path.name.casefold(),
        )

    notes: list[Path] = []
    for directory, _dirnames, filenames in _walk(root):
        for name in filenames:
            path = directory / name
            if not is_note_file(path):
                continue
            try:
                if path.is_file():
                    notes.append(path)
            except OSError:
                continue
    return sorted(
        notes, key=lambda path: path.relative_to(root).as_posix().casefold()
    )


def note_paths(root: Path) -> dict[str, Path]:
    """One path per stem; duplicate stems prefer the shallower file.

    Wikilinks address notes by stem, so a vault with two ``Home.md`` files has
    to choose one. The shallower file wins (the root note over a nested copy),
    and ties keep the alphabetical order of :func:`iter_notes`.
    """
    chosen: dict[str, Path] = {}
    for path in iter_notes(root):
        depth = len(path.relative_to(root).parts)
        current = chosen.get(path.stem)
        if current is None or depth < len(current.relative_to(root).parts):
            chosen[path.stem] = path
    return chosen


def has_notes(root: Path) -> bool:
    """Whether ``root`` holds at least one Markdown note, stopping at the first."""
    for _directory, _dirnames, filenames in _walk(root):
        if any(is_note_file(Path(name)) for name in filenames):
            return True
    return False


def newest_note(notes: list[Path]) -> Path | None:
    """The most recently modified note, ignoring ones that cannot be stat'ed."""
    best: Path | None = None
    best_time = float("-inf")
    for path in notes:
        try:
            when = path.stat().st_mtime
        except OSError:
            continue
        if when > best_time:
            best, best_time = path, when
    return best


def start_note(root: Path) -> Path | None:
    """Where a vault opens: a root ``Home`` note, else the newest note."""
    notes = iter_notes(root)
    for path in notes:
        if path.parent == root and path.stem.casefold() == "home":
            return path
    return newest_note(notes)


def find_note(root: Path, title: str) -> Path | None:
    """A note by filename (vault style) or by Ink's slug (``~/.ink/notes``)."""
    direct = root / title
    if is_note_file(direct):
        try:
            if direct.is_file():
                return direct
        except OSError:
            pass

    slugged = root / f"{slugify(title)}.md"
    try:
        if slugged.is_file():
            return slugged
    except OSError:
        pass

    wanted = title.casefold()
    for path in iter_notes(root):
        if path.stem.casefold() == wanted:
            return path
    return None


def note_filename(title: str) -> str:
    """A vault note's filename: the title itself, minus path-hostile characters."""
    cleaned = _UNSAFE_NAME.sub("", title)
    cleaned = " ".join(cleaned.split()).strip(" .")
    return f"{cleaned or 'Untitled'}.md"


def _match_under(base: Path, name: str) -> list[Path]:
    """Directories named ``name`` at ``base`` and up to ``SEARCH_DEPTH`` below it."""
    matches: list[Path] = []
    if not base.is_dir():
        return matches

    direct = base / name
    if direct.is_dir():
        matches.append(direct)
    if SEARCH_DEPTH < 1:
        return matches

    level = [base]
    for _ in range(SEARCH_DEPTH):
        next_level: list[Path] = []
        for directory in level:
            try:
                children = [
                    child
                    for child in directory.iterdir()
                    if child.is_dir() and not child.name.startswith(".")
                ]
            except OSError:
                continue
            for child in children:
                candidate = child / name
                if candidate.is_dir():
                    matches.append(candidate)
                next_level.append(child)
        level = next_level
    return matches


def _candidates(name: str, home: Path, cwd: Path) -> list[Path]:
    bases = [cwd, home]
    bases.extend(home / base for base in SEARCH_BASES)

    found: list[Path] = []
    seen: set[Path] = set()
    for base in bases:
        for path in _match_under(base, name):
            try:
                resolved = path.resolve()
            except OSError:
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            found.append(resolved)
    return found


def find_vault(name: str, *, home: Path, cwd: Path) -> Path | None:
    """Resolve a bare name to the one directory holding notes, if there is one."""
    matches = [path for path in _candidates(name, home, cwd) if has_notes(path)]
    if not matches:
        return None
    if len(matches) > 1:
        raise AmbiguousVault(name, matches)
    return matches[0]


def _within_named_vault(
    raw: str, *, home: Path, cwd: Path
) -> OpenTarget | None:
    """Resolve ``Vault name/relative/path`` against a discovered vault.

    The slash form is how a note inside a vault is named in the docs; a path
    relative to the current directory was already tried and did not exist, so
    the first component is looked up like a bare vault name. The vault root
    stays the root so ``[[wikilinks]]`` across the whole vault still resolve.
    """
    head, separator, tail = raw.partition("/")
    if not separator or not head or not tail:
        return None

    vault = find_vault(head, home=home, cwd=cwd)
    if vault is None:
        return None

    candidate = (vault / tail).resolve()
    try:
        candidate.relative_to(vault)
    except ValueError:
        return None

    if candidate.is_file() and is_note_file(candidate):
        return OpenTarget(root=vault, note=candidate)

    if candidate.is_dir():
        return OpenTarget(
            root=vault,
            note=start_note(candidate) or start_note(vault),
        )

    if candidate.suffix == "":
        with_md = candidate.with_name(candidate.name + ".md")
        if with_md.is_file():
            return OpenTarget(root=vault, note=with_md)

    return None


def resolve_open_target(
    target: str, *, home: Path, cwd: Path, notes_dir: Path
) -> OpenTarget:
    """Decide what ``ink <target>`` opens: a vault, a note, or nothing.

    An explicit path is honoured as given — a directory opens as a vault even
    when it is empty, because that is a place to start writing. A bare name is
    only a guess, so it has to match a directory that actually holds notes.
    """
    raw = target.strip()
    if not raw:
        raise VaultError("Give a directory, a vault name, or a note title.")

    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = cwd / path
    path = path.resolve()

    if path.is_dir():
        return OpenTarget(root=path, note=start_note(path))

    if path.is_file():
        if not is_note_file(path) and not is_text_file(path):
            raise VaultError(f"{display_path(path)} is not a text note.")
        return OpenTarget(root=path.parent, note=path)

    named = _within_named_vault(raw, home=home, cwd=cwd)
    if named is not None:
        return named

    found = find_vault(raw, home=home, cwd=cwd)
    if found is not None:
        return OpenTarget(root=found, note=start_note(found))

    note = notes_dir / f"{slugify(raw)}.md"
    try:
        if note.is_file():
            return OpenTarget(root=None, note=note)
    except OSError:
        pass

    raise VaultError(f"No note, directory, or vault named '{raw}'.")


__all__ = [
    "AmbiguousVault",
    "OpenTarget",
    "VaultError",
    "find_note",
    "find_vault",
    "has_notes",
    "is_note_file",
    "is_text_file",
    "iter_notes",
    "newest_note",
    "note_filename",
    "note_paths",
    "resolve_open_target",
    "start_note",
]
