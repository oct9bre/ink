# Ink

> A quiet place for notes and logs in the terminal.

Ink is not only a place to store notes.

It is a place to preserve the process of thinking.

Ink keeps Markdown notes and one-line logs under `~/.ink`, records how each
note was written, and gets out of the way while you write. What makes it
different:

- **Replay** — watch a note being written again, pauses included, from the
  recording kept beside it.
- **Explore** — walk `[[wikilinks]]` as connected rooms, without converting
  anything or adding frontmatter.
- **Vaults** — open an existing folder of Markdown (an Obsidian vault, a study
  folder) in place.
- **Plain files** — no database and no lock-in; notes are plain Markdown
  files, and an explicitly opened text file without a `.md` suffix works too.
- **Shared rooms** — Pulse is installed with Ink, so one note can open as a
  live room for two writers: each can edit, veil their unfinished words, and
  the host saves the converged Markdown and a story naming both authors.

## Quick start

Requires Python 3.10+ and `git`.

```bash
pipx install git+https://github.com/oct9bre/ink.git
ink                  # opens the TUI on ~/.ink/notes
```

With an interactive terminal, `ink` opens the TUI; when piped, it prints help.
`ink tui` launches it explicitly. Try it without installing, using
[uv](https://docs.astral.sh/uv/):

```bash
uvx --from git+https://github.com/oct9bre/ink.git ink
```

Inside the TUI: `Ctrl+N` new note · `Ctrl+R` replay how it was written ·
`Ctrl+G` explore its links · `Ctrl+T` rendered preview · `F2` share the note
(or veil/reveal in a room) · `Esc` commands · `F1` help · `Ctrl+C` copies a
selection or quits · `Ctrl+Q` quits.

Open a folder you already have instead of `~/.ink/notes`:

```bash
ink "Study Vault"                  # vault name, searched under ~/Documents, …
ink ~/Projects/"Study Vault"       # or any directory
ink "Study Vault/Home.md"          # or a note inside the vault
```

Or stay in the shell:

```text
$ ink note new "First Thought"
✓ Created new note: first-thought.md

$ ink log "the lamp answered"
$ ink log
2026-12-19 18:34 | the lamp answered
```

`ink --version` prints the installed version.

## Screenshot

![Ink TUI](docs/screenshots/tui.png)

`ink` opens its own writing space: notes and search on the left, the editor in
the middle, and a live column for metadata, linked notes and outline on the
right. Below the editor are the status line and keycap bar.

The CLI shares the same palette and cards:

![Ink CLI](docs/screenshots/cli.png)

`note list` and `note read` are quiet rounded cards, Markdown keeps the
editor's heading, emphasis and code colours, log timestamps are muted
metadata, errors and confirmations use `✗`/`✓`, and `--help` uses the same
borders and accents.

## Install

Requires Python 3.10+ and `git` (Ink installs Recho and Shard from GitHub
automatically, pinned to the revisions Ink was tested with).

With [pipx](https://pipx.pypa.io/) (recommended for a CLI):

```bash
pipx install git+https://github.com/oct9bre/ink.git
```

Or with pip:

```bash
pip install git+https://github.com/oct9bre/ink.git
```

Explore can also replay a note's Soul effects on demand when `soul-cli` is
installed:

```bash
pipx install "ink[soul] @ git+https://github.com/oct9bre/ink.git"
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
ink explore "Meeting Notes"      # walk notes linked by [[wikilinks]]
ink open "Study Vault"           # open a directory or vault in the TUI
```

Titles become filenames: `Meeting Notes` → `meeting-notes.md`. Accents are
folded, so `Café Résumé` → `cafe-resume.md`. `note new` and `note edit` need an
interactive terminal; they open your editor, or the note in Ink's TUI when no
external editor is available. `note delete` refuses to run non-interactively
unless given `--yes`.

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
stdin appends one entry per non-empty line, and reading is driven by flags.
Use `--` before text that starts with a dash (`ink log -- -n`). The output is
plain when piped, so `ink log | grep`, `ink log -n 20 > notes.txt` and
`ink log --path` compose with other tools. `--grep` is case-sensitive regex
search and exits 1 when nothing matches, like `grep`; `-i` makes it
case-insensitive.

Logs live in `~/.ink/logs/logging.txt`, one timestamped line each:

```text
2026-12-19 18:34 | the lamp answered
```

Newlines and backslashes in a log entry are escaped in storage so one entry
is always one physical line. Entries are capped at 4096 characters. When
read back, Rich markup is shown literally, tabs are preserved, and control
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
  the bottom. Tags are `#hashtags` in note text; headings, code and Soul
  directive options/colour values are ignored. Drag the divider to resize
  the sidebar.
- **Editor** — the `MarkdownTextArea`, with the note's filename above it.
  Markdown headings, `#tags`, `[[wikilinks]]`, links, task markers, inline
  code and emphasis are colour-highlighted through a custom `TextAreaTheme`;
  the theme also colours the cursor, current line, selection and brackets.
  Long notes, the rendered preview, replay and help scroll with a one-cell
  hairline bar: a faint track and a quiet thumb that brightens on hover and
  drag instead of Textual's generic block scrollbar.
  `Ctrl+T` switches to a rendered Markdown preview and back (the footer hint
  becomes `Edit`). Rendered previews hide Soul's `::: fade ...` fences and
  `[fade:...]...[/fade]` inline tags, showing their prose without the markup
  or colour options; the editor and Replay source still show the raw note.
  Every edit is recorded through the `recho-cli` engine as
  an event with its position and timing, stored beside the note as
  `<slug>.story`. Replay shows the note being written again — the pauses
  included.
- **Right column** — `QUICK METADATA` (created/modified dates and
  `Word Count: N words`), `LINKED NOTES` (a small node-link glyph graph of
  notes referenced by `[[wikilinks]]` or local `.md` links; resolved nodes are
  solid, missing ones hollow), and `OUTLINE` (a Markdown heading outline).
  Hidden below 110 columns.

The top bar shows the pencil mark, version, notes directory and whether the
current note is saved or edited. Above the keycaps, a thin status line shows
the note path, `UTF-8`, `Markdown` and the saved/edited state with clock time
on the left, and live `Ln`/`Col`, cursor percentage and `[Esc] menu` on the
right. The keycap bar below has a blue `NORMAL` badge, the note's position and
word count (`1/3: welcome.md  219 words`) and dark bordered keycap pills for
the real shortcuts (`^N New`, `^F Find`, `^S Save`, `^T Preview`, `^R Replay`,
`^G Explore`, `^P Cmds`, `^B Sidebar`, `^Q Quit`); lower-priority keycaps drop
cleanly when the terminal narrows. `F1` opens a quiet key-map overlay (also in
the command palette as **Help**), `Ctrl+C` copies selected text and otherwise
quits from any Ink screen just like `Ctrl+Q` (most terminals cannot tell
`Ctrl+Shift+C` from `Ctrl+C`, so both chords copy when there is a selection).
Switching
notes or quitting saves unsaved changes. If a note was edited outside Ink and
no longer matches its recording, the next session starts a fresh recording
from the current text rather than replaying something that never happened.

Replay and Explore reuse the same two-row footer in their own accent. Replay
has a green `REPLAY` badge with `Space Pause`/`Resume`/`Replay`,
`← −10`, `→ +10`, `R Restart`, `^T Preview`/`Source`, `Q Close`, while the
status line carries the note context and live event/time/status. Explore has
a purple `EXPLORE` badge with `S Replay` (when Soul is installed), `B Back`,
`R Restart`, `Tab Map`, `? Help`, `Q Back`, and step/visited/Soul state on the
right of the status line. Each mode's top-bar label matches its badge colour.

| Key | Action |
| --- | --- |
| `Ctrl+N` | New note (title prompt) |
| `Ctrl+F` | Focus the note search; `Esc` clears, then returns to the editor |
| `Esc` | Open the command palette (outside search) |
| `Ctrl+S` | Save the note and its `.story` sidecar |
| `Ctrl+R` | Replay how the current note was written |
| `Ctrl+T` | Toggle the rendered Markdown preview |
| `Ctrl+G` | Save and explore the current note's links |
| `F2` | Share the current note, or veil/reveal your words in a room |
| `Ctrl+P` | Command palette |
| `Ctrl+B` | Toggle the sidebar |
| `F1` | Help overlay with the full key map |
| `Ctrl+Shift+C` | Copy selected text in the editor or search box |
| `Ctrl+C` | Copy selected text; with no selection, quit (saving changes) |
| `Ctrl+Q` | Quit from any Ink screen (saving unsaved changes) |

Replay opens in the same quiet chrome: a card with the note title and a slim
progress bar, and a green `REPLAY` footer. Its status line shows the note
context on the left and live event/time/status (`event 4/12 · 00:05 / 00:20 ·
● playing`, paused or finished) on the right. It shows the recorded Markdown
as coloured source by default; `Ctrl+T` toggles a rendered Markdown preview
and back (the footer keycap changes to `^T Source`), so you can watch either
the syntax or the finished page, and switch mid-replay. Replay keys: `Space`
pause/resume (restarts when finished), `←`/`→` seek ten events, `r` restart,
`Ctrl+T` toggle rendered preview, `q`/`Esc` close. `Ctrl+C` quits Ink from
Replay as well (or copies a selection). It needs an interactive terminal and refuses to start when
piped.

*Replay began with a question: what if someone could experience the exact
moment a note was born?* Instead of reading memories, relive them. A screen
recording captures pixels; Replay captures intent — not only what was written,
but how it came to exist. Most software preserves results. Ink preserves the
journey, because sometimes the pauses tell the real story.

## Explore

```bash
ink explore "Meeting Notes"           # start from one note
ink explore                           # start from the newest note
ink explore --dir ~/vault "Home"      # explore a directory of Markdown
```

Explore is Shard's room-by-room reader opened over your existing Ink notes.
Nothing is converted and no frontmatter is added: Ink reads `[[wikilinks]]` at
runtime, treats each link as a two-way corridor, and walks only the connected
group around the note you started from. Notes that do not exist are not rooms;
they are listed quietly as `not yet written`.

The component is laid onto a small grid around the starting note. Notes that
sit beside each other become directional exits — `up`, `down`, `left`,
`right` — so Shard's movement history, compass, visited marks and `Tab` map
work unchanged. A hub with more links than four sides, or a dense cluster that
cannot all be adjacent on a grid, keeps its extra links under the note as
`also linked: [1] name`; press `1`–`9` to jump to one directly. Every linked
note stays reachable, and the map only draws lines between rooms that are
genuinely beside each other.

From the editor, `Ctrl+G` or the command palette's **Explore links** saves the
current note first and opens the same reader; `q` or `Esc` returns to writing.
Explore is read-only and never rewrites notes. When `soul-cli` is installed,
`s` replays the current note with Soul's effects and `Space` skips playback;
otherwise the note stays settled Markdown. A long note scrolls with
`PageUp`/`PageDown` or the mouse wheel. Explore wears the same two-row footer
as the editor, tinted purple: the status line carries the active note context
and live step/visited/Soul state, and the keycap bar shows
`EXPLORE`, the visited position, word count and the reader shortcuts.

| Key | Action |
| --- | --- |
| `↑ ↓ ← →` / `h j k l` | Move to a linked note beside this one |
| `1`–`9` | Jump to an extra link listed under the note |
| `b` / `Backspace` | Go back the way you came |
| `r` | Restart at the starting note |
| `Tab` | Toggle the map of discovered notes |
| `PageUp` / `PageDown` | Scroll a long note |
| `?` | Help |
| `s` / `Space` | Replay with Soul / skip playback (when installed) |
| `q` / `Esc` | Return to Ink (or quit standalone Explore) |

`ink explore` needs an interactive terminal. It exits 1 when the named note or
the notes directory is missing.

## Shared rooms

[Pulse](https://github.com/oct9bre/pulse-cli) is installed with Ink, so
`ink share` opens one note as a room where two people write the same Markdown
page together. Ink still checks at runtime: when Pulse cannot be imported (for
example in a source checkout without dependencies) Ink works exactly as
before, offline, and `ink share` / `ink join` say what is missing.

```bash
ink share "First Thought"            # host the note; prints an invite line
ink share "First Thought" --name Hans --port 5000 --bind 127.0.0.1
ink join 192.168.1.20:4747 --name Amina
```

Inside the TUI, `F2` (the `F2 Share` keycap or **Share note** in the palette)
opens a small dialog: the first time it asks for the name people see beside
your cursor (an explicit `--name` on `ink share`/`ink join` also saves it, in
`~/.ink/share.json`), then you choose **Host this note** or **Join a room**.
Hosting saves the note first and opens the room; joining remembers the note
you were writing and returns to it when you leave. The top bar shows `shared`,
the note's filename, who is here in their own accent, and the host's invite
line until someone joins. A room keeps Ink's navy writing screen: hosting
shows the usual cyan `SHARED` badge, while joining someone else's note marks
the room violet (badge, `guest` label and editor card border) so you can feel
whose space you are in. Each writer sees another's cursor as a pulsing
coloured marker on the character they are on — a solid block that alternates
with a coloured underline, so it never vanishes while you glance over; the
first is purple, further writers cycle through the palette — with no typing
indicators, read receipts, timers or scores. Edits are merged live through Pulse's session relay.
Markdown stays plain throughout; the host saves atomically to the note's own
path.

- **Veil** — `F2` in a room hides your edits until you reveal them again. The
  other writer sees that you are veiled and where your cursor is, not the
  words in between.
- **Whose hand** — both writers can edit and veil. Replay for a shared note
  shows both names in the title and the writer behind each event in the status
  line, using the optional `authors`/`actor` fields Ink adds to the `.story`
  sidecar (other readers ignore them).
- **Long names** — a long folder path or filename is elided in the middle in
  the top bar, title and status line so one line never wraps the layout.
- **Guest** — a guest is never told the host's filesystem path and writes
  nothing to disk; only the host saves. If the host leaves, the guest's
  editor goes read-only and says `disconnected — this note is not saved here`.
- **Trust** — rooms are plaintext TCP on your local network with no
  authentication; share the address only with the person you are writing
  with.

`ink share` and `ink join` need an interactive terminal. When the `pulse`
package is importable Ink opens its own room with Pulse's session engine and
Ink's own chrome; otherwise it falls back to the `pulse` executable's page.

## Vaults

`ink <dir>` and `ink <vault name>` open an existing directory of Markdown in
the TUI instead of `~/.ink/notes`. Nothing is converted, moved or given
frontmatter: Ink reads the files where they are, and only writes when you edit
and save a note.

```bash
ink "Study Vault"           # bare name: looked up in the current directory, ~,
                            # and depth two under ~/Documents, ~/Projects,
                            # ~/Desktop, ~/Notes and ~/vaults
ink ~/Projects/My\ Book     # an explicit path is taken exactly as given
ink "Study Vault/Home.md"   # a note named inside the vault, rooted at the vault
```

A name only counts as a vault when it holds at least one Markdown note, so an
empty folder of the same name does not win or make the name ambiguous. Two
vaults with notes and the same name are reported with both paths and an error
instead of a guess.

- Notes are read recursively. Dot-directories (`.obsidian/`, `.git/`,
  `.trash/`) and dot-files are skipped, and a `.story` recording is not a
  note. An explicit path to a UTF-8 text file without `.md` (for example
  `letter` or `draft.txt`) opens in place as Markdown; binary files are
  refused.
- Wikilinks resolve by stem, case-insensitively, exactly as in Ink's own
  notes. If two folders hold the same stem, the shallower file wins.
- A root-level `Home.md` opens first; otherwise the most recently modified
  note does. The sidebar lists notes alphabetically by path and shows each
  note's folder in place of the timestamp.
- `Ctrl+G` explores links across the whole vault from the current note, and
  `ink explore --dir PATH` does the same from the shell.
- `Ctrl+N` keeps the title as the filename (`Design Storm.md`) at the vault
  root, and opens an existing file of that name instead of overwriting it.
- Typing and saving still writes the note's `.story` sidecar beside it, which
  keeps Replay working; Obsidian does not show `.story` files in its list.

## Storage

Everything is plain files, safe to read, grep, sync, or delete:

```text
~/.ink/
├── notes/      one Markdown file per note, plus <slug>.story recordings
├── logs/       logging.txt, one line per entry
└── share.json  your saved writer name for shared rooms
```

Notes and recordings are written through a temporary file beside the target
and then replaced, so an interrupted save leaves the previous version intact.
A vault is not copied into `~/.ink`: its Markdown is edited in place, with the
same temporary-file replacement.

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
- `1` — missing note or recording, an unknown directory or vault name, a failed
  editor or optional tool, unreadable data, `ink log --grep` matching nothing,
  or a command that needs an interactive terminal (`tui`, `open`,
  `ink <target>`, `explore`, `share`, `join`, `note replay`, `note new`,
  `note edit`, `note select`, or `note delete` without `--yes`)
- `2` — malformed command line, or a log entry over 4096 characters
- `130` — `ink log --follow` interrupted with Ctrl+C

## License

MIT
