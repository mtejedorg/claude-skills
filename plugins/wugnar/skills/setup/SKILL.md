---
name: setup
description: Set up a project for the way I work with Claude Code, or check that it is set up correctly - MemPalace, graphify, the project's documents, the backlog, the shared agents, the project facts that shared skills read and the GitHub Action that runs its tests. Use it for "/setup", "set up this project", "is this project configured?", "are the agents well configured?", "why is the old code-architect still being used?", turning on something declined before, or after creating a new project.
argument-hint: "[check | init] [project path]"
---

# setup

Run both checks first. They are read-only. `<skill>` is the folder of this file.

First look at this session's own tools: the script cannot see claude.ai connectors. Pass
`--missing mempalace` when no `mempalace_*` tool is available, and `--missing graphify` when
there is no `graph` tool (both: `--missing mempalace,graphify`).

```bash
python -I "<skill>/scripts/setup_state.py" --root <project> [--missing ...]   # add --init with `init`
python "<skill>/scripts/agents_check.py" <project>            # only if it has .claude/
```

| Mode | Does |
|---|---|
| no argument | Report, ask about what is missing, set up what gets a yes |
| `check` | Report only, change nothing |
| `init` | As no argument, and declined items are asked again |

`setup_state.py` lines: `offer` and `incomplete` are asked, `record` is written down without
asking, `declined` is left alone. `unavailable` is skipped with one line in the report: offer and
set up nothing for it in this session and leave the project's recorded choice as it is.
The first two lines are `backend:` (where memory and graph live: `server`, `local` or `none`, from the user's `Knowledge backend` rule or what the session's tools show) and `kind:` (`code`, `mixed` or `docs`). `leftover` names something a local MemPalace or graphify left behind when the backend is a server: list it in the report and
remove it only after the user agrees. `agents_check.py` lines: `FAIL` means a shared agent or a skill will
not work as intended, `WARN` is worth a look, `INFO` names a skill facts file the project does not
have (offer it only as below).

## Ask

1. Ask once for all missing items together (`AskUserQuestion`, multi-select, one option per
   item), saying what each does. An item left unselected in an answered question is declined.
2. No one to answer (unattended run, question dismissed): record nothing, change nothing.

| Item | What it gives |
|---|---|
| MemPalace | Decisions and lessons kept and searchable in later sessions |
| graphify | A code graph for structure questions (not offered for a repository that is only documents) |
| Docs | Every document of the project found through the memory: a card per document, and the full text of those not in git |
| Backlog | One list of open work that any agent can read (a file, or the remote store) |
| Shared agents | A role defined once; the project only adds a facts file |
| Skill facts | A shared skill (audit architecture or feedback, balance) learns this project's docs, commands and rules |
| Tests CI | The project's tests run on GitHub on every push, through the one shared test workflow (no Action of its own to maintain) |

## Record

In the project's `CLAUDE.md` (create the file or the section if missing; add lines, keep every
other rule). One line per answered item, exactly in this form, because the scripts read it:

```markdown
## Housekeeping
- MemPalace: enabled, wing `name`
- graphify: declined (YYYY-MM-DD)
- Docs: enabled, `docs/`, `README.md`; unversioned `private/`      (or: declined (YYYY-MM-DD))
- Backlog: enabled, `docs/BACKLOG.md`      (or: enabled, remote `name` (default branch `develop`))
- Tests CI: enabled (`.github/workflows/tests.yml`)
- Test command: <command, if the project has one>
- Push: <policy, only if the user states one>
```

An `n/a` item gets no line. When a declined item is turned on, replace its line.

## Set up

Which backend applies is the `backend:` line. A user with a memory server declares `server` in
their global rules; with no declaration and no tools it is `local`, the default for anyone else.
Never re-register a connector that is already there. If a command fails, report it, leave the item
unrecorded and carry on. Never write a server's address or token into a skill, a project file or a
reply.

**MemPalace**

One memory per user, one wing per project:

1. The `mempalace_*` tools are available (MCP server, claude.ai connector or a local install):
   nothing to register. Go to the wing.
2. They are not, backend `server`: unavailable in this session. Say so and how to connect it for
   the next one: a custom connector on claude.ai with the server's URL and its token as the
   `Authorization` header (so nothing is registered locally and the token never enters the chat),
   or in a cloud environment `MEMPALACE_URL` and `MEMPALACE_TOKEN`, the host allowed in its
   network access and a committed `.mcp.json` reading `${MEMPALACE_URL}` and
   `Bearer ${MEMPALACE_TOKEN}`.
