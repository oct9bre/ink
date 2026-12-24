# Changelog

## Unreleased

### Changed

- Ink now uses the shared engines directly instead of carrying private copies:
  Soul markup stripping and masking come from `shard.core.markup`, Explore uses
  Shard's host-neutral `SoulStage` and `SoulOutput` without adapter classes,
  and story sidecars save through Recho's atomic `StoryStorage` with
  `authors`/`actor` as first-class fields (Ink's `.story` files stay
  compatible).
- TUI keys now behave the way a terminal user expects: `Ctrl+C` copies
  selected text and otherwise quits from every Ink screen (editor, command
  palette, title prompt, Replay, Explore and help), saving unsaved changes
  before exiting. Most terminals cannot tell `Ctrl+Shift+C` from `Ctrl+C`, so
  both chords copy when there is a selection. `F1` opens a quiet key-map
  overlay matching Explore's help panel, and the command palette gained a
  **Help** entry; `?` still types into the note. Replay and standalone mode
  screens share the same quit binding.
- Packaging: the sibling dependencies (`recho-cli`, `shard`, and the optional
  `soul-cli`) are pinned to reviewed commits instead of floating on their
  default branches, so a fresh install resolves the revisions Ink was tested
  with. Pulse (`pulse-cli`) is now published at
  `github.com/oct9bre/pulse-cli` and pinned as a regular Ink dependency too, so
  a fresh install includes the shared-room engine and `ink share` / `ink join`
  work without a separate Pulse install. Pulse's pinned release is lint-clean
  and supports Python 3.10+, matching Ink itself. `pyproject.toml` now carries
  repository, issue and changelog URLs.
  The README opens with a quick start, a short "what makes it different" list
  and the TUI screenshot, and the right-column section uses the panel's actual
  labels.
- CLI output now shares the TUI's palette: `note list` and `note read` render
  as quiet rounded cards, Markdown headings, emphasis, inline code and code
  blocks use the editor's colours, log timestamps are muted metadata, errors
  and confirmations use `✗`/`✓`, and Typer's help and error panels use the same
  borders and accents. Paths under `$HOME` show as `~`, and the `fzf` picker
  prompt drops its emoji for the same glyph. Screenshots of the CLI and TUI
  live in `docs/screenshots/`.
- Bare `ink` opens the TUI on an interactive terminal and prints help when
  piped. `ink tui` still launches the TUI explicitly.
- `ink note new` and `ink note edit` resolve `$VISUAL`, then `$EDITOR`, and
  fall back to an installed `nvim`, `vim`, `nano` or `vi`; when no external
  editor is available the note opens in Ink's TUI instead of failing.
- `recho-cli` is installed from `github.com/oct9bre/recho-cli` instead of
  waiting for a PyPI release, so a fresh Ink install resolves the replay engine
  automatically.
- `shard` is installed from `github.com/oct9bre/shard-cli` for Explore mode,
  with an optional `soul` extra for on-demand Soul playback.
- `ink log` now follows Unix stream conventions: `ink log` prints the log,
  `ink log "text"` appends, piped stdin appends one entry per non-empty line,
  and reading is driven by flags (`-n/--lines`, `-f/--follow`, `--today`,
  `-g/--grep`, `-i/--ignore-case`, `--path`). Piped output is plain text and
  `--grep` exits 1 when nothing matches, like `grep`. The old
  `today`/`list`/`search` first-word subcommands are gone, so `ink log today`
  now records the word "today".
- Documentation screenshots use transparent corners and no white outer frame,
  so they sit cleanly on GitHub's dark theme.

### Added

- Zen mode (`Alt+Z`, or the **Zen mode** palette entry): the page is the only
  thing left. The sidebar, context pane, note title, top bar and footer all
  disappear, the editor drops its card for a centred 78-column measure on the
  page background, and every paragraph except the one holding the cursor fades
  out. `Ctrl+T` still switches to the rendered preview, which now reads as a
  plain page; `Alt+Z` leaves, or `Esc` twice within a second, like VS Code's
  Zen Mode. Shared rooms keep their chrome.

- `F2` in the writing screen now opens a share dialog instead of starting a
  room straight away: the first time it asks for your writer name (saved to
  `~/.ink/share.json`; `--name` on `ink share`/`ink join` saves it too), then
  lets you choose **Host this note** or **Join a room** with an address.
  Afterwards the name is prefilled and focus starts on the choices. Joining
  from the writing screen returns to the note you left; the keybar now shows
  `F2 Share`. Shared rooms keep Ink's navy writing screen; joining someone
  else's note marks the room violet (badge, `guest` label and editor card
  border) while hosting keeps the cyan badge, and each remote writer's cursor
  pulses between a solid block and a coloured underline in its own accent,
  starting with purple, so it never disappears while you glance over.
