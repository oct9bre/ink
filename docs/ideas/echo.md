g Ink Replay
> *Preserve not only what was written, but how it came to exist.*

---

# Vision

Most note-taking applications preserve only the final result.

```
I forgive him.
```

Ink Replay aims to preserve the **entire writing journey**.

Not only the finished sentence...

...but the hesitations,
the pauses,
the deletions,
the rewrites,
and the moments of uncertainty.

The goal is not to record text.

The goal is to preserve **thought in motion**.

---

# Philosophy

There is a difference between:

> What someone wrote.

and

> How someone arrived there.

Sometimes the journey says more than the final sentence.

Example:

```
I hate...

(delete)

I can't...

(delete)

I forgive him.
```

Reading only the final sentence hides the emotional process.

Ink Replay makes that process visible.

---

# Two Reading Modes

## 1. Read Mode

The traditional experience.

```
ink note read diary
```

Shows only the final note.

---

## 2. Replay Mode

```
ink replay diary
```

after thinking i might change it into a better name

```
ink echo diary
```

Instead of showing the final note instantly...

Ink reconstructs the writing process exactly as it happened.

The reader watches the note being created.

>Echo is not a recording of what was typed. 
>
>It is a reconstruction of what it felt like to write it.

---

# Example Replay

Instead of:

```
Today was difficult.
```

the replay becomes:

```
T
To
Tod
Toda
Today

(wait)

Today I

(backspace)

Today

(wait)

Today was

(wait)

Today was difficult.
```

The note becomes a story.

---

# Why?

The writing process contains information that disappears forever.

Examples:

- hesitation
- uncertainty
- confidence
- long pauses
- constant rewriting
- emotional struggle

The final document hides all of these.

---

# Ink Editor

This feature works only inside the Ink editor.

Reason:

External editors (Vim, Helix, VSCode, Nano...)

do not expose every key press to Ink.

The Ink editor owns the writing session and therefore can record everything.

---

# Event Recording

Ink does NOT record video.

Ink records writing events.

Example:

```
00.000 Insert("H")
00.150 Insert("e")
00.240 Insert("l")
00.320 Insert("l")
00.400 Insert("o")

03.120 Pause

03.450 Backspace

03.520 Insert("a")
```

The replay engine rebuilds the writing session from these events.

---

# Recorded Events

Possible events:

- Insert Character
- Delete Character
- Delete Word
- New Line
- Cursor Move
- Paste
- Undo
- Redo
- Save
- Pause
- Resume

---

# Replay Engine

The replay engine starts with an empty buffer.

Then executes every event in chronological order.

Example:

```
Insert H

↓

H

Insert e

↓

He

Insert y

↓

Hey

Backspace

↓

He
```

The final note naturally appears.

---

# Replay Modes

## Cinematic

Replay using the original timing.

If the author paused for 90 seconds...

the replay pauses for 90 seconds.

Perfect for emotional journals.

---

## Condensed

Compress long pauses.

Example:

Original:

```
Pause: 2 minutes
```

Replay:

```
Pause: 0.5 seconds
```

Same feeling.

Faster viewing.

---

# Emotional Metadata

Replay can expose statistics.

Example:

```
Writing Time

18 minutes

Longest Pause

2m 31s

Characters Deleted

127

Words Typed

642

Undo Operations

18
```

---

# Heatmap

Imagine a note where difficult sections become visible.

Paragraphs that were rewritten many times could appear darker.

Easy paragraphs remain normal.

Example:

```
██████████
██████
██
██████████████
```

The reader immediately sees where the author struggled.

---

# Future Ideas

## Timeline

```
Thinking

██████

Typing

████████████

Deleting

███

Idle

████
```

---

## Ghost Mode

Replay deleted text briefly before it disappears.

Example:

```
I hate—

(delete)

I forgi...
```

The reader witnesses abandoned thoughts.

---

## Memory Fade

Deleted words fade away instead of disappearing instantly.

Inspired by the CSS animation experiments from the June 30 project.

---

## Emotional Effects

Possible replay effects:

- Whisper
- Memory Fade
- Echo
- Shake
- Glitch
- Slow Reveal
- Flashback

These may become part of a future Ink rendering engine.

---

# Storage Format

Each note may have two files.

```
journal.md
journal.replay
```

The markdown file stores the final version.

The replay file stores writing events.

This keeps replay optional.

---

# Why Not Screen Recording?

Screen recording captures pixels.

Ink Replay captures intent.

Replay data is:

- searchable
- compressible
- editable
- analyzable
- portable

---

# Inspiration

This feature was inspired by a long-standing idea:

> "What if someone could experience the exact moment a note was born?"

Instead of reading memories...

they relive them.

---

# Long-Term Vision

Ink is not simply a note-taking application.

Ink is a place where thoughts leave footprints.

Most software preserves results.

Ink preserves the journey.

> **Because sometimes the pauses tell the real story.**

