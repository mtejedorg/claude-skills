# Remote store

Some projects keep their backlog on a server instead of in `BACKLOG.md`: one store for every
project, each item on a git branch, so filing or closing an item needs no commit, branch switch
or merge. The project's CLAUDE.md says so:

```markdown
- Backlog: enabled, remote `<project>` (default branch `<branch>`)
```

The store is reached through MCP tools named `backlog_*` (a connector may add a prefix to the
names). This skill does not say where the server is: the session either has the tools or not.
A server that offers them: any MCP server with the tool contract below (one implementation is a
small SQLite service with an append-only history table).

## Commands

Same model as the file: same IDs and id series, priorities P0-P4, types, states
(`[ ] [/] [?] [!] [u] [x]`), stamps and output lines, plus a `[branch <name>]` field and, when
the item has any, a `[comp a,b]` field (see Components) and an `[auto]` field. Pass `project` (the name in the
CLAUDE.md line) to every tool.

| File command | Tool |
|---|---|
| `add "T" "detail" -p P1 -t bug -r path:1 --test "..." [-s MED] [-c cli,web] [--auto]` | `backlog_add(project, title, detail, prio, type, refs, test, branch, series, components, auto)` |
| `list [filters]` / `list -n 5` | `backlog_list(project, filters, branch, limit)`; same filter words |
| `get 12` | `backlog_get(project, "12")` |
| `start` / `done` / `tested` / `fail` / `reopen` | `backlog_update(project, id, action, note)` |
| `block` / `decide` / `resume` | `backlog_update(project, id, "block" \| "needs_decision" \| "resume", note)` |
| `set 12 -p P1 --text ... --test ... -c="+web -cli" --auto / --no-auto` | `backlog_set(project, id, prio, type, text, test, branch, components, auto)` (`auto` true or false; leave it out to keep it) |
| `components [add name "description" \| rename name new \| remove name]` | `backlog_components(project, action, name, description, new_name)` |
| (plan document of an item) | `backlog_plan(project, id, action, body, note, version, old, new)`: see Plans |
| `view` | `backlog_export(project)` → write it to a temp file → `bk.py view --file <that file>` |
| `init` | `backlog_init(project, default_branch)`; an existing `BACKLOG.md` goes in with `backlog_import` (dry run first, then `apply`), only into an empty project |
| (import a large file) | commit the file to a branch, then `backlog_import(project, default_branch, source="owner/repo@branch:path", main_prefix=...)`: the server reads the committed file and reports its SHA-256; compare it with `sha256sum` of your copy before `apply` |
| (none) | `backlog_projects()`, `backlog_branches(project)`, `backlog_merge(project, from_branch, into_branch)` |
| (rename the id prefix, e.g. BL to GES) | `backlog_rename_prefix(project, new_prefix)` is a dry run listing every change; read it, then `apply=True` (backs the database up first). Numbers stay; citations after "was" (`(Was BL-012.)`) are left as they are |

## Branches

- A new item goes on the branch where its change will be made. Run `bk.py where`: on the default
  branch, leave `branch` empty; on a feature or work branch, pass it when the item belongs to
  that branch's work. A project-wide follow-up stays on the default branch.
- `list` shows every branch; narrow with `branch` when the user asks about one.
- After a git merge of branch A into B: `backlog_merge(project, A, B)` moves A's unfinished items
  to B (closed ones keep A as a record). Housekeeping does this when it sees a merge.

## Components

Optional, and per project: each project registers its own components (a CLI, a web UI, a
desktop app, a server...) and nothing is shared between projects. A project with none behaves
exactly as before. With a list registered:
- `backlog_components(project)` lists them with their counts and the unassigned items.
- On `add`, pass `components` when the item clearly belongs to one or more of them (from what the
  user said, or the paths in its refs); otherwise leave it empty (unassigned). Never invent a
  component: a name that is not in the project's list is refused; ask the user before adding one.
- `list` with `comp:web` shows that component's items (several `comp:` words match any;
  `comp:none` the unassigned).
- `set` with `components`: `cli,web` replaces, `+web -cli` adds and removes, `""` unassigns.

## Plans

An item can carry one plan document (up to 200,000 characters) that lives in the store, not in
git, so every branch reads the same text. Use it for a plan that is approved or being shaped,
not executed yet, and likely to change while it is built. The item holds the state and the
priority; the plan holds the steps.
- `backlog_plan(project, id, "set", body=<whole text>, note="what changed")` attaches it or saves
  a new version; `"edit"` with `old` and `new` replaces the one place where `old` appears (use it
  for small changes during development, so the whole text is not sent again); `"get"` reads the
  current text or `version=N`; `"history"` lists the versions. Old versions are never lost.
- `list` marks an item that has a plan with `[plan vN]`; `get` says so too.
- A large plan is one item per phase, each with its own plan, or one plan on the parent item.
- The plan stays readable after the item is closed. Update the plan in the same turn as the work
  that changes it, and say the version in the report.
- Without the remote store (a plain `BACKLOG.md`) keep plans as files in the repository.

## Memory link

When the session also has a project memory (MemPalace), link by ID, never by copy:
- `get`: also search the memory for the item ID (and the project's wing) and list the decisions
  that mention it.
- A decision recorded in memory names the item ID it came from (`<project> BL-212`).
- When a `decision` item closes, file its outcome in memory with the ID (housekeeping does this).

## When the store cannot be reached

The tools are missing, or a call fails twice with a connection or "unavailable" error:
- Reads: say in one line that the backlog is unavailable in this session; do not fall back to an
  old `BACKLOG.md`.
- Writes: keep each change with `bk.py queue backlog_<tool> '<the JSON arguments>'` (a git-ignored
  `.backlog-pending.jsonl` in the project) and list it in the final report. In a cloud session
  that file dies with the container, so the report line is the real record.
- Next session that reaches the store: `bk.py where` shows the count; `bk.py pending` lists the
  changes; send them in order, then `bk.py pending --clear`.