- Explicit paths to plain-text notes without a `.md` suffix (for example
  `letter` or `draft.txt`) open and can be shared as Markdown; binary files
  are still rejected. Long folder paths and filenames are elided in the middle
  in the top bar, note title and status line so they stay on one line instead
  of breaking the layout.
- Shared rooms: when `pulse-cli` is installed, `ink share <note>` hosts one
  note as a live Pulse room and `ink join <host:port>` joins someone else's,
  with a dark-navy shared editor inside Ink (or Pulse's standalone page as a
  fallback). Both writers edit the same Markdown, see each other's cursor as a
  quiet coloured underline, can veil/reveal their unfinished words with `F2`,
  and the host saves the converged note atomically on `Ctrl+S` or leaving.
  A guest is shown only the note's filename, never a path, and writes nothing
  to disk; shared notes record a
  two-author `.story` (extra `authors` and per-event `actor` fields, ignored by
  other Recho readers) and Replay names both writers and colours whose hand
  moved. `F2` and the command palette's **Share note** open a room from the
  editor; the help overlay gained a **Shared room** section. Pulse remains
  optional: without it Ink works offline and the commands explain what is
  missing.
- Vaults: `ink <directory>`, `ink <vault name>`, or `ink open <target>` opens
  an existing directory of Markdown (an Obsidian vault, a study folder) in the
  TUI instead of `~/.ink/notes`. Notes are read recursively, dot-directories
  such as `.obsidian/` are skipped, a root `Home.md` opens first, the sidebar
  shows each note's folder, and `Ctrl+G` explores links across the whole
  vault. `ink explore --dir PATH` does the same from the shell. New notes keep
  their title as the filename (`Design Storm.md`), and nothing is converted.
- Ink's editor footer is two quiet rows instead of one cramped hint line: a
  thin status line (`~/.ink/notes/welcome.md • UTF-8 • Markdown • saved 05:32pm`
  on the left, `Ln 12, Col 1  (21%)  [Esc] menu` on the right) above a keycap
  bar with a blue `NORMAL` badge, `1/3: welcome.md  219 words`, and dark
  bordered keycap pills for the real shortcuts (`^N New` … `^Q Quit`).
  Cursor line/column/percentage and saved/edited state update live; secondary
  keycaps drop cleanly as the terminal narrows; `Esc` outside search opens the
  command palette. Screenshots: `docs/screenshots/tui.png` and
  `docs/screenshots/footer.png`.
- Replay and Explore now share the same two-row footer layout and keycap
  style, each in its own accent. Replay has a green `REPLAY` badge and
  `Space Pause`/`Resume`/`Replay`, `← −10`, `→ +10`, `R Restart`,
  `^T Preview`/`Source`, `Q Close`; its event counter, elapsed/total time and
  playing/paused/finished status moved from the card header into the footer
  status line, leaving the card title and progress bar. Explore has a purple
  `EXPLORE` badge, visited position and word count, `S Replay` (when Soul is
  installed), `B Back`, `R Restart`, `Tab Map`, `? Help`, `Q Back`, and live
  step/visited/Soul state in the status line. Both mode top-bar labels match
  their badge colour, and secondary keycaps drop cleanly as the terminal
  narrows. Screenshot: `docs/screenshots/replay.png`; refreshed
  `docs/screenshots/explore.png` and `docs/screenshots/explore-map.png`.
- Ink's TUI scrollbars are a one-cell hairline instead of Textual's block
  scrollbar: a faint continuous track with a `┃` thumb (hover lighter, drag
  blue), transparent background and the usual palette accents across the
  editor, preview, replay and Explore overlays. Screenshots:
  `docs/screenshots/scrollbar.png` and `scrollbar-preview.png`.
- The right panel's LINKED NOTES and OUTLINE are separate scroll windows, each
  with Ink's hairline scrollbar; metadata stays fixed, short sections do not
  show a bar, and opening another note resets both to the top.
- The Explore map pans on both axes: arrow keys scroll left/right as well as
  up/down (and Shift+mouse wheel scrolls sideways), and the map canvas keeps
  its full width instead of wrapping lines at the viewport edge.
- Markdown tables render as Ink cards in the TUI preview, Replay preview,
  Explore body and `ink note read`: rounded hairline frame, a header strip,
  quiet row rules and the source's `left`/`center`/`right` column alignment.
  Screenshot: `docs/screenshots/tables.png`.
- `ink open` with no target opens Ink's own TUI, and `ink "Vault/Note.md"`
  resolves the note inside a discovered vault while keeping the vault root for
  wikilinks.

### Fixed

- Selected text in the preview, right panel, Replay, Explore and search fields
  now uses Ink's deep-navy selection (`#26385a` with bright text) instead of
  Textual's default saturated blue; the editor already matched.
