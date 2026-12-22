---
name: housekeeping
description: "End-of-session knowledge sync: commit any uncommitted changes, bring the backlog up to date, update MemPalace with decisions, lessons and document cards from this session, keep the wiki's reading views in step, and find (and fix when proved) stale lines in the project's CLAUDE.md and facts files. Setting a project up is the setup skill. Trigger: /housekeeping or /hk"
argument-hint: "[brief description of what this session did]"
---

# /housekeeping — End-of-Session Sync

Run this at the end of any coding session (or whenever the user says "commit and update memory"). It commits the session's work, and files what was decided in MemPalace.

**When the agent runs it by itself:** without waiting to be asked, at a natural milestone: the final commit of a piece of work, a merge, a release or tag, a finished audit or decision round, or when the big work of the session is done. It skips the run, and says so, when the session made no decision, lesson or document that is not in git. No hooks and no automatic capture of transcripts: this skill is the only filing path. Never push (the exceptions are below).

**Project overrides:** if the project's CLAUDE.md has a "Housekeeping" section (test command, MemPalace wing/rooms), follow it wherever it differs from the generic steps below. Project-specific details live there, not in this skill.

**Who does what.** The session that did the work decides: which files are its own, how they group into commits, the commit messages, what is worth a drawer, and which CLAUDE.md lines are stale. The line-by-line read of Step 4 goes to a `haiku` agent with a digest of the run (Step 4 says how), and the mechanical git work in Step 1 goes to a `haiku` agent (`developer-haiku`, or any agent with `model: "haiku"`) when it is more than two or three commands; MemPalace and the report stay in the session, because only it knows what was decided. Routine work needs no larger model.

**claude.ai projects** (a coordinator plus threads, a shared project memory): the run covers the whole project, not one conversation. Read "claude.ai projects: a coordinator and its threads" at the end before Step 0; it changes where the decisions come from, where the last-run mark lives and what still needs approval.

---

## Step 0 — State of the project

`<skill>` is the folder of this file. Pass `--missing` as the setup skill says: `mempalace`
when this session has no `mempalace_*` tools, `graphify` when it has no `graph` tool.

```bash
python -I "<skill>/scripts/run_needed.py" --root .
python -I "<skill>/../setup/scripts/setup_state.py" --root . [--missing ...]
```

The first line of the second command, `backend:`, says whether memory and graph are `server`, `local` or `none` (the user's `Knowledge backend` rule, or what the session's tools show). Steps 2 and 3 follow it.

1. Housekeeping sets nothing up. If the second command prints `offer`, `incomplete` or `record` lines, name them in the report and point to `/setup`.
2. `RUN not-needed` and this session has no unfiled decision, lesson or document that is not in git: say so and stop.
3. A `declined` or `unavailable` item has its step below skipped (Backlog: 1b; MemPalace: 2), with one line in the report for `unavailable`. Committing always runs.

Order of a run: 0 state, 1 work commits, 1b backlog, 1c documents and the wiki, 2 MemPalace (2g documents), 3 graph, 4 stale lines in CLAUDE.md, 5 housekeeping commit.

---

## Step 1 — Commit the session's work

```bash
git status --short
git diff --stat
```

1. **Sort the changes into "mine" and "not mine".** Other sessions may be working in the same tree. A file this session did not edit belongs to someone else: leave it alone and name it in the report. Never `git add -A`, `git add .`, stash, reset or check out over files.
2. Group this session's files into logical commits (one concern per commit) and write each conventional-commit message (`feat/fix/perf/refactor/test/docs/chore/design`).
3. Run the project's test command (see its CLAUDE.md) and confirm the expected pass count. Skip it, and say so, when the session changed no code.
4. Commit each group by explicit path (`git add -- <paths>`, then `git commit`). With more than one group or more than a handful of files, hand this to a `haiku` agent with the groups, the paths and the messages written out; it reports the hashes and `git status --short` afterwards. Check that report against `git log --oneline -5` before repeating it to the user.
5. Never commit `.env`, credentials, or large binaries. Never push (see the multi-repo section for the one exception).

If nothing of this session's is uncommitted, say so and move on.

---

## Step 1b — Bring the backlog up to date (always)

