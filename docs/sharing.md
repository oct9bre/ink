# Shared rooms

[Pulse](https://github.com/oct9bre/pulse-cli) is installed with Ink, so
`ink share` opens one note as a room where two people write the same Markdown
page together. Ink still checks at runtime: when Pulse cannot be imported (for
example in a source checkout without dependencies) Ink works exactly as before,
offline, and `ink share` / `ink join` say what is missing.

```bash
ink share "First Thought"            # host the note; prints an invite line
ink share "First Thought" --name Hans --port 5000 --bind 127.0.0.1
ink join 192.168.1.20:4747 --name Amina
```

`ink share` accepts a note title from `~/.ink/notes`, a note path, or a note
inside a vault, but never a directory. Options are `--port`/`-p` (1–65535,
default `4747`), `--bind` (default `0.0.0.0`) and `--name`/`-n`. `ink join`
takes the host's `HOST[:PORT]` address and `--name`/`-n`.

Inside the TUI, `F2` (the `F2 Share` keycap or **Share note** in the palette)
opens a small dialog: the first time it asks for the name people see beside
your cursor (an explicit `--name` on `ink share`/`ink join` also saves it, in
`~/.ink/share.json`), then you choose **Host this note** or **Join a room**.
Hosting saves the note first and opens the room; joining asks for the host's
address, remembers the note you were writing and returns to it when you leave.
In a room the sidebar, right panel and preview are hidden so the one page has
the screen. The top bar shows `shared`, the
note's filename, who is here in their own accent, and the host's invite line
until someone joins. A room keeps Ink's navy writing screen: hosting shows the
usual cyan `SHARED` badge, while joining someone else's note marks the room
violet (badge, `guest` label and editor card border) so you can feel whose space
you are in. Each writer sees another's cursor as a pulsing coloured marker on
the character they are on — a solid block that alternates with a coloured
underline, so it never vanishes while you glance over; the first is purple,
further writers cycle through the palette — with no typing indicators, read
receipts, timers or scores. Edits are merged live through Pulse's session relay.
Markdown stays plain throughout; the host saves atomically to the note's own
path.

- **Veil** — `F2` in a room hides your edits until you reveal them again. The
  other writer sees that you are veiled and where your cursor is, not the words
  in between.
- **Whose hand** — both writers can edit and veil. Replay for a shared note
  shows both names in the title and the writer behind each event in the status
  line, using the optional `authors`/`actor` fields Ink adds to the `.story`
  sidecar (other readers ignore them).
- **Long names** — a long folder path or filename is elided in the middle in
  the top bar, title and status line so one line never wraps the layout.
- **Guest** — a guest is never told the host's filesystem path and writes
  nothing to disk; only the host saves. If the host leaves, the guest's editor
  goes read-only and says `disconnected — this note is not saved here`.
- **Trust** — rooms are plaintext TCP on your local network with no
  authentication; share the address only with the person you are writing with.

`ink share` and `ink join` need an interactive terminal. When the `pulse`
package is importable Ink opens its own room with Pulse's session engine and
Ink's own chrome; otherwise it falls back to the `pulse` executable's page.
