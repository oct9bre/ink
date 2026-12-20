# Ink

> A quiet place for notes and logs in the terminal.

Ink keeps Markdown notes and one-line logs under `~/.ink`, and gets out of the
way while you write them.

```text
$ ink note new "First Thought"
✓ Created new note: first-thought.md

$ ink log "the lamp answered"
$ ink log today
2026-12-19 18:34 | the lamp answered
```

## Install

Requires Python 3.10+.

```bash
pipx install .
```

Or, from a checkout with a virtual environment:

```bash
pip install -e .
```

## Notes

```bash
ink note new "Meeting Notes"     # create and open in $EDITOR
ink note edit "Meeting Notes"    # open an existing note
ink note read "Meeting Notes"    # render it in the terminal
ink note list                    # every note, as a table
ink note delete "Meeting Notes"
ink note glow "Meeting Notes"    # render with glow, if installed
ink note select                  # pick one with fzf, if installed
ink note replay "Meeting Notes"  # watch how the note was written
```

Titles become filenames: `Meeting Notes` → `meeting-notes.md`. Accents are
folded, so `Café Résumé` → `cafe-resume.md`.

## Logs

```bash
ink log "the lamp answered"      # append a line
ink log today                    # only today's lines
ink log list                     # the whole log
ink log search lamp              # lines containing "lamp"
```

Logs live in `~/.ink/logs/logging.txt`, one timestamped line each:

```text
2026-12-19 18:34 | the lamp answered
```

## TUI

```bash
ink tui
```

A Textual writing space with three panes:

- **Sidebar** — notes newest first with their time and tags, a search box
  (`Ctrl+F`) that filters by title, content and tags, and a tag summary.
  Tags are `#hashtags` in note text; headings and code are ignored.
- **Editor** — the `MarkdownTextArea`, with the note's filename above it.
  Markdown headings, `#tags`, `[[wikilinks]]`, links, task markers, inline
  code and emphasis are colour-highlighted through a custom `TextAreaTheme`;
  the theme also colours the cursor, current line, selection and brackets.
  Every edit is recorded through the `recho-cli` engine as an event with its
  position and timing, stored beside the note as `<slug>.story`. Replay shows
  the note being written again — the pauses included.
- **Context** — created/modified dates and word count, notes referenced by
  `[[wikilinks]]` or local `.md` links (marked missing if unresolved), and a
  Markdown heading outline. Hidden below 110 columns.

The top bar shows the notes directory and whether the current note is saved
or edited. Colours come from Rich text and Textual CSS: badge-style status
pills, per-tag colours in the sidebar and tag panel, level-coloured outline
entries, and coloured key hints in the footer. Switching notes or quitting
saves unsaved changes. If a note was edited outside Ink and no longer matches
its recording, the next session starts a fresh recording from the current
text rather than replaying something that never happened.

| Key | Action |
| --- | --- |
| `Ctrl+N` | New note (title prompt) |
| `Ctrl+F` | Focus the note search; `Esc` clears, then returns to the editor |
| `Ctrl+S` | Save the note and its `.story` sidecar |
| `Ctrl+R` | Replay how the current note was written |
| `Ctrl+P` | Command palette |
| `Ctrl+B` | Toggle the sidebar |
| `Ctrl+Q` | Quit (saving unsaved changes) |

Replay keys: `Space` pause/resume, `←`/`→` seek ten events, `r` restart,
`q`/`Esc` close. It needs an interactive terminal and refuses to start when
piped.

## Storage

Everything is plain files, safe to read, grep, sync, or delete:

```text
~/.ink/
├── notes/      one Markdown file per note, plus <slug>.story recordings
└── logs/       logging.txt, one line per entry
```

`$EDITOR` decides what `note new` and `note edit` launch (default `nvim`).
`glow` and `fzf` are optional; Ink says so and exits non-zero when they are
missing.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
ruff check src tests
```

## Exit codes

- `0` — success
- `1` — missing note or recording, missing optional tool, or a non-interactive
  `tui` / `note replay`
- `2` — malformed command line

## License

MIT