Every housekeeping run includes the backlog, without being asked, and does three checks:

- **Cross-check:** `python -I "<skill>/scripts/backlog_check.py" --root .` (`--file <path>` when the backlog is elsewhere). Look at each item it lists and decide; never close one from the hit alone. It only sees commits that cite an ID.
- **Session review:** every bug or pending point found in this session has an item. Include minor notes from reviews, audits and merges that exist only in a report or chat (they should already be filed, rules/core.md); file any that are not.
- **Report line, always:** closed, filed, pending test, doubtful, even when all are zero.
 Find it (the project's CLAUDE.md names it; otherwise `BACKLOG.md` or `docs/BACKLOG.md`). Use the `backlog` skill's rules, including its handling of hand-written formats: never reformat the file or read it whole.

1. Close or update the items this session worked on, with evidence (commit, test result). Work not yet verified stays "done, awaiting test" with its testing steps.
2. File the follow-ups, bugs and gaps this session found and did not fix.
3. Report the pending-test batch count.
4. The backlog change goes in the housekeeping commit (Step 5). If another session has uncommitted edits in the file, do not touch it and say so.

**Remote store** (CLAUDE.md says ``Backlog: enabled, remote `<project>` ``; see the backlog skill's `references/remote.md`): the same three checks and steps 1 to 3, through the `backlog_*` tools, and nothing to commit (step 4 does not apply). In addition:
- Cross-check: `backlog_export` to a temp file, then `backlog_check.py --root . --file <that file>`.
- A merge this session made or saw (including a fast-forward): `backlog_merge(project, <merged branch>, <target>)`, and say how many items moved.
- Changes queued while the store was down (`bk.py where` shows a count): send them, then `bk.py pending --clear`.
- A `decision` item closed this session: file its outcome in MemPalace (Step 2) with the item ID.
- Store unreachable: queue the changes (`bk.py queue`) and put one line in the report.

No backlog in the project: `/setup` creates one; housekeeping never does.

---

## Step 1c — Documents and the wiki

Only when this session has `vault_*` tools; otherwise skip it, with the line `wiki: no vault tools` only if the user's rules declare a wiki (`Wiki:` line of the knowledge backend). Cards of Step 2 name the final wiki paths, so this runs first.

1. **Placement.** Each document this session created is where the global document rules put it (git for what code follows, the wiki for what the user reads, nowhere for real data). A misplaced one is reported, not moved.
2. **Refresh reading views.** For each repository document changed since the mark, `vault_search` its path in `wiki/<project>/`. A page that starts with `Source: <repo>/<path> @ <hash>` is rewritten from the repository copy (`vault_read` right before `vault_write`; new `updated` and hash).
3. **The session's own pages** exist, follow the layout and name their sources; fix them.
4. **Results without a home.** A research, comparison, guide or summary the user asked for in this session that exists only in chat or scratch files and that the document rules send to the wiki: write it. Search first and update an existing page instead of doubling it. At most two new pages per run; further ones are listed as candidates, not written. Never a reading view of a repository document the user did not ask for, never `raw/`, never a secret or real personal data.
5. **Echo.** Each page written or refreshed gets or updates its document card (Step 2g).

Report line: `wiki: R refreshed, W written (each path), C candidates not written`.

---

## Step 2 — Update MemPalace

MemPalace answers "why" and "what was decided" in a later session. It is only useful while it stays small and curated, so this step is as much about what not to file.

### 2a. Find the wing, never invent one

Use the wing and rooms the project's CLAUDE.md names. If it names none, call `mempalace_list_wings` and use the wing that already holds this project's drawers, not a new one. A second name (`MyGame` next to `my_game`) splits the project's memory in two. A memory server stores names in lower case with underscores, and its filters also match the hyphenated spelling, so `my-game` in a CLAUDE.md and `my_game` in the listing are one wing. If no wing exists yet, create one in that form and propose adding its name to the project's CLAUDE.md.

If the MemPalace tools are not available in this session, or the memory server does not answer, say so, list the drawers you would have filed, and stop this step. Use the backend the user's rules declare; with no tools and no declaration, the local default is a setup matter (`/setup`), not something to improvise here. Never write them to a file as a substitute and never report them as filed. Never write the server's address or token into a drawer, a file or the report.

### 2b. Decide what earns a drawer

File, one drawer each (documents have their own step, 2g):
- A decision and its reason, especially one the user made or confirmed (quote their words).
- A lesson: a bug or a wrong turn, its root cause, the fix, and how to recognise it next time.
- A rule that was added, changed or retired, with a pointer to the file that now states it.
- A pointer to something hard to find again (a tool path, a dashboard, an external page).

Do not file:
- Copies of file content, code, tables or config in the project's wing. Store the reason and the path; the file is the truth and a copy goes stale. The one exception is the full text of a document that is not in git (2g), which has a wing of its own.
- What `git log`, the state doc or the backlog already record: commit lists, status summaries, "what I did today".
- Anything containing a key, token, password or personal data. If the session handled one, the drawer says where it lives, never its value.
- Guesses. A drawer states what was decided or observed; mark your own interpretation as yours.

A session with no decision and no lesson files nothing. Say so; that is a correct outcome.

**Never mine code, a whole repository, build output or transcripts into the memory.** It files a copy of every file (1,500 drawers in one project), and search then returns file fragments in place of decisions. On a memory server never mine at all; the opt-in for a local palace is in `references/documents.md`.

### 2c. Update before you add

For each candidate, run `mempalace_search` with its key words in the project's wing (or `mempalace_check_duplicate` with the draft text):
- A drawer already covers the topic and is still right → file nothing.
- A drawer covers it but the decision changed → `mempalace_update_drawer` on that drawer: put the new decision first and keep one line saying what it replaced and when. Do not leave two drawers that disagree.
- Nothing covers it → `mempalace_add_drawer`.

Format:
```
[LOCKED YYYY-MM-DD] <short title>

<what was decided or learned, why, what to watch out for>
<file paths + commit hashes>
```

Room by content, using the project's room names (typical set): `decisions` for choices and rulings, `lessons` for bugs and wrong turns, `technical` for how a tool or system behaves, `architecture` for structure, `diary` for the session entry below. Quote an ID (a rule, a ruling, a ticket) only if you read it in this session; a wrong ID in a drawer is worse than none.

### 2d. Keep the knowledge graph facts in step

Only if the project uses the MemPalace knowledge graph (`mempalace_kg_query` on the project's name) and the session changed a fact it holds: `mempalace_kg_invalidate` the old fact with today's date, then `mempalace_kg_add` the new one, object under 128 characters. Never add the new fact beside the old one.

### 2e. One diary entry, only for a long session

When the session covered several topics, add one `mempalace_diary_write` entry (3 to 6 lines, wing = the project's wing): what the session was about and the ids of the drawers filed. The diary is the thread between sessions; it never repeats the drawers' content.

### 2g. Documents (only with a `- Docs:` line in the project's CLAUDE.md)

`python -I "<skill>/scripts/doc_check.py" --root .`, then again with `--have` after listing the drawers of room `docs` (and of wing `docs_source`, room = the project's wing, when the line names unversioned roots). Formats and steps: `references/documents.md`.
- A document in git: one card (abstract plus path) in room `docs`. Added: file it. Changed: rewrite the card only if what it says no longer holds. Renamed: update the path. Deleted: delete the card.
- A document that is not in git (ignored, outside the repository, handed over in this session): the card, plus its full text in wing `docs_source`, so the words are also in the memory. Run `--scan` first: secret-like content is never filed; more than 60,000 characters is filed only after the user says yes (one question for all such documents). Personal data is filed without asking, unless the project's CLAUDE.md says otherwise. A changed one is updated in place, never deleted first. An original that is gone keeps its drawers; mark the card.
- This is a search copy, not a backup of the file. Never set `source_file` on these drawers.
- Report, always: `docs: V versioned (A added, U updated, D deleted, M still without a card)` and `docs, not in git: K known, F filed, C re-filed, G original gone, S not stored (path and reason)`. Many documents without cards is a setup gap: name the count and point to `/setup`.

### 2f. Check that it can be found

Run one `mempalace_search` using the words a future session would use ("why <thing>"), not the drawer's title. The new or updated drawer should be in the first results. If it is not, the wording is wrong: rewrite the first lines with the words someone would search for. Report each drawer by id and room; never say something was filed without the id the tool returned.

Optional check: `python "<skill>/scripts/pointer_check.py" --wing <wing> --repo <root>` lists drawers whose paths or hashes no longer resolve. Most hits are files outside the repo: read it as a list to look at, never auto-edit. Always pass `wing=<project wing>` on every MemPalace search.

---

## Step 3 — The graph

With a `server` graph backend there is nothing to do: the server rebuilds from pushed commits. With a `local` one, run `graphify update .` when the commits since the mark added, moved or deleted code files.

---

## Step 4 — Stale lines in the project's instructions (always)

Sessions act on what CLAUDE.md says. A line that was true when written ("no backup yet", "no graph
for GDScript", "waiting for the human test", a moved script path) misleads every later session
until someone notices. Every run checks for them, without being asked.

**What is checked:** `CLAUDE.md`, `.claude/CLAUDE.md`, `CLAUDE.local.md` and `.claude/facts/**`
of every repository the run covers; in a claude.ai project also the project memory index and the
notes the run read. Read each repository at its pushed tip (`git fetch`, then the default branch
or `origin/<branch>`), never a local checkout that is behind.

1. **Read every line with the run's context (the main pass, on haiku).** A `haiku` agent reads
   each CLAUDE.md and every facts file whole, line by line, and asks of each line "is this still
   true, given this context?". This catches what no pattern can: a line with no status word that
   a decision of this run contradicts, a workflow described the old way, a fact true only on one
   branch. Its brief carries the context digest, built from what the run already wrote, nothing
   new to draft:
   - the drawers filed or updated in Step 2 (id and full text),
   - the backlog items closed, changed or filed in Step 1b (ID and line),
   - `git log --oneline <last mark>..` of each repository covered, and the global rules files
     changed in that range,
   - the file paths to read (pushed tip), and the report format: `file:line | the line | why it
     may be stale | which digest entry or source says so`. It edits nothing.
   A run that filed nothing still sends the backlog and git parts. The agent only flags: the
   session checks every flagged line itself (step 3) before anything changes, because the digest
   loses nuance the session still has.
2. **Candidates (mechanical safety net):** `python -I "<skill>/scripts/stale_check.py" --root .`
   (`--file` for a handover or state doc the CLAUDE.md names as current). It catches drift from
   other sessions that this one knows nothing about. It lists lines with a status word
   ("not yet", "pending", "until", "unverified", "latest", "for now"...), backlog IDs, backticked
   paths that do not exist, hashes that do not resolve, and status lines older than a path they
   name. Hits are only candidates; "until" in a rule ("false until accessed") is not stale.
3. **Check each suspect line (from 1 or 2) against the source that owns the fact,** not against memory:

   | The line claims | Check it with |
   |---|---|
   | An item is open, pending, blocked, deferred, waiting on a test (or cites an ID) | `backlog_get` / the backlog file: closed or changed means stale |
   | Something is (not) installed, available, set up, backed up, supported | The repository that sets it up (its README, setup scripts, commits since the line), MemPalace decisions |
   | A path, script, skill, tool or connector name | The files; the tool list of this session |
   | A tag, version, count, latest build or commit | `git describe`, `git log`, the test run |
   | A workflow rule (branches, PRs, filing, models, who approves) | The global rules (`rules/*.md`) and the MemPalace decision they point to |
   | A dated handover or state note presented as current | Its date against `git log` since |

4. **Reverse check:** every decision, rule or closed item this run filed, updated or saw (Step 1b,
   Step 2, the threads) is grepped for in the instructions above (key words, its ID). A line that
   says the opposite is stale even if the script missed it.
5. **Restated global rules:** a project line that repeats a global rule and now differs from it is
   replaced by a pointer to the global rule (or the project's deliberate override is made
   explicit: "Overrides the global rule X because ...").

**Fix or report** (decided 16 Dec 2026). A line is **proved stale** when a source that owns the
fact contradicts it in a way anyone can check: the backlog shows the cited item closed or in
another state; the repository that sets the thing up documents it (README, setup script, commit);
git shows the named path moved or deleted; a global rule or a later MemPalace decision says
otherwise. A suspicion from the haiku pass or the script, with no such source, is not proof.
- **Proved, in a repository of this project:** fixed in the housekeeping commit (Step 5), without
  asking: the stale claim is replaced by the current fact plus its pointer (ID, commit, file), or
  by the pointer alone when the fact is volatile (global rule: no status in CLAUDE.md). The
  report lists it as before / after / proof.
- **Not proved, or the fix would change what a rule means:** not edited; reported with what was
  checked.
- **In another project's repository** (attached here but owned by another project): never
  edited. File a P3 `task` in that project's backlog store with the file:line, the line and the
  proof, and list it in the report; that project's sessions fix it.
- A rule the session introduced that belongs in CLAUDE.md is still proposed to the user, never
  written unilaterally.

Report line, always: files read by the haiku pass, lines it flagged, script candidates checked, lines fixed (file:line, old claim, evidence), lines
reported, "none found" when zero.

---

## Step 5 — Housekeeping commit and mark

Last, once the steps above finished. A failed run keeps the old mark.

1. Take `git rev-parse --short HEAD` (after the work commits) and set `- Last housekeeping: <hash> (YYYY-MM-DD)` in the CLAUDE.md `## Housekeeping` section, replacing the old line. Where the root CLAUDE.md is not the project's own (`claude-private`, whose root file is the global one), the section goes in `.claude/CLAUDE.md`; the scripts read both.
2. Put everything housekeeping itself changed (CLAUDE.md and facts fixes from Step 4, backlog) in **one** commit, by explicit path, with a subject starting `chore(housekeeping):`. That prefix is how the next run ignores it; never use it for work.
3. A file that also holds another session's uncommitted edits is left out; say so.

Not a git repository: no mark and no commit; say so.

---

## Report

End with a short report in this order: setup gaps, if any (point to `/setup`); commits (hash and subject, or "nothing to commit"); files left alone because they are not this session's; tests run or skipped; backlog (closed, filed, pending test, doubtful); stale lines (fixed, reported, or none); MemPalace (drawer ids filed or updated, facts changed, or "nothing worth filing"); anything that failed.

---

## Automatic trigger conditions

This skill should also be invoked when the user says any of:
- "commit everything"
- "commit and update memory"
- "end of session"
- "wrap up"
- "save everything"
- "sync knowledge"

---

## The shared setup is always pushed

Cloud sessions only see what is on GitHub. When the run committed anything in the `claude-private`
repository (`~/.claude` on the PC), this is the exception to "never push": read the diff against
`origin/main`, run `python publish/publish.py --check` (a push to `main` also publishes the public
repository), and only then `git pull --rebase` and `git push`. A failed check or a conflict stops
the push; say so in the report. The same applies to nothing else.

## Multi-repo projects and pushing (suggestion)

This skill only **commits**; it never pushes. That is fine for a one-repo project, but in a project that spans several repos work quietly piles up unpushed in the ones nobody was standing in.

When the project's CLAUDE.md or CLAUDE.local.md has a **Housekeeping** section that lists several repos, do this instead of the single-repo flow:

1. Run Step 1 in **every** listed repo, not just the current folder. Start with `git fetch` and report `behind/ahead` for each.
2. Run each repo's own checks (tests, privacy or secrets scan, identity check) as that section lists them.
3. Push the repos whose checks pass, if the section says to push, after the housekeeping commit (Step 5). A failed check blocks only that repo.
4. End with one line per repo showing `ahead/behind` after the push.

If there is no such section, do not push: report `ahead/behind` per repo and ask once. To set it up, add a table to the project's CLAUDE.md (repo, path, visibility, checks, push policy); a private-data repo belongs in the untracked CLAUDE.local.md, not in a public CLAUDE.md. Never force-push or rewrite history as part of housekeeping.

---

## claude.ai projects: a coordinator and its threads

A claude.ai project has one coordinator (the project's ambient session, which talks to the user in
the project chat) and many threads (one per piece of work, each in its own container). Both share a
project memory folder; each thread may attach the project's repositories. There are two kinds of
run: a **thread's own run** (scoped to that thread) and a **project run** (every thread since the
last run, asked for by the user or started by the coordinator as a safety net). The steps above
still apply, with these changes.

**When it runs.**
- **A thread runs its own housekeeping as its last step**, before it resolves itself (or tells the
  user its work is done), with its full context: its own decisions and lessons, its commits and
  PRs, its backlog changes, Step 4 on the repositories it touched. A thread started to do
  housekeeping does not run it again on itself.
- **The coordinator is the safety net.** On every wake about a thread's final report or a closed
  thread, it calls `list_threads` and checks that each thread resolved since its last check has a
  record in the housekeeping note (below). For any that lacks one, it starts a housekeeping thread
  scoped to those threads in that same turn.
- A project run happens whenever the user asks. On the PC (Claude Code local), a session runs it
  when one of its sub-threads is archived. Anywhere, the agent also runs it at a natural
  milestone (the milestones in the opening).

**Where the decisions are** (a thread's own run reads its own conversation first, then only the
memory documents it touched).
1. The project memory first: list it with previews and read every document that touches the period.
   It holds the threads' working notes (status, what waits on whom, the user's choices).
2. Then every thread: `list_threads` with `since` = the last run, then `read_thread` on each (resolved
   ones too). A decision is what the **user** wrote, or the option the user picked on a decision
   card. An agent's summary, a coordinator's note or a relay is the agent's reading, not the
   decision: quote the user's words, and say where the reading and the words differ.
3. Then the pull requests the threads opened, in every attached repository (merged, open, closed),
   for pointers (PR number, merge commit).
If the thread tools are missing, rely on the project memory plus git and PR history, and say so.

**Step 1 in a project.** Each thread has its own container, so the coordinator's tree holds no other
session's uncommitted work, and often no repository at all. Do not look for "mine" files there:
check each attached repository (`git fetch`, ahead/behind, open PRs from the project's threads) and
report open PRs by number. Never merge or close another thread's PR from housekeeping.

**Step 4 in a project.** Run it in every attached repository at its pushed tip (a coordinator with
no repository hands it to its housekeeping thread). Repositories of this project are fixed by the
project's push policy; a repository attached here but owned by another project gets a backlog item
in that project's store instead of an edit. Stale lines in the project memory are corrected in
place (it is working state), keeping the date of the original note.

**The last-run mark and the records.** The coordinator may have no repository, and a repository
can belong to several projects, so the mark lives in the project memory, not in a CLAUDE.md: the
memory's housekeeping note holds `Last housekeeping: <UTC time>` and one record per run, naming
each thread it covered by title and what it filed (drawer ids, commits, backlog changes, or
"nothing to file"). Every run writes its record, even when it filed nothing, because the
coordinator's safety net looks for it. A project run starts from the mark. Skip Step 5 when the
run changed no repository.

**Backlog.** A project may span several repositories, each with its own backlog (file or remote
store). Run Step 1b for each. Items on branches of other projects' threads are theirs: leave them.

**Filing needs no approval.** Housekeeping is automatic, whether the coordinator started it or
the user asked: file the drawers directly, without posting them for a yes first, and list them in
the final report (room, title, drawer id). Deleting drawers, filing outside a housekeeping run,
closing backlog items and merging the project's own work also need no approval (user, 19 Dec):
do them and report; when something looks doubtful (an unusual delete, a merge with failing checks, a contradicting drawer), flag it to the user in the report when that is the more correct thing to do. Never merge or close another thread's PR from housekeeping.

**Project memory vs MemPalace.** The project memory is working state for this project's sessions;
MemPalace is the durable "why" for any future session. Promote a decision or lesson to a drawer
when a later session in another project or on the PC would need it; keep status, waiting-on lines
and page links in the project memory. After filing, you may add the drawer ids to the memory
document as a pointer. Never delete project memory as part of housekeeping.

**Limits worth knowing.** A thread can message its own coordinator and the other threads of the
same project, never a session in another project (it answers "not found"), and the coordinator
itself may have no send tool. So a decision that affects another project's repository is filed in
that project's wing only if the user made it here, and the follow-up goes into that project's
backlog (the remote store is reachable from any project), never into a message nobody will read.
Connector tools may carry a prefix (`mcp__<connector>__…`); after a connector's tools change, a new
session is needed, and often a reconnect in claude.ai.
