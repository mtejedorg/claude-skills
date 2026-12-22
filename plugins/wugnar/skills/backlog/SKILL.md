---
name: backlog
description: "Per-project backlog that any agent can read: one line per item, kept either in a plain-markdown file (BACKLOG.md) or in a remote store shared by every project and split by branch. Add, list, get, close and re-prioritise items, with an optional testing step (done-but-untested, tested, failed testing). Use whenever the user says backlog, 'add to the backlog', 'file a ticket/bug/idea/todo for later', 'what's open', 'what's next', 'close/finish item 12', 'what still needs testing', 'mark 12 tested', '12 failed testing', 'show the backlog as a page/site/dashboard', 'work through the backlog', 'resolve open items until none are left', 'which items need no supervision', or wants to park a follow-up instead of doing it now. Trigger: /backlog"
argument-hint: "[add <title> [--test ...] | list [P1|bug|text|done|untested|wip|tested] | get <id> | start <id> | done <id> [note] | tested <id> <evidence> | fail <id> <bug> | block <id> <why> | decide <id> <question> | resume <id> | set <id> ... | components [add|rename|remove] | view | loop [N] [filters] | weekly | next [N] [top|easiest|longest|auto] [filters] | classify [filters] | init]"
model: haiku
allowed-tools: Bash(python *bk.py *), Artifact
---

# /backlog

A backlog is one line per item, in one of two stores. **Find out which first:** run `bk.py where`, or read the `Backlog:` line of the project's CLAUDE.md.

**Where the backlog lives.** In a file, `BACKLOG.md`: a helper script does all file work, so each operation is **one Bash call** — do not read or edit `BACKLOG.md` yourself, and never dump the whole file into context. Or in a remote store (a server shared by every project, split by branch), recorded in its CLAUDE.md as ``- Backlog: enabled, remote `<project>` (default branch `<branch>`)``. When unsure, run `bk.py where` first: it prints `file ...` or `remote project=... current_branch=...` and any changes still waiting for the store. For `remote`, read `references/remote.md` and use the `backlog_*` tools it names instead of the commands below; nothing else in this file changes (same states, lines, priorities and rules). The file commands refuse to run in a remote project.

Run: `python ${CLAUDE_SKILL_DIR}/bk.py <command>` from the project directory. It finds the project root, creates `BACKLOG.md` on the first `add`, picks the next ID, and prints the resulting line.

