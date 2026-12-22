# TUI, Replay and Explore

![Ink CLI](screenshots/cli.png)

`note list` and `note read` are quiet rounded cards, Markdown keeps the editor's
heading, emphasis and code colours, log timestamps are muted metadata, errors
and confirmations use `✗`/`✓`, and `--help` uses the same borders and accents.

## TUI

```bash
ink          # or: ink tui
```

A Textual writing space with three inset, rounded, bordered cards on a muted
deep-navy background:

- **Sidebar** — `▤ NOTES` heading, a bordered search box (`Ctrl+F`) that filters
  by title, content and tags, and notes newest first with a file marker, their
  time and tinted `#tag` chips. A separate `◈ TAGS` card sits at the bottom.
  Space-separated search words must all match; matching covers the filename,
  tags and note text. Tags are `#hashtags` in note text, deduplicated
  case-insensitively; headings, code and Soul directive options/colour values
  are ignored. Drag the divider to resize the sidebar, and choose a note with
  the keyboard or mouse to open it.
- **Editor** — the `MarkdownTextArea`, with the note's filename above it.
  Markdown headings, `#tags`, `[[wikilinks]]`, links, task markers, inline code
  and emphasis are colour-highlighted through a custom `TextAreaTheme`; the
  theme also colours the cursor, current line, selection and brackets. Long
  notes, the rendered preview, replay and help scroll with a one-cell hairline
  bar: a faint track and a quiet thumb that brightens on hover and drag instead
  of Textual's generic block scrollbar. `Ctrl+T` switches to a rendered Markdown
  preview and back (the footer hint becomes `Edit`). The preview scrolls with
  `↑`/`↓` (or `j`/`k`), `PageUp`/`PageDown` (or `Space`), and `Home`/`End`;
  Markdown tables use Ink's palette, preserve left/centre/right column
  alignment and show a hairline frame. Rendered previews hide Soul's
  `::: fade ...` fences and `[fade:...]...[/fade]` inline tags, showing their
  prose without the markup or colour options; the editor and Replay source
  still show the raw note. Every edit is recorded through the `recho-cli`
  engine as an event with its position and timing, stored beside the note as
  `<slug>.story`. Replay shows the note being written again — the pauses
  included.
- **Right column** — `QUICK METADATA` (created/modified dates and
  `Word Count: N words`), `LINKED NOTES` (a small node-link glyph graph of notes
  referenced by `[[wikilinks]]` or local `.md` links; wikilink aliases and
  `#headings` resolve to the note, while URLs are ignored; resolved nodes are
  solid, missing ones hollow), and `OUTLINE` (a Markdown heading outline). Hidden
  below 110 columns.

The top bar shows the pencil mark, version, notes directory and whether the
current note is saved or edited. Above the keycaps, a thin status line shows the
note path, `UTF-8`, `Markdown` and the saved/edited state with clock time on
the left, and live `Ln`/`Col`, cursor percentage and `[Esc] menu` on the right.
The keycap bar below has a blue `NORMAL` badge, the note's position and word
count (`1/3: welcome.md  219 words`) and dark bordered keycap pills for the real
shortcuts (`^N New`, `^F Find`, `^S Save`, `^T Preview`, `^R Replay`,
`^G Explore`, `^P Cmds`, `^B Sidebar`, `^Q Quit`); lower-priority keycaps drop
cleanly when the terminal narrows. `F1` opens a quiet key-map overlay (also in
the command palette as **Help**), `Ctrl+C` copies selected text and otherwise
quits from any Ink screen just like `Ctrl+Q` (most terminals cannot tell
`Ctrl+Shift+C` from `Ctrl+C`, so both chords copy when there is a selection).
Long folder paths and filenames are elided in the middle in the top bar, title
and status line so one line never wraps the layout. Switching notes or quitting
saves unsaved changes. If a note was edited outside
Ink and no longer matches its recording, the next session starts a fresh
recording from the current text rather than replaying something that never
happened.

Replay and Explore reuse the same two-row footer in their own accent. Replay has
a green `REPLAY` badge with `Space Pause`/`Resume`/`Replay`, `← −10`, `→ +10`,
`R Restart`, `^T Preview`/`Source`, `Q Close`, while the status line carries the
note context and live event/time/status. Explore has a purple `EXPLORE` badge
with `S Replay` (when Soul is installed), `B Back`, `R Restart`, `Tab Map`,
`? Help`, `Q Back`, and step/visited/Soul state on the right of the status line.
Each mode's top-bar label matches its badge colour.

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

`Esc` or `Ctrl+P` opens the command palette: **New note**, **Save note**,
**Replay note**, **Toggle preview**, **Explore links**, **Share note**,
**Toggle sidebar**, **Help**, and **Quit**. `F1` opens the same key map as the
help overlay; `Esc`/`q`/`?`/`F1` closes it.

## Replay

```bash
ink note replay "Meeting Notes"
```

Replay opens in the same quiet chrome: a card with the note title and a slim
progress bar, and a green `REPLAY` footer. Its status line shows the note
context on the left and live event/time/status
(`event 4/12 · 00:05 / 00:20 · ● playing`, paused or finished) on the right. It
shows the recorded Markdown as coloured source by default; `Ctrl+T` toggles a
rendered Markdown preview and back (the footer keycap changes to `^T Source`),
so you can watch either the syntax or the finished page, and switch mid-replay.
Replay keys: `Space` pause/resume (restarts when finished), `←`/`→` seek ten
events, `r` restart, `Ctrl+T` toggle rendered preview, `q`/`Esc` close. `Ctrl+C`
quits Ink from Replay as well (or copies a selection). It needs an interactive
terminal and refuses to start when piped.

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
and live step/visited/Soul state, and the keycap bar shows `EXPLORE`, the
visited position, word count and the reader shortcuts.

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

The map (`Tab`), help (`?`) and Explore itself close their overlays with
`Esc`/`q`; the map closes with `Tab` as well. The map marks visited rooms,
unvisited exits and where you are, and reports how many rooms have been
visited. `ink explore` needs an interactive terminal. It exits 1 when the
named note or the notes directory is missing.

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
  `.trash/`) and dot-files are skipped, and a `.story` recording is not a note.
  An explicit path to a UTF-8 text file without `.md` (for example `letter` or
  `draft.txt`) opens in place as Markdown; binary files are refused.
- Wikilinks resolve by stem, case-insensitively, exactly as in Ink's own notes.
  If two folders hold the same stem, the shallower file wins.
- A root-level `Home.md` opens first; otherwise the most recently modified note
  does. The sidebar lists notes alphabetically by path and shows each note's
  folder in place of the timestamp.
- `Ctrl+G` explores links across the whole vault from the current note, and
  `ink explore --dir PATH` does the same from the shell.
- `Ctrl+N` keeps the title as the filename (`Design Storm.md`) at the vault
  root, and opens an existing file of that name instead of overwriting it.
- Typing and saving still writes the note's `.story` sidecar beside it, which
  keeps Replay working; Obsidian does not show `.story` files in its list.
