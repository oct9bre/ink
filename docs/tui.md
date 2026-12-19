# Ink TUI

> A terminal writing space for thoughts that deserve to remain.

Ink started as a small CLI for creating and managing notes.

The TUI is the next layer.

It should feel less like a file manager and more like **entering a small room where your writing lives**.

The goal is not to reproduce a graphical note-taking application inside the terminal.

The goal is to make writing, reading, navigating, and discovering notes feel natural inside a terminal.

---

## 1. Vision

Ink TUI is a terminal interface for a personal collection of Markdown notes.

The user should be able to:

* open Ink
* see their writing
* browse notes
* search
* read comfortably
* create a note
* edit a note
* move between notes
* discover old writing
* return to exactly where they left off

The interface should stay quiet.

Ink is not supposed to constantly demand attention.

It should get out of the way and let the writing become the interface.

---

# 2. Design Philosophy

## 2.1 Writing first

The primary object in Ink is not the note file.

It is the **thought** contained inside it.

Avoid UI that makes the filesystem feel more important than the writing.

Bad:

```text
/home/omar/.local/share/ink/notes/2026/09/random-thought.md
```

Better:

```text
Random Thought

September 10, 2026
```

The filesystem is implementation.

The writing is the product.

---

## 2.2 Terminal-native

Ink should feel like it belongs in a terminal.

It should embrace:

* keyboard navigation
* Vim-style bindings where appropriate
* command palette
* fuzzy search
* Markdown rendering
* terminal colors
* mouse support where useful
* split views
* status bars
* fast startup
* offline operation

It should not attempt to imitate a web application.

---

## 2.3 Quiet interface

The UI should have a low visual noise floor.

Avoid:

* unnecessary borders
* excessive icons
* giant headers
* constant animations
* meaningless colors
* notification spam

Use visual emphasis only when it communicates something meaningful.

---

## 2.4 Everything should be reachable from the keyboard

The mouse may be supported.

It should never be required.

A user should be able to perform the entire workflow without touching the mouse.

---

# 3. The Core Experience

When Ink starts:

```text
┌──────────────────────────────────────────────────────────────┐
│ INK                                              23 notes   │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  Today                                                       │
│                                                              │
│  > The things I wanted to remember                           │
│    September 10                                             │
│                                                              │
│    Why I like terminal interfaces                            │
│    September 9                                               │
│                                                              │
│    A strange dream                                           │
│    September 8                                               │
│                                                              │
│  Recent                                                      │
│                                                              │
│    Running again                                             │
│    September 6                                               │
│                                                              │
│    About Shards                                              │
│    September 4                                               │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│ ↑↓ navigate   Enter open   n new   / search   q quit        │
└──────────────────────────────────────────────────────────────┘
```

This is only an example.

The final interface should emerge from actual usage rather than being designed entirely beforehand.

---

# 4. Main Views

Ink TUI should initially have four major views.

```text
                 ┌─────────────┐
                 │   Library   │
                 └──────┬──────┘
                        │
             ┌──────────┼──────────┐
             │          │          │
             ▼          ▼          ▼
          Reader      Editor     Search
```

---

## 4.1 Library

The library is the default view.

Responsibilities:

* display notes
* sort notes
* group notes
* navigate
* open notes
* create notes
* delete notes
* search

Possible sorting:

```text
Recent
Oldest
Title
Modified
Created
```

Possible grouping:

```text
Today
Yesterday
This week
Earlier
```

The library should not expose every filesystem detail.

---

# 5. Reader

The Reader is where Ink should feel special.

Example:

```text
╭─────────────────────────────────────────────────────────────╮
│ The Things I Wanted To Remember                             │
│ September 10, 2026                                          │
╰─────────────────────────────────────────────────────────────╯


I don't want to forget how this period of my life felt.

Not the exact events.

The feeling.

The strange little things that seemed meaningless
at the time.


──────────────────────────────────────────────────────────────

↑↓ scroll     e edit     n new     ←→ note     Esc library
```

Markdown should be rendered.

For example:

* headings
* emphasis
* code
* lists
* quotes
* links
* horizontal rules

The reader should prioritize **comfortable reading** over displaying as much information as possible.

---

# 6. Editor

The editor should initially remain simple.

Ink should not immediately attempt to become a complete text editor.

The first implementation may use an existing terminal text editor or a Textual editing component.

The important workflow is:

```text
Library
   ↓
Open
   ↓
Reader
   ↓
Edit
   ↓
Save
   ↓
Reader
```

Eventually Ink may provide its own editor experience.

But the first TUI should not spend months reinventing Vim.

---

# 7. Search

Search should be fast and central.

Press:

```text
/
```

to enter search.

Example:

```text
┌──────────────────────────────────────────────────────────────┐
│ Search: safia                                               │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│ > Things I never said                                       │
│   ...I remembered Safia when...                             │
│                                                              │
│   Three months of writing                                   │
│   ...the blue drawings I used to make...                    │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

Search should eventually support:

* title search
* content search
* tags
* dates
* fuzzy matching

Potential future syntax:

```text
safia
tag:memory
after:2026-01-01
before:2026-09-01
```

---

# 8. Note Navigation

Reading one note should not require constantly returning to the library.

Inside Reader:

```text
← previous note
→ next note
```

Potential future bindings:

```text
j / k       scroll
h / l       previous / next note
e           edit
n           new note
d           delete
y           copy
o           open externally
Esc         library
```

The exact keybindings should remain configurable.

---

# 9. New Note

Creating a note should be extremely fast.

From anywhere:

```text
n
```

opens:

```text
New note

Title: _
```

After entering the title:

```text
The title of the note
```

Ink creates the Markdown file and opens it.

Potential command-line equivalent remains:

```bash
ink new "The title of the note"
```

The TUI and CLI must share the same underlying storage and logic.

---

# 10. Architecture

The TUI should **not** contain Ink's core logic.

The project should be divided into layers.

```text
                ┌─────────────────────┐
                │       TUI           │
                │   Textual / UI      │
                └──────────┬──────────┘
                           │
                           ▼
                ┌─────────────────────┐
                │    Application      │
                │  actions / state    │
                └──────────┬──────────┘
                           │
                           ▼
                ┌─────────────────────┐
                │      Ink Core       │
                │ notes / search / IO │
                └──────────┬──────────┘
                           │
                           ▼
                ┌─────────────────────┐
                │      Storage        │
                │     Markdown        │
                └─────────────────────┘
```

The existing CLI should eventually use the same core.

This prevents:

```text
CLI implementation
TUI implementation
duplicate logic
```

and instead creates:

```text
              Ink Core
              /      \
           CLI        TUI
```

---

# 11. Suggested Project Structure

Initial structure:

```text
ink-cli/
│
├── pyproject.toml
├── README.md
├── DESIGN.md
│
├── src/
│   └── ink/
│       ├── __init__.py
│       │
│       ├── core/
│       │   ├── notes.py
│       │   ├── search.py
│       │   ├── storage.py
│       │   └── models.py
│       │
│       ├── cli/
│       │   └── app.py
│       │
│       └── tui/
│           ├── app.py
│           ├── screens/
│           │   ├── library.py
│           │   ├── reader.py
│           │   ├── editor.py
│           │   └── search.py
│           │
│           ├── widgets/
│           │   ├── note_list.py
│           │   ├── note_preview.py
│           │   └── status_bar.py
│           │
│           └── theme.py
│
└── tests/
```

This is a starting point, not a law.

Refactor when the application teaches you a better structure.

---

# 12. Data Model

Ink should continue using Markdown files as the source of truth.

Example:

```text
~/.local/share/ink/notes/
```

Possible note:

```text
~/.local/share/ink/notes/
└── the-things-i-wanted-to-remember.md
```

A note may eventually contain frontmatter:

```yaml
---
title: The Things I Wanted To Remember
created: 2026-09-10
modified: 2026-09-10
tags:
  - memory
  - writing
---
```

But frontmatter should only be introduced when it provides real value.

Do not add metadata simply because a database-like design feels sophisticated.

---

# 13. State

The TUI should have a clear application state.

Conceptually:

```python
AppState(
    current_note,
    selected_note,
    notes,
    search_query,
    current_view,
)
```

The UI renders the state.

Actions modify the state.

This should make it possible to reason about the application without thinking about individual widgets.

---

# 14. Commands

The CLI and TUI should eventually expose equivalent concepts.

CLI:

```bash
ink
ink new "A thought"
ink list
ink read "A thought"
ink search "memory"
ink delete "A thought"
```

TUI:

```text
n      → new
l      → library
/      → search
Enter  → read
e      → edit
d      → delete
```

The TUI is another interface to Ink, not a separate application.

---

# 15. Command Palette

Eventually:

```text
Ctrl+P
```

or:

```text
:
```

could open a command palette.

Example:

```text
╭──────────────────────────────────────╮
│ Command                              │
│ >                                     │
├──────────────────────────────────────┤
│ New note                              │
│ Search                                │
│ Go to library                         │
│ Toggle preview                        │
│ Delete note                           │
│ Open config                           │
│ Quit                                  │
╰──────────────────────────────────────╯
```

This provides discoverability without cluttering the interface.

---

# 16. Configuration

Possible configuration:

```text
~/.config/ink/
└── config.toml
```

Potential settings:

```toml
[ui]
theme = "default"
show_status_bar = true

[editor]
external = "nvim"

