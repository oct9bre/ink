"""Remove Soul directives from Ink's rendered Markdown views.

Soul writes effects as block directive fences (``::: fade ...`` … ``:::``) and
inline tags (``[fade:duration=0.5]prose[/fade]``). Those markers drive Soul
playback, but a plain Markdown preview should show the prose, not the effect
syntax or its colour options.

The helpers here are pure and do not import the optional ``soul`` package.
Code fences and inline code are left untouched. ``mask_soul_markup`` preserves
text length so the editor's highlighter can ignore directive colours without
losing source offsets.
"""

from __future__ import annotations

import re

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_TAG_TOKEN_RE = re.compile(
    r"\[(?:/(?P<close>[A-Za-z][\w-]*)"
    r"|(?P<open>[A-Za-z][\w-]*)(?P<params>:[^\]]*)?)\]"
)

#: Soul's built-in directive names. Plugins can be recognised by their `:params`.
_SOUL_DIRECTIVES = frozenset(
    {
        "fade",
        "type",
        "pause",
        "pulse",
        "reveal",
        "sweep",
        "glitch",
        "erode",
        "echo",
        "blink",
        "untype",
        "strike",
        "assemble",
        "flash",
        "falter",
    }
)


def _protected_positions(text: str) -> bytearray:
    """Mark fenced code blocks and inline code spans as untouchable."""
    protected = bytearray(len(text))
    offset = 0
    in_fence = False
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip("\r\n")
        fence = bool(_FENCE_RE.match(content))
        if fence or in_fence:
            for index in range(offset, offset + len(raw)):
                protected[index] = 1
            if fence:
                in_fence = not in_fence
        else:
            for match in _INLINE_CODE_RE.finditer(content):
                start = offset + match.start()
                end = offset + match.end()
                for index in range(start, end):
                    protected[index] = 1
        offset += len(raw)
    return protected


def _directive_lines(text: str) -> list[tuple[int, int]]:
    """Ranges for ``:::`` fence lines, including their trailing newlines."""
    ranges: list[tuple[int, int]] = []
    offset = 0
    in_fence = False
    in_directive = False
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip("\r\n")
        stripped = content.strip()
        if _FENCE_RE.match(content):
            in_fence = not in_fence
        elif not in_fence:
            if in_directive:
                if stripped == ":::":
                    ranges.append((offset, offset + len(raw)))
                    in_directive = False
            elif stripped.startswith(":::") and stripped != ":::":
                ranges.append((offset, offset + len(raw)))
                in_directive = True
            elif stripped == ":::":
                ranges.append((offset, offset + len(raw)))
        offset += len(raw)
    return ranges


def _at_line_start(text: str, position: int) -> bool:
    line_start = text.rfind("\n", 0, position) + 1
    return bool(re.fullmatch(r" {0,3}", text[line_start:position]))


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(ranges):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _soul_marker_ranges(text: str) -> list[tuple[int, int]]:
    """Return character ranges of Soul directive fences and tag markers."""
    if not text:
        return []
    protected = _protected_positions(text)
    directive_lines = _directive_lines(text)
    skip = bytearray(protected)
    for start, end in directive_lines:
        for index in range(start, end):
            skip[index] = 1

    marker_ranges = list(directive_lines)
    stack: list[tuple[str, int, int, bool]] = []
    for match in _TAG_TOKEN_RE.finditer(text):
        if skip[match.start()]:
            continue
        close = match.group("close")
        if close is not None:
            key = close.casefold()
            for index in range(len(stack) - 1, -1, -1):
                name, start, end, removable = stack[index]
                if name == key:
                    if removable:
                        marker_ranges.append((start, end))
                        marker_ranges.append((match.start(), match.end()))
                    del stack[index:]
                    break
            continue
        name = match.group("open")
        params = match.group("params") or ""
        removable = bool(params) or name.casefold() in _SOUL_DIRECTIVES
        stack.append((name.casefold(), match.start(), match.end(), removable))

    # Soul also accepts a block-level tag whose closing marker is omitted.
    for _name, start, end, removable in stack:
        if removable and _at_line_start(text, start):
            marker_ranges.append((start, end))

    marker_ranges = _merge_ranges(marker_ranges)
    return _drop_marker_only_lines(text, marker_ranges)


def _drop_marker_only_lines(
    text: str, ranges: list[tuple[int, int]]
) -> list[tuple[int, int]]:
    """Drop newlines on lines left empty after removing inline tag markers."""
    if not ranges:
        return ranges
    extra: list[tuple[int, int]] = []
    offset = 0
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip("\r\n")
        content_end = offset + len(content)
        line_end = offset + len(raw)
        overlapping = [
            (max(start, offset), min(end, content_end))
            for start, end in ranges
            if start < content_end and end > offset
        ]
        if overlapping:
            chars = list(content)
            for start, end in overlapping:
                for index in range(start - offset, end - offset):
                    chars[index] = " "
            if not "".join(chars).strip():
                extra.append((offset, line_end))
        offset = line_end
    return _merge_ranges(ranges + extra)


def strip_soul_markup(text: str) -> str:
    """Remove Soul directive fences and inline tag markers, keeping prose."""
    ranges = _soul_marker_ranges(text)
    if not ranges:
        return text
    parts: list[str] = []
    cursor = 0
    for start, end in ranges:
        parts.append(text[cursor:start])
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def mask_soul_markup(text: str) -> str:
    """Replace Soul markup with spaces while preserving text length."""
    ranges = _soul_marker_ranges(text)
    if not ranges:
        return text
    chars = list(text)
    for start, end in ranges:
        for index in range(start, end):
            if chars[index] not in "\r\n":
                chars[index] = " "
    return "".join(chars)