3. They are not, backend `local` (nothing declared): suggest the local install and mention, in one
   line, that the user can connect their own MemPalace server instead. After a yes:
   `command -v mempalace`; if missing, show `uv tool install mempalace` (or `pipx install
   mempalace`) and run it only after a yes, since it installs software. Then run `mempalace mcp`
   and register what it prints at user scope (do not hard-code a `python -m` form: with a `uv
   tool` install the bare `python` cannot import the package), and say the tools appear in the
   next session. One palace per user, the default location. No auto-save hooks and no transcript
   mining are offered (the memory stays curated). Steps read from the upstream project's pages,
   not run here: check `mempalace --help` and `git status` after `mempalace init` and show any
   new file. A cloud session of a local user has no palace: unavailable there.

- Record ``- MemPalace: enabled, wing `name` ``.
- Wing: use the one the project's CLAUDE.md names; else reuse the one that already holds this
  project's drawers (`mempalace_list_wings`); otherwise the project name in lower case with
  underscores. Several repositories may share one wing (a project and its tool, organised by
  room): never offer to split it or move drawers out of it.

**graphify**
- `kind: docs`: `n/a`, nothing recorded. `/setup init` can still force it.
- Backend `server`: record `- graphify: enabled`. The server finds the repository on GitHub by
  itself (a private one where its read-only GitHub App is installed) and rebuilds each graph as
  commits are pushed. Query through the `graph` tools with the `project_path` pattern in the
  user's `Knowledge backend` rule; always pass it. The graph lags behind the work: `graph_stats`
  names the commit it was built from, and what changed after it is read from the code. Tools
  that need the sources or `gh` (`get_section`, `list_prs`, `triage_prs`, `get_pr_impact`) do not
  work on the server.
- Backend `local`: suggest `uv tool install graphifyy` (Python 3.11 or newer) and build with
  `/graphify .`, code only (no model cost); add `graphify-out/` to `.gitignore`; record
  `- graphify: enabled`. `graphify install` (a hook that fires before search tools) and
  `graphify hook install` (git hooks) are separate questions, never implied. Without the git
  hooks, housekeeping runs `graphify update .` after a structural change. Not verified: the exact
  `graphify-mcp` arguments; read `graphify-mcp --help`.

**Docs**

Only when MemPalace is enabled. `setup_state.py` offers it with the detected roots, the count and
the git-ignored folders that hold documents.
1. Ask which folders hold the project's documents (the detected ones are the default), and which
   git-ignored folders also hold documents worth keeping (`unversioned`). With a local palace,
   also whether to mine the `unversioned` roots (opt-in; `references/documents.md` of the
   housekeeping skill says how and never for code or documents in git).
2. Record the `- Docs:` line.
3. Offer the backfill, once: a `sonnet` agent drafts the cards from the files, the session files
   them; documents not in git follow the housekeeping skill's per-document steps (scan first,
   one question for size only; personal data is stored without asking). A project with many documents may backfill lazily,
   as documents are touched; housekeeping then names the count each run.
4. `kind: docs` repositories (a project that is only documents): no graph, no test step, only the
   `librarian` facts file; `agents_check.py --kind docs` does not fail on a missing `architect.md`.

**Leftovers** (backend `server` only, and only after a yes, since it deletes): the `graphify-out/`
folder, the graphify block in `.git/hooks/post-commit` and `post-checkout` (delete the file if it
holds nothing else), and a local MemPalace registration.

**Backlog**