[keys]
new = "n"
search = "/"
```

Configuration should come after the core experience works.

Do not build a configuration system before there is something worth configuring.

---

# 17. Theme

Ink should have a recognizable visual identity.

The aesthetic should be:

```text
quiet
dark
ink-like
minimal
literary
terminal-native
```

Potential visual language:

```text
black / deep blue background
soft white text
subtle blue or indigo accents
occasional brighter emphasis
```

But colors should not be hardcoded throughout the application.

Centralize the theme.

---

# 18. Animations

Animation should be extremely restrained.

Possible uses:

* opening a screen
* command palette
* search results
* subtle transitions

Avoid animation simply because the framework makes it possible.

Ink is a writing tool.

The user's attention belongs to the text.

---

# 19. Mouse

Mouse support may exist.

Useful interactions:

* selecting notes
* scrolling
* clicking buttons
* selecting text

But every important action must remain keyboard-accessible.

---

# 20. Offline First

Ink should work without:

* internet
* accounts
* servers
* APIs
* cloud storage

A user should be able to put their notes on a machine and continue writing forever.

The Markdown files remain readable even if Ink disappears.

This is important.

**Ink must never lock the user's writing into Ink.**

---

# 21. Existing CLI Compatibility

The existing Ink CLI must continue working.

Installing the TUI should not break:

```bash
ink new
ink edit
ink read
ink list
```

The TUI may eventually become the default:

```bash
ink
```

while explicit commands remain available:

```bash
ink new
ink search
ink tui
```

Possible future behavior:

```bash
ink
```

→ open TUI

```bash
ink new "hello"
```

→ perform CLI action

```bash
ink --help
```

→ CLI help

---

# 22. MVP

The first version should be intentionally small.

### Phase 1 — Skeleton

* [ ] Launch Textual application
* [ ] Basic layout
* [ ] Library view
* [ ] Load Markdown notes
* [ ] Display note titles
* [ ] Open a note

### Phase 2 — Reading

* [ ] Markdown rendering
* [ ] Scrolling
* [ ] Previous / next note
* [ ] Return to library
* [ ] Status bar

### Phase 3 — Writing

* [ ] Create note
* [ ] Edit note
* [ ] Save note
* [ ] Delete note
* [ ] Confirm destructive actions

### Phase 4 — Search

* [ ] Search input
* [ ] Fuzzy title search
* [ ] Content search
* [ ] Search result navigation

### Phase 5 — Polish

* [ ] Theme
* [ ] Keybindings
* [ ] Command palette
* [ ] Mouse support
* [ ] Configuration
* [ ] Error handling
* [ ] Tests

---

# 23. Things NOT to Build Yet

Ink TUI should deliberately avoid becoming:

* a Notion clone
* a full IDE
* a database application
* a task manager
* a calendar
* a social network
* a cloud-sync platform
* a collaborative editor
* a complete Vim replacement

Especially avoid premature features such as:

```text
plugins
AI
cloud sync
accounts
databases
complex tagging systems
```

The first goal is simply:

> **Open Ink. Find a thought. Read it. Write another one.**

---

# 24. Future Possibilities

Once the core TUI feels good, Ink could grow into something much more interesting.

### Timeline

```text
Ink
 │
 ├── Library
 │
 ├── Reader
 │
 ├── Editor
 │
 ├── Search
 │
 └── Timeline
```

A timeline could let the user travel through their writing chronologically.

---

### Memory

Search could eventually answer:

```text
When did I write about this?
```

and surface related notes.

---

### Traces

Ink could connect with the other tools in the user's terminal ecosystem.

For example:

```text
ash
 │
 └── directory traces
          │
          ▼
        ink
          │
          └── written traces
```

A directory could contain a trace pointing back to an Ink note.

---

### Replay

Ink could eventually interact with `recho-cli`.

A note might have a history:

```text
Written
   ↓
Edited
   ↓
Rewritten
   ↓
Deleted sentence
   ↓
Restored
```

The goal would not simply be version control.

It would be:

> seeing how a thought changed.

---

# 25. Relationship With Other Tools

Ink should remain focused.

Other tools can handle specialized experiences.

```text
ink       → writing
recho     → writing history / replay
ash       → directory traces
shard     → spatial writing
xta       → connections / tags / filesystem ideas
yank      → terminal clipboard workflow
soul      → terminal visual effects
```

Ink does not need to absorb all of them.

Instead, they can eventually form an ecosystem.

---

# 26. Design Principle

The most important rule:

> **Do not build features because they are technically interesting. Build them because they make the experience of writing better.**

The terminal is not the product.

The TUI is not the product.

The Markdown files are not even really the product.

The product is the feeling of being able to sit down, open Ink, and say:

```text
I have something to write.
```

and immediately begin.

---

# 27. Definition of Success

Ink TUI succeeds when the user stops thinking about the interface.

They open it.

They see their notes.

They choose one.

They read.

They write.

They leave.

And the next time they return, their thoughts are still there.

```text
$ ink

          your words are still here.
```