- The `Ctrl+T` preview takes keyboard focus and scrolls without a mouse:
  `↑`/`k` and `↓`/`j` move a line, `PageUp`/`PageDown` (or `Space`) move a
  page, and `Home`/`End` jump to the top or bottom.
- A vault note that is not valid UTF-8 stays listed instead of crashing the
  TUI; opening it shows an error notice and the rest of the vault stays usable.

- Rendered Markdown views — the editor's `Ctrl+T` preview, Replay's rendered
  preview, Explore's settled/fallback body and `ink note read` — now hide
  Soul directive fences and `[fade:...]...[/fade]` inline tag markers, showing
  only the prose. Code fences and inline code are left untouched. Ink's tag
  extraction and editor/Replay source highlighting ignore `#colour` values
  inside Soul markup, so directive colours no longer appear as `#tags` in the
  sidebar, tag panel, search or editor.
- Notes and `.story` recordings are saved through a sibling temporary file and
  replaced atomically, so a failed or interrupted save leaves the previous
  version intact; delete confirmations prompt on stderr.
- Explore's Soul replay now works from both `ink explore` and the `Ctrl+G`
  overlay inside Ink. Playback frames thread back through the running App,
  follow the Explore scroller, and never call app methods that ExploreScreen
  does not own; help shows the Soul keys inside Ink too. Moving, going back,
  restarting, opening the map/help, skipping, scrolling, resizing, replaying
  again and leaving while a replay runs all cancel the old worker and settle
  cleanly. Malformed directives fall back to plain prose with an error notice,
  and inline tags such as `[fade]...[/fade]` inside a paragraph render their
  inner text without tripping over Soul's marker styles.
- `ink note new` no longer claims a brand-new note already exists. `Storage`
  now reports whether it actually created the file.
- Missing notes exit with status 1 for `read`, `edit`, `delete` and `glow`,
  instead of printing and returning success.
- `ink tui` refuses a non-interactive terminal instead of failing inside
  Textual.
- `ink tui` no longer crashes on mouse release (`AttributeError: 'InkTUI'
  object has no attribute 'release_mouse'`). Textual 8 dropped
  `App.release_mouse()`; the sidebar divider is now a self-contained drag
  handle using the widget-level `capture_mouse()`/`release_mouse()` pair.
- `note list` only lists `*.md` files, sorted.
- Local personal dot-directories (`.chatlog/`, `.journal/`, `.lecture/`) are
  no longer tracked or published; they stay on disk and are ignored by git.
- CLI audit fixes: unreadable files, invalid UTF-8 and directory paths where
  files are expected now print a clear error and exit 1 instead of a
  traceback; `ink --version` works; editor/optional-tool failures exit
  non-zero; broken pipes end quietly with status 0; log entries stay one
  physical line (newlines/backslashes escaped) and are capped at 4096
  characters; terminal display preserves literal markup and tabs while
  escaping control characters such as ANSI ESC.
- `ink note delete` asks before deleting and refuses non-interactively unless
  given `--yes`; `ink note new`/`edit` refuse non-interactive editors instead
  of hanging, and `note select` exits 1 when `fzf` is missing or there is no
  terminal.

### Changed

- `Config` exposes `base_dir` and `path`; the base directory is resolved on
  access so a changed `$HOME` is respected.
- `Storage` owns reading, writing, appending and deleting; `utils` keeps only
  pure helpers (`slugify`, `log_parser`).
- Slugs fold accents (`Café Résumé` → `cafe-resume`) instead of dropping them.
- Log lines are formatted `YYYY-MM-DD HH:MM | text`.
- Removed dead code: `main.py`, `log/commands/delete.py`, the unused `Display`
  class, and the `glow_note_content` stub.

### Added

- Shared rooms: when `pulse-cli` is installed, `ink share <note>` hosts one
  note as a live Pulse room and `ink join <host:port>` joins someone else's,
  with a dark-navy shared editor inside Ink (or Pulse's standalone page as a
  fallback). Both writers edit the same Markdown, see each other's cursor as a
  quiet coloured underline, can veil/reveal their unfinished words with `F2`,
  and the host saves the converged note atomically on `Ctrl+S` or leaving.
  A guest is shown only the note's filename, never a path, and writes nothing
  to disk; shared notes record a
  two-author `.story` (extra `authors` and per-event `actor` fields, ignored by
  other Recho readers) and Replay names both writers and colours whose hand
  moved. `F2` and the command palette's **Share note** open a room from the
  editor; the help overlay gained a **Shared room** section. Pulse remains
  optional: without it Ink works offline and the commands explain what is
  missing.