Two stores (the backlog skill's `references/remote.md` has the details):
- **File** (default, and the only choice when this session has no `backlog_*` tools):
  `python "<skill>/../backlog/bk.py" init`, then record the path it printed.
- **Remote store**, offered only when `backlog_*` tools are available: ask which one, saying the
  remote store keeps every project's backlog by branch with no commits. On a yes:
  1. `backlog_projects`: reuse the project if it is there; otherwise the project name in lower
     case with underscores, and the default branch (the one the work merges into).
  2. An existing `BACKLOG.md`: `backlog_import` dry run, show the counts, `apply` only after a yes.
     Then replace the file with a two-line note that the backlog is in the remote store (git
     keeps the old file). No file: `backlog_init`.
  3. Record ``- Backlog: enabled, remote `<project>` (default branch `<branch>`)`` and add
     `.backlog-pending.jsonl` to `.gitignore`. Remove any CLAUDE.md rules about merging or
     stamping the backlog file, after the user agrees.

**Shared agents**
1. **Facts files.** Each shared role reads `.claude/facts/<role>.md`; the architect's is
   `architect.md` and is the only required one. Write what is missing from the project's
   CLAUDE.md, its agents and its docs (`assets/architect.template.md` for the architect).
   Facts only: paths, rules, commands, numbers. How a role works belongs to the shared agent.
2. **Shadowing agent.** A project agent with a shared agent's name wins over it. First move
   anything project-specific it still holds into the facts file, show what would be dropped,
   and delete it only after the user agrees.
3. **Routing.** Update the project's routing table so it names the shared agent.
4. **Cloud.** The cloud only sees committed files. If `.claude/` is ignored, say so and ask
   before un-ignoring: in a public repository that publishes the facts file.

**Skill facts**

Some shared skills keep the method and read what is particular to a project from
`.claude/facts/<skill>.md` (for a part of a skill, `<skill>-<part>.md`), made from the skill's
`assets/facts.template.md`. `agents_check.py` lists each one as `INFO` when it is missing and
`FAIL` when a section of the template is missing from it.

1. Offer a missing one only in `init`, when the user asks for that skill here, or when the project
   already holds what it would describe (rules docs with IDs, a capture driver, a balance tool).
   Do not ask about every skill on every run.
2. Fill it from the project's CLAUDE.md, docs, tools and memory; ask the user for what none of
   them says. Keep every section of the template; write `none` where one does not apply yet.
   Facts only: paths, commands, rule IDs, numbers, names. How the skill works stays in the skill.
3. If the skill's `assets/` also has other templates (the architecture audit's
   `checks.template.json`), copy them into `.claude/facts/<skill>/` and fill them the same way.
   For the architecture checks, run the skill's script once and save the first baseline only
   after the user has seen the counts.
4. Anything the project kept in its own copy of the skill moves into the facts file, the copy is
   deleted after the user agrees, and the project's CLAUDE.md names the shared skill.
5. A `FAIL` on an existing file: add the missing section, from the project's sources or with
   `none`, and say what you added.

**Tests CI**

One reusable workflow, `mtejedorg/claude-skills/.github/workflows/tests.yml`, runs every
project's tests; a project only keeps a short caller. `claude-skills` is public (any repository,
public or private, can call it) and this session may not be able to read it; that is expected.
Its README section "Shared test workflow" lists the inputs: `test` (required), `install`,
`python-version` (default `3.12`, empty skips Python), `working-directory`, `browser-env` (name
of a variable set to a headless-Chrome launcher, e.g. `EDGE_PATH`), `runs-on`, `timeout-minutes`.

1. **Find the real tests** (test folders, `pytest.ini`/`pyproject.toml`, `package.json` scripts,
   a test runner script, the README) and run them locally if possible: count passed, failed,
   skipped and why. `n/a` from the script, or no tests found: say so and set up nothing; never
   invent a test command or write tests to have one. Tests that need something a GitHub runner
   lacks (a private file, a licence, a local path, a paid model) stay out; say which.
2. **Propose** `install`, `test` and any other input, with what runs and what is skipped on
   GitHub, and wait for a yes before writing.
3. **Write** `.github/workflows/tests.yml`; leave every other workflow (e.g. `pages.yml`) alone
   and put nothing personal in it. The triggers are always these (the owner's rule): push to
   `main`; a pull request **merged** into `develop` (`pull_request` closed, plus the `if:` on
   every job so a close without merge runs nothing); `workflow_dispatch` by hand. Never a push
   to `develop` or every opened or updated pull request. Without a `develop` branch, drop the
   `pull_request` block and keep the push to `main` and `workflow_dispatch`:

   ```yaml
   name: Tests

   on:
     push:
       branches: [main]
     pull_request:            # only when the repository has a develop branch
       types: [closed]
       branches: [develop]
     workflow_dispatch:

   jobs:
     tests:
       if: github.event_name != 'pull_request' || github.event.pull_request.merged == true
       uses: mtejedorg/claude-skills/.github/workflows/tests.yml@main
       with:
         install: <agreed command>
         test: <agreed command>
   ```

   A caller with several jobs repeats the `if:` on each. Before merging, the caller can be
   checked from its branch with Actions > Tests > Run workflow only once it exists on the
   default branch (GitHub's rule for `workflow_dispatch`); otherwise the first run comes with
   the merge. Do not add other triggers to test it earlier.
4. Deliver it as the project's branch rules say, then read the first run's log and report the
   result and the counts. Record ``- Tests CI: enabled (`.github/workflows/tests.yml`)``.

## Finish

Run the checks again and report the result. Never commit or push unless asked.
