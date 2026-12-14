---
name: housekeeping
description: "End-of-session knowledge sync: commit any uncommitted changes, bring the backlog up to date, update MemPalace with decisions made this session, check the graphify graph. Setting a project up is the setup skill. Trigger: /housekeeping or /hk"
argument-hint: "[brief description of what this session did]"
---

# /housekeeping — End-of-Session Sync

Run this at the end of any coding session (or whenever the user says "commit and update memory"). It commits the session's work, files what was decided in MemPalace, and says whether the graphify graph needs an update.

**Project overrides:** if the project's CLAUDE.md has a "Housekeeping" section (test command, MemPalace wing/rooms, what counts as structural, graph stats), follow it wherever it differs from the generic steps below. Project-specific details live there, not in this skill.

**Who does what.** The session that did the work decides: which files are its own, how they group into commits, the commit messages, what is worth a drawer. The mechanical git work in Step 1 goes to a `haiku` agent (`developer-haiku`, or any agent with `model: "haiku"`) when it is more than two or three commands; MemPalace and the report stay in the session, because only it knows what was decided. Routine work needs no larger model.

---

## Step 0 — State of the project

`<skill>` is the folder of this file. Pass `--missing` as the setup skill says: `mempalace`
when this session has no `mempalace_*` tools, `graphify` when it has no `graph` tool and
`python -m graphify` does not run.

```bash
python -I "<skill>/scripts/run_needed.py" --root .
python -I "<skill>/../setup/scripts/setup_state.py" --root . [--missing ...]
```

1. Housekeeping sets nothing up. If the second command prints `offer`, `incomplete` or `record` lines, name them in the report and point to `/setup`.
2. `RUN not-needed` and this session has no unfiled decision or lesson: say so and stop.
3. A `declined` or `unavailable` item has its step below skipped (Backlog: 1b; MemPalace: 2; graphify: 3), with one line in the report for `unavailable`. Committing always runs.

