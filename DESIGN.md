# Design

>Shared infrastructure lives in core/. Domain logic lives in feature packages.


```bash
Typer Commands
       │
       ▼
   Note / Log / TUI
       │
       ▼
    Storage
       │
       ▼
    Config
       │
       ▼
 File System
 ```

 # Ink Architecture

## What is Ink?

...

## Where are notes stored?

...

## Who reads notes?

...

## Who edits notes?

...

## Who talks to SQLite?

...

## Who should never know SQLite exists?

...

## Why Storage receives a path instead of building one

Originally Storage created Config internally.

After refactoring, Config is responsible for resolving paths, while
Storage only performs filesystem operations.

Benefits:

- Easier to test
- Fewer hidden dependencies
- Storage can be reused with any directory