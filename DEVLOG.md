# Dev Log

## 2026-07-17

Let's start building our first command

```bash
ink new
```

## 2026-07-21

This is say 5 i think.

i made some working commands

```bash
ink note --help
```

```bash
╭─ Commands ───────────────────────────────────────────────────────────────╮
│ new     Create a new note and open it in your editor.                    │
│ edit    Open a note in your default terminal editor.                     │
│ delete  Delete a note.                                                   │
│ read    Read and display a note in the terminal.                         │
│ glow    Read and display a note in the terminal using Glow.              │
│ select  Interactive fuzzy selection of notes (requires fzf).             │
│ list    List all your notes in a beautiful table.                        │
╰──────────────────────────────────────────────────────────────────────────╯
```

`select` and `list` doesnt work now i broke the code yesterday lol

i get exsited about making another feature

```bash
ink log --help
```

```bash
╭─ Commands ───────────────────────────────────────────────────────────────╮
│ log     Quick note.                                                      │
│ today                                                                    │
│ list                                                                     │
│ search                                                                   │
╰──────────────────────────────────────────────────────────────────────────╯
```

the problem i faced is .. my code actually doens't create the base dir for the files storage

i thought to my self then how did it work? with notes?

remind me that i broke the code before and never fixed it.

i tried to go back and see what the pattren i followed

but somehow i couldn't understand my code..

so i thought to my self i need to write tests so i can own my code again!

and understand how evrything should work..

i tried to .. write some tests...

and found out that..my code isn't testable..

evrything is tangled man!

the bigest mistake i made is making the model

like note know to much..

a paper shouldn't know how to deleter and create it self?

it only knows how it's name and content!

---

>Sorry for not writing the past 3 days..

I didn't know .. the importance..of..documanting..!!

i'll try to be more consistent about it.

maybe i'll start refactoring the models file.

---

its 5:01 AM

done i made my structre...better i think?

well at least now i understand it better lol

i can see it all in my head!

probably i'll forget it by tomorow..

well i'll write comments as much as i can.

and before i forget this is a message...

For my future self..

>Don't blindly refactor because AI suggests it.

it's my ink.

I refactored the whole structure now!

And finally evrything is working again :)

But this time it's simpler !
