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

An early Textual prototype: a sidebar, a writing pane, and a command palette.
It needs an interactive terminal and refuses to start when piped.

## Storage

Everything is plain files, safe to read, grep, sync, or delete:

```text
~/.ink/
├── notes/      one Markdown file per note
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
- `1` — missing note, missing optional tool, or non-interactive `tui`
- `2` — malformed command line

## License

MIT
