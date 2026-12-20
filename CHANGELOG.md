# Changelog

## Unreleased

### Fixed

- `ink note new` no longer claims a brand-new note already exists. `Storage`
  now reports whether it actually created the file.
- `ink log "text"` works as documented. `log` is one command that dispatches on
  its first word, so `ink log today`, `ink log list` and `ink log search QUERY`
  read the log back without a nested `log log`.
- `ink log today` no longer crashes on a fresh install; it creates the log
  directory and says "No logs yet" instead.
- Missing notes exit with status 1 for `read`, `edit`, `delete` and `glow`,
  instead of printing and returning success.
- `ink tui` refuses a non-interactive terminal instead of failing inside
  Textual.
- `ink tui` no longer crashes on mouse release (`AttributeError: 'InkTUI'
  object has no attribute 'release_mouse'`). Textual 8 dropped
  `App.release_mouse()`; the sidebar divider is now a self-contained drag
  handle using the widget-level `capture_mouse()`/`release_mouse()` pair.
- `note list` only lists `*.md` files, sorted.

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

- Rich colour across the TUI: badge-style top-bar status pills, per-tag chip
  colours in the sidebar and tag panel, level-coloured outline entries,
  coloured metadata/links, colour-coded footer key badges, and a custom
  `TextAreaTheme` with Markdown highlighting for headings, tags, links,
  tasks, code and emphasis (plus a colourful cursor/selection).
- The TUI is now a three-pane writing space: a sidebar with search, per-note
  time/tags and a tag summary; the `TextArea` editor under the note's filename;
  and a context pane with created/modified dates, word count, `[[wikilink]]`
  links and a Markdown outline. The right pane hides below 110 columns. A top
  bar shows the notes path and saved/edited state; `Ctrl+F` searches notes by
  title, content or tag and `Ctrl+Q` quits.
- The Textual TUI is now a real writing space: sidebar of notes, `TextArea`
  editor, new-note prompt, command palette, save on `Ctrl+S` and on exit.
  Edits are recorded through `recho-cli` as position-aware events in a
  `<slug>.story` sidecar; `Ctrl+R` (or `ink note replay TITLE`) plays them
  back, with pause and seek. External edits reset the recording instead of
  replaying a history that no longer matches the note.
- `ink log list` and `ink log search QUERY`.
- `ink note replay TITLE`.
- `python -m ink` entry point.
- Real tests for config, storage, models, utils, rendering, editor, the
  recording bridge, the TUI and the CLI (74 tests).
- README, MIT LICENSE, ruff and dev extras.

## v0.2.0

### Added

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
