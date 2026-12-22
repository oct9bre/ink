# CLI reference

## Notes

```bash
ink note new "Meeting Notes"     # create and open in $EDITOR (or Ink)
ink note edit "Meeting Notes"    # open an existing note
ink note read "Meeting Notes"    # render it in the terminal
ink note list                    # every note, as a quiet card
ink note delete "Meeting Notes"  # asks first; --yes/--no bypass the prompt
ink note glow "Meeting Notes"    # render with glow, if installed
ink note select                  # pick one with fzf, if installed
ink note replay "Meeting Notes"  # watch how the note was written
ink explore "Meeting Notes"      # walk notes linked by [[wikilinks]]
ink open "Study Vault"           # open a directory or vault in the TUI
```

Titles become filenames: `Meeting Notes` → `meeting-notes.md`. Accents are
folded, so `Café Résumé` → `cafe-resume.md`. `note new` and `note edit` need an
interactive terminal; they open your editor, or the note in Ink's TUI when no
external editor is available. `note delete` refuses to run non-interactively
unless given `--yes`.

`note new` and `note edit` use `$VISUAL`, then `$EDITOR`; if neither is set,
Ink looks for `nvim`, `vim`, `nano` or `vi`, and falls back to its own TUI editor
when none is installed. `glow` and `fzf` are optional; Ink says so and exits
non-zero when they are missing or fail. Unreadable files, invalid UTF-8 and
paths that are not regular files produce an error instead of a traceback.

`ink --version` prints the installed version.

## Logs

```bash
ink log "the lamp answered"          # append one entry
printf 'one\ntwo\n' | ink log        # append one entry per stdin line
ink log                               # print the whole log
ink log -n 20                         # last 20 entries
ink log --today                       # only today's entries
ink log -g lamp                       # entries matching a regular expression
ink log -i -g lamp                    # same, ignoring case
ink log -f                            # follow new entries like tail -f
ink log --path                        # print the log file path
```

`ink log` is a flat Unix-style command: text arguments are the entry, piped
stdin appends one entry per non-empty line, and reading is driven by flags. Use
`--` before text that starts with a dash (`ink log -- -n`). The output is plain
when piped, so `ink log | grep`, `ink log -n 20 > notes.txt` and
`ink log --path` compose with other tools. `--grep` is case-sensitive regex
search and exits 1 when nothing matches, like `grep`; `-i` makes it
case-insensitive.

Logs live in `~/.ink/logs/logging.txt`, one timestamped line each:

```text
2026-12-19 18:34 | the lamp answered
```

Newlines and backslashes in a log entry are escaped in storage so one entry is
always one physical line. Entries are capped at 4096 characters. When read back,
Rich markup is shown literally, tabs are preserved, and control characters such
as ANSI escapes are displayed as `\x1b`-style text instead of being sent to the
terminal.

## Storage

Everything is plain files, safe to read, grep, sync or delete:

```text
~/.ink/
├── notes/      one Markdown file per note, plus <slug>.story recordings
├── logs/       logging.txt, one line per entry
└── share.json  your saved writer name for shared rooms
```

Notes and recordings are written through a temporary file beside the target and
then replaced, so an interrupted save leaves the previous version intact. A
vault is not copied into `~/.ink`: its Markdown is edited in place, with the
same temporary-file replacement.

## Exit codes

- `0` — success
- `1` — missing note or recording, an unknown directory or vault name, a failed
  editor or optional tool, unreadable data, `ink log --grep` matching nothing,
  or a command that needs an interactive terminal (`tui`, `open`,
  `ink <target>`, `explore`, `share`, `join`, `note replay`, `note new`,
  `note edit`, `note select`, or `note delete` without `--yes`)
- `2` — malformed command line, or a log entry over 4096 characters
- `130` — `ink log --follow` interrupted with Ctrl+C

## Development

```bash
pip install -e ".[dev]"
python -m pytest
ruff check src tests
```
