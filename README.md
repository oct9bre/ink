# Ink

> A quiet place for notes and logs in the terminal.

Ink is not only a place to store notes.

It is a place to preserve the process of thinking.

Ink keeps Markdown notes and one-line logs under `~/.ink`, and gets out of the
way while you write them.

```text
$ ink note new "First Thought"
✓ Created new note: first-thought.md

$ ink log "the lamp answered"
$ ink log today
2026-12-19 18:34 | the lamp answered
```

`ink --version` prints the installed version.

## Screenshots

![Ink CLI](docs/screenshots/cli.png)

![Ink TUI](docs/screenshots/tui.png)

The CLI shares the TUI's palette and cards: `note list` and `note read` are
quiet rounded cards, Markdown keeps the editor's heading, emphasis and code
colours, log timestamps are muted metadata, errors and confirmations use
`✗`/`✓`, and `--help` uses the same borders and accents.

## Install

Requires Python 3.10+ and `git` (Ink installs the Recho engine from GitHub
automatically).

With [pipx](https://pipx.pypa.io/) (recommended for a CLI):

```bash
pipx install git+https://github.com/oct9bre/ink.git
```

Or with pip:

```bash
pip install git+https://github.com/oct9bre/ink.git
```

Try it without installing, using [uv](https://docs.astral.sh/uv/):

```bash
uvx --from git+https://github.com/oct9bre/ink.git ink
```

From a checkout for development:

```bash
git clone https://github.com/oct9bre/ink.git
cd ink
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

Verify:

```bash
ink --version
```

Start the writing space:

```bash
ink
```

With an interactive terminal, `ink` opens the TUI. When piped, it prints help.
`ink tui` launches it explicitly.

## Notes

```bash
ink note new "Meeting Notes"     # create and open in $EDITOR (or Ink)
ink note edit "Meeting Notes"    # open an existing note
ink note read "Meeting Notes"    # render it in the terminal
ink note list                    # every note, as a quiet card
ink note delete "Meeting Notes"  # asks first; --yes/--no prompt bypass
ink note glow "Meeting Notes"    # render with glow, if installed
ink note select                  # pick one with fzf, if installed
ink note replay "Meeting Notes"  # watch how the note was written
```

Titles become filenames: `Meeting Notes` → `meeting-notes.md`. Accents are
folded, so `Café Résumé` → `cafe-resume.md`. `note new` and `note edit` need an
interactive terminal; they open your editor, or the note in Ink's TUI when no
external editor is available. `note delete` refuses to run non-interactively
unless given `--yes`.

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

Newlines and backslashes in a log entry are escaped in storage so one entry
is always one physical line. Entries are capped at 4096 characters. When
listed, Rich markup is shown literally, tabs are preserved, and control
characters such as ANSI escapes are displayed as `\x1b`-style text instead of
being sent to the terminal.

## TUI

```bash
ink          # or: ink tui
```

A Textual writing space with three inset, rounded, bordered cards on a muted
deep-navy background:

- **Sidebar** — `▤ NOTES` heading, a bordered search box (`Ctrl+F`) that
  filters by title, content and tags, and notes newest first with a file
  marker, their time and tinted `#tag` chips. A separate `◈ TAGS` card sits at
  the bottom. Tags are `#hashtags` in note text; headings and code are
  ignored. Drag the divider to resize the sidebar.
- **Editor** — the `MarkdownTextArea`, with the note's filename above it.
  Markdown headings, `#tags`, `[[wikilinks]]`, links, task markers, inline
  code and emphasis are colour-highlighted through a custom `TextAreaTheme`;
  the theme also colours the cursor, current line, selection and brackets.
  `Ctrl+T` switches to a rendered Markdown preview and back (the footer hint
  becomes `Edit`). Every edit is recorded through the `recho-cli` engine as
  an event with its position and timing, stored beside the note as
  `<slug>.story`. Replay shows the note being written again — the pauses
  included.
- **Context** — `Word Count: N words`, created/modified dates, a small
  node-link glyph graph of notes referenced by `[[wikilinks]]` or local
  `.md` links (resolved nodes are solid, missing ones hollow), and a Markdown
  heading outline. Hidden below 110 columns.

The top bar shows the pencil mark, version, notes directory and whether the
current note is saved or edited; the footer lists shortcuts in quiet, plain
text rather than bright badges. Switching notes or quitting saves unsaved
changes. If a note was edited outside Ink and no longer matches its
recording, the next session starts a fresh recording from the current text
rather than replaying something that never happened.

| Key | Action |
| --- | --- |
| `Ctrl+N` | New note (title prompt) |
| `Ctrl+F` | Focus the note search; `Esc` clears, then returns to the editor |
| `Ctrl+S` | Save the note and its `.story` sidecar |
| `Ctrl+R` | Replay how the current note was written |
| `Ctrl+T` | Toggle the rendered Markdown preview |
| `Ctrl+P` | Command palette |
| `Ctrl+B` | Toggle the sidebar |
| `Ctrl+Q` | Quit (saving unsaved changes) |

Replay opens in the same quiet chrome: a card with the note title, event
counter, elapsed/total time, status and a slim progress bar. It shows the
recorded Markdown as coloured source by default; `Ctrl+T` toggles a rendered
Markdown preview and back (the footer hint changes to `Source`), so you can
watch either the syntax or the finished page, and switch mid-replay. Replay
keys: `Space` pause/resume (restarts when finished), `←`/`→` seek ten events,
`r` restart, `Ctrl+T` toggle rendered preview, `q`/`Esc` close. It needs an
interactive terminal and refuses to start when piped.

## Storage

Everything is plain files, safe to read, grep, sync, or delete:

```text
~/.ink/
├── notes/      one Markdown file per note, plus <slug>.story recordings
└── logs/       logging.txt, one line per entry
```

`note new` and `note edit` use `$VISUAL`, then `$EDITOR`; if neither is set,
Ink looks for `nvim`, `vim`, `nano` or `vi`, and falls back to its own TUI
editor when none is installed.
`glow` and `fzf` are optional; Ink says so and exits non-zero when they are
missing or fail. Unreadable files, invalid UTF-8 and paths that are not
regular files produce an error instead of a traceback.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
ruff check src tests
```

## Exit codes

- `0` — success
- `1` — missing note or recording, a failed editor or optional tool,
  unreadable data, or a command that needs an interactive terminal
  (`tui`, `note replay`, `note new`, `note edit`, `note select`, or `note
  delete` without `--yes`)
- `2` — malformed command line, or a log entry over 4096 characters

## License

MIT