- Explore mode: `ink explore [TITLE]`, `Ctrl+G` in the editor, and an
  **Explore links** command-palette entry build a transient Shard slide graph
  from the connected component of notes joined by `[[wikilinks]]`. Links are
  treated as two-way corridors, notes stay plain Markdown with no frontmatter
  or conversion, and missing targets are listed rather than turned into rooms.
  Connected notes are laid onto a compact grid; adjacent notes become compass
  exits and map lines, while extra links become numbered overflow jumps (`1`–`9`)
  so no linked note is lost. The reader keeps Shard's `hjkl`/arrow movement,
  `b` history, `r` restart, visited markers, `Tab` map, help and optional Soul
  replay (`s`/`Space`) in Ink's quiet palette; `q`/`Esc` returns to writing.
  Opening Explore from the editor saves the current note first and remains
  read-only. Screenshots live at `docs/screenshots/explore.png` and
  `docs/screenshots/explore-map.png`.
- Replay redesign: the replay screen now uses the same quiet card chrome and
  shared footer instead of the default header/footer and unrelated main
  shortcuts. The card shows the title and a slim progress bar; the footer
  status line carries the event counter, elapsed/total time and status. The
  note text is colour-highlighted
  as Markdown source by default, and `Ctrl+T` toggles between coloured
  source and a rendered Markdown preview during replay; `Space` also restarts
  a finished replay.
- Muted, card-styled TUI: the three panes are inset rounded cards on a deep
  navy background with thin low-contrast borders. The top bar is a calm
  pencil/version/path/status line.
- Sidebar refinements: `▤ NOTES` and `◈ TAGS` headings, per-note file markers,
  tinted dark `#tag` chips with bright text, a bordered search field and a
  separate boxed tag card; the resizable divider remains.
- Context refinements: `Word Count: N words` formatting, muted uppercase
  section labels, a small node-link glyph graph for linked notes (boxes
  joined by box-drawing lines; hollow nodes for missing targets), and a
  subdued heading outline.
- `Ctrl+T` toggles a rendered Markdown preview of the note in the editor
  card (`Ctrl+T` again returns to editing; the footer hint changes to
  `Edit`).
- Custom `TextAreaTheme` with Markdown syntax highlighting for headings,
  tags, links, tasks, code and emphasis, plus a tinted cursor line and
  selection; per-tag tints are shared with the sidebar and tag card.
- The TUI is now a three-pane writing space: a sidebar with search, per-note
  time/tags and a tag summary; the `TextArea` editor under the note's filename;
  and a context pane with created/modified dates, word count, linked-note
  graph and a Markdown outline. The right pane hides below 110 columns. A top
  bar shows the notes path and saved/edited state; `Ctrl+F` searches notes by
  title, content or tag and `Ctrl+Q` quits.
- The Textual TUI is now a real writing space: sidebar of notes, `TextArea`
  editor, new-note prompt, command palette, save on `Ctrl+S` and on exit.
  Edits are recorded through `recho-cli` as position-aware events in a
  `<slug>.story` sidecar; `Ctrl+R` (or `ink note replay TITLE`) plays them
  back, with pause and seek. External edits reset the recording instead of
  replaying a history that no longer matches the note.
- `ink --version`.
- `ink note delete --yes` for non-interactive deletion.
- `ink log list` and `ink log search QUERY`.
- `ink note replay TITLE`.
- `python -m ink` entry point.
- Real tests for config, storage, models, utils, rendering, editor, the
  recording bridge, replay, the TUI, the link graph and the palette (82 tests).
- README, MIT LICENSE, ruff and dev extras.

## v0.2.0

### Added

- Shared rooms: when `pulse-cli` is installed, `ink share <note>` hosts one
  note as a live Pulse room and `ink join <host:port>` joins someone else's,
  with a dark-navy shared editor inside Ink (or Pulse's standalone page as a
  fallback). Both writers edit the same Markdown, see each other's cursor as a
  quiet coloured underline, can veil/reveal their unfinished words with `F2`,
  and the host saves the converged note atomically on `Ctrl+S` or leaving.
  A guest is shown only the note's filename, never a path, and writes nothing
  to disk; shared notes record a
  two-author `.story` (extra `authors` and per-event `actor` fields, ignored by
  other Recho readers) and Replay names both writers and colours whose hand
  moved. `F2` and the command palette's **Share note** open a room from the
  editor; the help overlay gained a **Shared room** section. Pulse remains
  optional: without it Ink works offline and the commands explain what is
  missing.
- Modular CLI architecture with Typer
- Nested `ink note` commands
- Create, edit, read and list notes
- Glow integration for Markdown rendering
- fzf integration for fuzzy note selection
- Initial Textual TUI prototype
- Improved project structure

### Changed

- Reorganized CLI into modular command files
- Improved architecture and code separation