Order of a run: 0 state, 1 work commits, 1b backlog, 2 MemPalace, 3 graph, 4 CLAUDE.md, 5 housekeeping commit.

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
- **Session review:** every bug or pending point found in this session has an item.
- **Report line, always:** closed, filed, pending test, doubtful, even when all are zero.
 Find it (the project's CLAUDE.md names it; otherwise `BACKLOG.md` or `docs/BACKLOG.md`). Use the `backlog` skill's rules, including its handling of hand-written formats: never reformat the file or read it whole.

1. Close or update the items this session worked on, with evidence (commit, test result). Work not yet verified stays "done, awaiting test" with its testing steps.
2. File the follow-ups, bugs and gaps this session found and did not fix.
3. Report the pending-test batch count.
4. The backlog change goes in the housekeeping commit (Step 5). If another session has uncommitted edits in the file, do not touch it and say so.

No backlog in the project: `/setup` creates one; housekeeping never does.

---

## Step 2 — Update MemPalace

MemPalace answers "why" and "what was decided" in a later session. It is only useful while it stays small and curated, so this step is as much about what not to file.

### 2a. Find the wing, never invent one

Use the wing and rooms the project's CLAUDE.md names. If it names none, call `mempalace_list_wings` and use the wing that already holds this project's drawers, not a new one. A second name (`MyGame` next to `my_game`) splits the project's memory in two. A memory server stores names in lower case with underscores, and its filters also match the hyphenated spelling, so `my-game` in a CLAUDE.md and `my_game` in the listing are one wing. If no wing exists yet, create one in that form and propose adding its name to the project's CLAUDE.md.

If the MemPalace tools are not available in this session, or the memory server does not answer, say so, list the drawers you would have filed, and stop this step. Never fall back to a local palace when the memory lives on a server: it would split the memory. Do not write them to a file as a substitute and do not report them as filed. Never write the server's address or token into a drawer, a file or the report.

### 2b. Decide what earns a drawer

File, one drawer each:
- A decision and its reason, especially one the user made or confirmed (quote their words).
- A lesson: a bug or a wrong turn, its root cause, the fix, and how to recognise it next time.
- A rule that was added, changed or retired, with a pointer to the file that now states it.
- A pointer to something hard to find again (a tool path, a dashboard, an external page).

Do not file:
- Copies of file content, code, tables or config. Store the reason and the path; the file is the truth and a copy goes stale.
- What `git log`, the state doc or the backlog already record: commit lists, status summaries, "what I did today".
- Anything containing a key, token, password or personal data. If the session handled one, the drawer says where it lives, never its value.
- Guesses. A drawer states what was decided or observed; mark your own interpretation as yours.

A session with no decision and no lesson files nothing. Say so; that is a correct outcome.

**Never run `mempalace mine` on a repository** unless the project's CLAUDE.md asks for it. It files a copy of every file (1,500 drawers in one project), and search then returns file fragments in place of decisions.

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

If the project uses the MemPalace knowledge graph (check with `mempalace_kg_query` on the project's name) and the session changed a fact it holds (a current tag, a number, an owner, a model, a device):
- `mempalace_kg_invalidate` the old fact with today's date, then `mempalace_kg_add` the new one. Never add the new fact beside the old one.
- Keep the object short (under 128 characters, or the call is refused).

Skip this when the project has no facts in the graph.

### 2e. One diary entry, only for a long session

When the session covered several topics, add one `mempalace_diary_write` entry (3 to 6 lines, wing = the project's wing): what the session was about and the ids of the drawers filed. The diary is the thread between sessions; it never repeats the drawers' content.

### 2e2. The agent runs this skill itself; no automatic capture (2026-11-20)

No MemPalace Claude Code hooks and no automatic capture of transcripts. **This skill is the only filing path, and the agent decides when to run it** without waiting to be asked: at the final commit of a piece of work, after a merge, at a release or tag, after an audit or decision round, or when the big work of the session is done. Skip it, and say so, when the session made no decision or lesson. Never push.
- Always pass `wing=<project wing>` on every MemPalace search.
- A drawer holds a rationale plus a pointer (path, commit hash), never structure, state or values: files, git and the graph answer those.
- Optional check: `python "<skill>/scripts/pointer_check.py" --wing <wing> --repo <root>` (plain `python`; it reads the memory server when one is configured) lists drawers whose paths or hashes no longer resolve; most hits are files outside the repo, so read it as a list to look at, never auto-edit.

### 2f. Check that it can be found

Run one `mempalace_search` using the words a future session would use ("why <thing>"), not the drawer's title. The new or updated drawer should be in the first results. If it is not, the wording is wrong: rewrite the first lines with the words someone would search for. Report each drawer by id and room; never say something was filed without the id the tool returned.

---

## Step 3 — Say whether the graph needs an update

Run the check; it is read-only and decides for you:

```bash
python -I "<skill>/scripts/graph_state.py" --root .
```

Act on its `VERDICT` line:

| Verdict | What to do |
|---|---|
| `no-graph` | Nothing. Do not suggest building one unless the project's CLAUDE.md routes questions to a graph. |
| `not-covered` | Nothing. graphify has no extractor for this project's language (GDScript, scenes), so code changes never warrant an update. |
| `leftover` | Do not flag an update. Tell the user in one line that the graph describes files that no longer exist and needs a rebuild or deletion; that is their decision. |
| `fresh` | Nothing: edits inside existing files do not change the graph's shape. |
| `stale` | Run `python -m graphify update .` now, in the background (code only, no LLM, no tokens; about two minutes on a large project), then re-run the check and report the new verdict. Then run `python -m graphify hook status`: if the git hooks are not installed, say so and offer `python -m graphify hook install` (they update the graph after every commit and checkout, detached). If they are installed and the graph was still stale, say that the hook missed it. |
| `unknown-build` | Flag an update only if this session added, deleted or moved source files or build files. |

The project's CLAUDE.md may widen what counts as structural (a new scripts folder, an assembly definition); apply that on top of the verdict.

With a graph server (the `graph` connector) skip this step: the server rebuilds from what is
pushed, the same for a PC and a cloud session.

Rules that hold whatever the verdict:
- **Two different updates.** `python -m graphify update .` re-reads code files only and uses no LLM: run it freely. The `/graphify . --update` skill also re-reads docs and images with an LLM and costs tokens: only flag that one (when docs the graph covers changed a lot), never run it or a full rebuild unasked.
- `graphify` may not be on the shell PATH; `python -m graphify` always works. If the update reports fewer nodes and refuses to write, do not add `--force` unless this session deleted code.
- The verdict counts committed changes. Files the script lists as untracked are not in any update yet: mention them only if they are this session's.
- `graphify-out/` is usually git-ignored. If it is tracked and shows as modified, it is not this session's file unless this session ran graphify: leave it out of the commits.
- If the session answered a question from the graph while it was stale, say so in the report.
- A stale graph is still fine for the broad shape. It under-counts references even when fresh, so "every user of X" is always a search.

---

## Step 4 — Optionally: update CLAUDE.md handoff

If the session introduced something that should be in CLAUDE.md (new rule, new god node, new architecture constraint), propose the addition to the user. Don't write it unilaterally.

---

## Step 5 — Housekeeping commit and mark

Last, once the steps above finished. A failed run keeps the old mark.

1. Take `git rev-parse --short HEAD` (after the work commits) and set `- Last housekeeping: <hash> (YYYY-MM-DD)` in the CLAUDE.md `## Housekeeping` section, replacing the old line.
2. Put everything housekeeping itself changed (CLAUDE.md, backlog) in **one** commit, by explicit path, with a subject starting `chore(housekeeping):`. That prefix is how the next run ignores it; never use it for work.
3. A file that also holds another session's uncommitted edits is left out; say so.

Not a git repository: no mark and no commit; say so.

---

## Report

End with a short report in this order: setup gaps, if any (point to `/setup`); commits (hash and subject, or "nothing to commit"); files left alone because they are not this session's; tests run or skipped; backlog (closed, filed, pending test, doubtful); MemPalace (drawer ids filed or updated, facts changed, or "nothing worth filing"); the graph verdict in one line; anything that failed.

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

## Multi-repo projects and pushing (suggestion)

This skill only **commits**; it never pushes. That is fine for a one-repo project, but in a project that spans several repos work quietly piles up unpushed in the ones nobody was standing in.

When the project's CLAUDE.md or CLAUDE.local.md has a **Housekeeping** section that lists several repos, do this instead of the single-repo flow:

1. Run Step 1 in **every** listed repo, not just the current folder. Start with `git fetch` and report `behind/ahead` for each.
2. Run each repo's own checks (tests, privacy or secrets scan, identity check) as that section lists them.
3. Push the repos whose checks pass, if the section says to push, after the housekeeping commit (Step 5). A failed check blocks only that repo.
4. End with one line per repo showing `ahead/behind` after the push.

If there is no such section, do not push: report `ahead/behind` per repo and ask once. To set it up, add a table to the project's CLAUDE.md (repo, path, visibility, checks, push policy); a private-data repo belongs in the untracked CLAUDE.local.md, not in a public CLAUDE.md. Never force-push or rewrite history as part of housekeeping.
