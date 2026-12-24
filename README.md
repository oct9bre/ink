# Ink

A quiet place for notes and logs in the terminal.

Ink keeps Markdown notes and one-line logs under `~/.ink`, as plain files you
can read, grep, sync or delete. It also keeps the writing itself: every edit is
recorded beside the note, so a finished piece can be replayed with its original
pauses. Notes link with `[[wikilinks]]`, and Ink can walk those links as
connected rooms.

![Ink TUI](docs/screenshots/tui.png)

## Install

Requires Python 3.10+ and `git`.

```bash
pipx install git+https://github.com/oct9bre/ink.git
```

Try it without installing, using [uv](https://docs.astral.sh/uv/):

```bash
uvx --from git+https://github.com/oct9bre/ink.git ink
```

Ink installs [Recho](https://github.com/oct9bre/recho-cli),
[Shard](https://github.com/oct9bre/shard-cli) and
[Pulse](https://github.com/oct9bre/pulse-cli) at reviewed revisions, so replay,
Explore and shared rooms work out of the box. Soul playback for Explore is an
optional extra:

```bash
pipx install "ink[soul] @ git+https://github.com/oct9bre/ink.git"
```

## Quick start

```bash
ink                              # open the TUI on ~/.ink/notes
ink note new "Meeting Notes"     # create and open in $EDITOR or Ink
ink note read "Meeting Notes"    # render it in the terminal
ink log "the lamp answered"      # append a line
ink log -n 5                     # read the last five
ink explore "Meeting Notes"      # walk its [[wikilinks]]
ink "Study Vault"                # open an existing folder in place
```

Inside the TUI: `Ctrl+N` new note · `Ctrl+S` save · `Ctrl+R` replay · `Ctrl+G`
explore · `Alt+Z` zen · `F2` share · `Esc` commands · `F1` help.

## Replay

Every edit is stored beside the note as `<slug>.story`. `Ctrl+R` in the TUI, or
`ink note replay "Meeting Notes"` in the shell, plays those events back — the
typing, the deletions, the pauses. `Ctrl+T` switches between the recorded
Markdown source and a rendered preview while it plays.

## Explore

`ink explore "Meeting Notes"` opens Shard over your existing notes. Wikilinks
become two-way doors, notes that do not exist yet are listed but not opened,
and no frontmatter or conversion is added. When Soul is installed, `s` replays
the current note with its effects.

## Vaults

Existing folders open in place:

```bash
ink "Study Vault"                 # vault name, searched in common places
ink ~/Projects/"Study Vault"      # or any directory
ink "Study Vault/Home.md"         # or a note inside it
```

Nothing is moved or rewritten until you edit and save. `.obsidian/`, `.git/`,
dotfiles and `.story` recordings are skipped; notes are read recursively.

## Shared rooms

One note can open as a live room for two writers:

```bash
ink share "First Thought"         # host; prints an invite line
ink join 192.168.1.20:4747 --name Hans
```

Both writers can edit and `F2` veils unfinished words; the host saves the
converged Markdown back to the note. Rooms are plaintext TCP on your local
network, with no authentication — share the address only with the person you
are writing with.

## More

- [CLI reference](docs/cli.md) — notes, logs, storage and exit codes
- [TUI, Replay and Explore](docs/tui.md) — layouts, key maps and vault rules
- [Shared rooms](docs/sharing.md) — presence, veil, guest and trust rules
- [`VISION.md`](VISION.md), [`DESIGN.md`](DESIGN.md) —
  why Ink exists and how it is put together
- [`CHANGELOG.md`](CHANGELOG.md)

## Development

```bash
git clone https://github.com/oct9bre/ink.git
cd ink
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
ruff check src tests
```

## License

MIT