| User wants | Command |
|---|---|
| Add an item | `add "Title" ["one-line detail"] -p P2 -t task -r "path:line" [--test "how to verify"]` |
| What's open | `list` (everything not closed — open, in progress, needs decision, blocked, awaiting test — P0 first, max 30 lines, plus counts) |
| What's next / top items | `list -n 5` |
| Filter | `list P2`, `list bug`, `list P1 bug`, `list <text>`; `list done` for closed |
| What needs testing (the pending batch) | `list untested` |
| In progress / verified / held | `list wip`, `list tested`, `list blocked`, `list undecided` |
| One item | `get 12` (or `get BL-012`); also prints `Status:` and `Testing:` for items with a test step |
| Start work (optional) | `start 12 ["branch/note"]` |
| Close / mark implemented | `done 12 "commit abc1234"` — closes a plain item; an item with a test step goes to **done, awaiting test** instead |
| Verified | `tested 12 "what was run and the result"` (closes it; only from awaiting test) |
| Testing found a bug | `fail 12 "the bug found"` (back to in progress; works from awaiting test or closed). `reopen 12 "bug"` does the same |
| Reopen a plain item | `reopen 12` |
| Waits for a decision / is blocked | `decide 12 "the question"` (`[?]`), `block 12 "what it waits for"` (`[!]`, reason required); `resume 12 ["note"]` takes either back to open; `start` also works from both |
| Add in another id series | `add "T" -s MED` (a file or project may hold several series, e.g. `DD-` and `MED-`; a bare number like `12` means the largest series, other series need the full id `MED-012`) |
| Components (optional, per project) | `components` lists this backlog's own components with counts; `components add cli "command line"` registers one (or changes its description); `components rename cli shell` (its items follow); `components remove cli` (only when no item uses it). A project without any works as before |
| Tie items to components | `add "T" -c cli,web` (only names from the list; otherwise leave it out = unassigned, never invent one); `set 12 -c cli,web` replaces, `set 12 -c="+web -cli"` adds/removes (the `=` is needed when the value starts with `-`), `set 12 -c ""` unassigns; `list comp:web` (several `comp:` words match any, `comp:none` = unassigned) |
| Change | `set 12 -p P1`, `set 12 -t bug`, `set 12 --text "new title - detail"`, `set 12 --test "steps"` (adds/changes the test step; `--test ""` removes it) |
| Show it as a page (`/backlog view`) | `view`, then publish with the session's artifact tool (`Artifact` on the PC; in a cloud session the artifact publishing tools, whose names carry a connector prefix) using the `file_path`, `root`, `description` and `icon` it prints. Republish with the same `file_path` to keep one URL. Reply with the link and its counts line. The page has "Awaiting test" and "In progress" sections with each item's test step and history. |
| Mark an item that needs nobody watching | `add "T" --auto`, `set 12 --auto` (`--no-auto` clears it); `list auto` lists only those. Mark it when it can be resolved with no decision, no credentials and no step on someone's machine or device. Unmarked means not known yet |
| Only plain open items (no held, in progress or awaiting test) | `list open` |
| Work through it on its own (`/backlog loop [N] [filters]`) | Read `references/loop.md` and follow it: takes the next open item that needs no person (`auto` ones first, the rest judged from their text), has an agent resolve it, closes it (or leaves it awaiting test when it has a test step), until none are left or N |
| Unattended weekly run (`/backlog weekly`, what a scheduled task invokes) | Read `references/loop.md`, section "Weekly run": the loop with no limit, delivered as one branch and one pull request that is never merged, then one report |
| Pick the next few items together (`/backlog next [N] [top\|easiest\|longest\|auto] [filters]`) | Read `references/next.md` and follow it: decision-bound items first, shows all their decisions at once, then resolves them all in one pull request. A bare number counts items; `5 hours` is a workload budget |
| Find the items that need nobody (`/backlog classify [filters]`) | Read `references/loop.md`, section "Classify": proposes which open unmarked items are `auto` and marks them only after the user approves the list |
| Attach or read a plan document (remote store only) | `backlog_plan`; read `references/remote.md`, section "Plans" |
| Which store, current branch | `where` |
| Set up explicitly | `init` (also adds a one-line pointer to AGENTS.md/CLAUDE.md so other agents find it) |

## Filling in an `add`

- **Priority** `-p`: P0 crash/data loss · P1 significant pain · P2 normal improvement (default) · P3 nice-to-have · P4 someday (the lowest).
- **Type** `-t`: `bug` `feature` `task` `idea` `decision` `debt` `perf` `docs` (default `task`).
- **Title**: short and specific. **Detail**: one line on what is wrong, using only what the user or the conversation actually said — don't invent acceptance criteria. **Refs**: file paths with line numbers, so the next agent can jump straight in.
- **Test** `--test`: only when the item needs verification after it is implemented (see below). Without it the item keeps the simple open → closed flow.
- Take these from what the user said or from the conversation ("add the bug we just found"). Don't ask clarifying questions for a missing priority or type — use the defaults; the user can `set` it later.
- Add several items in ONE Bash call, chained with `&&`. Never run adds as parallel calls: they race for the same ID.

## Testing lifecycle

The checkbox holds the state, so it is greppable; history stamps accumulate in order and `[test: ...]` is always the last field:

