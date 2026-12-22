# /backlog loop and /backlog classify

`/backlog loop [N] [filters]` works through the backlog on its own: it takes the next open item
that an agent can finish with nobody watching, resolves it, records the result and takes the
next, until no such item is left or N items were handled. `/backlog classify [filters]` finds
those items ahead of time and marks them `auto`, after the user approves the list. Filters
narrow the pool with the usual `list` words (`P1`, `bug`, `comp:web`, a text).

**The auto mark.** An item is `auto` when it can be resolved with no decision by the user, no
credentials or account sign-in, no step on someone's machine or a device, no purchase and no
manual test by a person. The mark is positive only: an unmarked item is "not known yet", never
"needs a person". `list auto` shows the marked ones; `add --auto`, `set --auto`, `set --no-auto`
(remote: `auto` on `backlog_add` / `backlog_set`) set it.

## Loop

This session only keeps the books. Each item is solved by an agent, so the session's context
stays small and the skill's small model is enough.

### Before the first item

1. `bk.py where`: file or remote store, current branch, pending changes (send pending changes
   first, as `references/remote.md` says).
2. `git status`: the tree must be clean, or every change in it must belong to someone else and
   be left alone. Never stash, reset or check out over another session's work.
3. Read the project's CLAUDE.md for its routing (which agent solves which kind of item, with
   which model), how it delivers (direct push or pull request, which branch) and its
   validation gate.

### Picking the next item

1. `list open auto [filters]` (remote: `backlog_list(project, "open auto ...")`): marked items,
   highest priority first. Take the first.
2. When none is left, `list open [filters]` and judge the unmarked items from their text, highest
   priority first. Take the first one that passes all of these; skip the rest **without touching
   them** (no mark, no state change):
   - Not of type `decision`.
   - Nothing in its text says it needs a person (see "The auto mark"), including an earlier
     loop's `[blocked ...]` or `[needs-decision ...]` note in its history.
   - It needs nothing this session cannot run. In a cloud session, items that need tools that
     exist only on the user's machine (local GPU, desktop apps, a phone) are skipped.

   `open` already leaves out `[?]` needs decision, `[!]` blocked, `[/]` in progress (it may be
   another session's) and `[u]` awaiting test.
3. `start <id> "loop"` (remote: `backlog_update(project, id, "start", "loop")`). This claims the
   item, so a second loop running in parallel skips it. An unmarked item that was picked by
   judgement also gets `set <id> --auto` at this point. If the item lives on another branch
   (`[branch <name>]`), work on that branch.

### Resolving it

Hand the item to one agent, in the foreground, one item at a time, chosen by the project's
routing table, with an explicit `model`. Without a routing table: `developer-sonnet` for a
small, clear change, `senior-dev` for multi-file work. The brief carries the item line (from
`get`), its refs, the branch, the project's validation gate and this rule: **if the work turns
out to need a decision or a person, stop, undo your own edits and report `NEEDS PERSON: <what
exactly>` instead of guessing.**

The agent's report decides what happens:
- **Done.** Commit on the item's branch with a message that names the item id, and deliver as
  the project says (a small change pushed directly, a larger one as a pull request). Never merge
  and never force-push (the weekly run's own branch excepted, see "Weekly run"). Then `done <id> "commit <hash>"`: a plain item closes (`[x]`); an item
  with a test step goes to `[u]` done, awaiting test, and the user closes it with `tested` in a
  test batch.
- **Needs a person.** Make sure the tree holds none of the agent's edits for this item (only its
  own files; never anyone else's). Then `set <id> --no-auto` and hold it with what was found:
  `decide <id> "<the question, with the options found>"` for a choice, `block <id> "<the exact
  step a person must do>"` for anything else. Go on with the next item; never stop the loop for
  this.
- **Failed** (the gate fails and one retry did not fix it). Undo the item's own edits,
  `block <id> "loop: <what failed>"` and go on.

### Stopping

Stop when no eligible item is left, after N items, or when something outside a single item
breaks (the store cannot be reached twice in a row, the tree holds changes that are not this
loop's, the validation gate fails before any change). Then:

1. Run `housekeeping` once for the whole loop (not after each item).
2. Report in a few lines: items resolved (closed or `[u]`, with commits or pull requests), items
   held with their reason, and anything not verified. The `[u]` items are the user's next test
   batch: `list untested`.

## Weekly run

`/backlog weekly` is the entry point for a scheduled task: the whole loop, unattended, with a
fixed way of delivering. Nobody answers questions, so anything unclear leaves the item untouched
and goes in the report. Run the loop above with no N and no filters, with these changes
(the owner, 22 Dec 2026), which override the project's usual delivery:

- **One branch, one pull request.** Work on `claude/backlog-loop-<YYYY-MM-DD>`, created from the
  project's base branch (the `default branch` of its `Backlog:` line: `develop` where the repo has one next to `main`, else `main`), and open ONE pull request
  into the base branch. Never push to the base branch. Never merge or close the pull request: the
  user tests and approves it, and the branch is deleted on approval.
- **One commit per item**, with the item id in the message.
- **An earlier loop pull request still open** (`claude/backlog-loop-*`): rebase its branch onto
  the base branch, push that branch only with `--force-with-lease`, and add the new commits to it
  (no new pull request). If the rebase conflicts, abort it, leave that pull request as it is, and
  open a new branch and pull request. This is the only force-push the loop may make.
- **Tests:** the narrowest tests that cover each item as it is done, and the project's full gate
  once at the end.
- **Test-step items** end `[u]` done, awaiting test, never closed.
- Never merge another session's pull request.

At the end, after the housekeeping run, one report: items resolved (ids) with the pull request
link, items held and why, anything doubtful or not verified. If the project has an open item for
the first real run of the loop, record the result there.

## Classify

1. `list open [filters]` (remote: `backlog_list(project, "open ...", limit=200)`; page with
   priority or type filters if the project has more). Leave out items already marked `[auto]`.
2. Judge each item from its text against "The auto mark". This needs judgement: in a session on
   the skill's small model, hand the list to one agent with `model: "sonnet"` and ask for one
   line per item: id, `auto` or `not`, and a reason of a few words for each `auto`. When in
   doubt, `not`.
3. Show the user the proposed `auto` items (id, title, reason) and ask for approval: the
   session's question control with "mark all", "let me pick" and "mark none", or a review-site
   page when the list is long. Nothing is marked before the answer.
4. Mark the approved ones with `set <id> --auto` (remote: `backlog_set(project, id, auto=true)`),
   chained in one Bash call in file mode. Report the count and `list open auto`.