| State | Checkbox | Example |
|---|---|---|
| open | `[ ]` | `- [ ] BL-013 P2 task \| Title [+2026-11-07] [test: pytest tests/test_x.py -q -> 4 passed]` |
| in progress | `[/]` | `- [/] BL-013 ... [+2026-11-07] [wip 2026-11-07] [test: ...]` |
| done, awaiting test | `[u]` | `- [u] BL-013 ... [done 2026-11-07 commit abc1] [test: ...]` |
| failed testing → in progress | `[/]` | `- [/] BL-013 ... [done 2026-11-07 commit abc1] [failed 2026-11-08 crashes on empty dir] [test: ...]` |
| tested (closed, verified) | `[x]` | `- [x] BL-013 ... [done 2026-11-08 commit def2] [tested 2026-11-08 4 passed] [test: ...]` |

Plain items (no test step) stay `[ ]` → `[x] ... [done ...]` exactly as before. Any unfinished item can also be held: `[?]` needs decision (`[needs-decision DATE question]`) or `[!]` blocked (`[blocked DATE reason]`), and `resume` adds `[resumed DATE note]`. Grep unfinished work with `grep "^- \[[ /u?!]\]" BACKLOG.md` (older file headers say `\[ \]`, which misses the other states — prefer `list`). The `list` footer adds `in progress | untested | closed (tested)` counts once any item uses the lifecycle.

### Writing testing instructions

The `--test` text must let someone with **no conversation context** verify the item:
- **Concrete commands**, copy-pasteable (`python -m pytest tests/test_export.py -q -k unicode`), or exact UI steps (page, button, input).
- **Expected result** after an arrow: `-> 3 passed`, `-> file appears in out.csv`, `-> no error dialog`.
- **Environment / data**: which fixture, temp dir or test data to use. Test data only — never a real workspace, real library, real database or real log.
- One line, short. If it needs more, point to a file (`see docs/TESTPLAN.md#export`).

## Recommended usage (default workflow — cuts the number of full test sessions)

1. Solve each issue independently (one item = one concern).
2. Test it independently and narrowly (targeted tests only; no full suite or smoke run per item).
3. Mark it done-untested (`done N "commit"` on an item with a `--test` step; add one with `set N --test "..."` if missing) with concrete steps as above. An item that needs verification must not be closed without them.
4. Batch verification: when a full test session or smoke run happens, handle ALL done-untested items in that one session. First `list untested` (the pending batch), run each item's Testing steps, then `tested N "evidence"` (closed) or `fail N "bug found"` (back to in progress).
5. Nothing is "done and tested" until step 4 happened; report such items as "done, pending testing".

## Rules

- Never delete lines. Closing flips `[ ]` to `[x]` (via `[u]` for items with a test step), which keeps IDs unique and leaves an audit trail. `tested` always needs evidence and `fail` always needs the bug found.
- If the script says the existing backlog file is in another format, do the operation by hand in that file's own format and never reformat or convert it: Grep for the highest ID (`-o` with the ID pattern), Read only the last ticket and the nearest matching heading, then append a new ticket of the same shape (new ID, matching epic/section, or a new section if none fits). For closing or re-prioritising, Edit just that ticket's status/priority line. Don't read the whole file.
- **Testing in a foreign-format file** (hand-edited): use the same lifecycle in that file's own style. Add a `Testing:` field (styled like its other fields, e.g. `**Testing:** <steps -> expected>`) and use these Status values: `Open` → `In progress` → `Done - untested` (implemented, awaiting verification) → `Closed` (verified; append the evidence, e.g. `Closed (tested 2026-11-08: 4 passed)`). A failed test sets Status back to `In progress` and adds a dated note of the bug found (e.g. `**Test failed 2026-11-08:** crashes on empty dir`). Find the pending batch with Grep for `Done - untested`.
- Answer with the script's output (a line or two). Skip long explanations; the point of this skill is that it is cheap — that holds for the testing commands too.
