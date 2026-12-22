# claude-skills

By Wugnar.

The agents and skills I use with [Claude Code](https://claude.com/claude-code) across my
projects, packaged as a plugin marketplace.

## One role, many projects

An agent here describes **how a role works**: what it does, which model it runs on and how
it reports. What is specific to a codebase stays in that codebase, in a short facts file
the agent reads first. Changing the way a role works is one edit here, not one per project.

Each agent reads `.claude/facts/<role>.md` in the project (the architect, `architect.md`).

| Agent | Role |
|---|---|
| `wugnar:code-architect` | Plans, delegates and reviews against the architecture |
| `wugnar:senior-dev` | Implements multi-file features |
| `wugnar:developer-sonnet` | Implements a written brief |
| `wugnar:developer-haiku` | Small, fully specified changes |
| `wugnar:librarian` | Answers where things are and why |
| `wugnar:qa-reviewer` | Reviews diffs |
| `wugnar:tester` | Test plans and edge cases |
| `wugnar:grumpy-old-man` | A sceptical, impatient user |
| `wugnar:ui-designer` | Screen layout and components |
| `wugnar:ux-designer` | Feel, input and feedback |
| `wugnar:narrative-designer` | Copy, tone and naming |
| `wugnar:level-designer` | Maps, layout and pacing |
| `wugnar:mechanics-designer` | Mechanics and balance |
| `wugnar:oracle` | Measures balance by simulation |
| `wugnar:artist-2d` | Sprites, icons and 2D art |
| `wugnar:artist-3d` | Models and meshes |
| `wugnar:audio-designer` | Sound and music briefs |
| `wugnar:vfx-artist` | Particles and effects |
| `wugnar:shader-artist` | Shaders and materials |
| `wugnar:render-pipeline-artist` | Rendering setup and budgets |

## Skills

| Skill | What it does |
|---|---|
| [`backlog`](plugins/wugnar/skills/backlog) | A per-project backlog in one markdown file that any agent can read. One script does the file work, so each operation costs one tool call. Ships with its [evals](plugins/wugnar/skills/backlog/evals). |
| [`setup`](plugins/wugnar/skills/setup) | Sets a project up, or checks it: shared memory (MemPalace, local by default or on your own server), a code graph, the project's documents, the backlog and the shared agents. |
| [`housekeeping`](plugins/wugnar/skills/housekeeping) | End of session: commits the work, updates the backlog and the memory (decisions, lessons and a card per document), keeps wiki pages in step when you use one, checks the code graph. |

## Install

```
/plugin marketplace add mtejedorg/claude-skills
/plugin install wugnar@claude-skills
```

Or copy a single skill, with no plugin:

```bash
git clone --depth 1 https://github.com/mtejedorg/claude-skills /tmp/claude-skills
mkdir -p ~/.claude/skills && cp -r /tmp/claude-skills/plugins/wugnar/skills/backlog ~/.claude/skills/
```

## Shared test workflow

[`.github/workflows/tests.yml`](.github/workflows/tests.yml) is a reusable GitHub Actions
workflow: one definition of "run this repository's tests", called from every repository
instead of keeping a separate test workflow in each. It checks the calling repository out,
sets up Python, optionally provides a headless Chrome, then runs an install command and a
test command. It takes no secrets and only reads the calling repository. Because this
repository is public, both public and private repositories can call it.

A repository calls it from one small file, `.github/workflows/tests.yml`. The triggers live in
that caller, and every repository uses the same rule:

- **Push to `main`** (the released build): runs.
- **A pull request merged into `develop`**: runs, through `pull_request` with `types: [closed]`
  and `branches: [develop]`, and an `if:` on every job that skips a pull request closed
  without merging.
- **By hand**: `workflow_dispatch` (Actions > Tests > Run workflow), for example on a branch
  before merging it.
- **Never** on a push to `develop`, nor on every pull request opened or updated.
- A repository without `develop` keeps only the push to `main` and `workflow_dispatch`.

```yaml
name: Tests

on:
  push:
    branches: [main]
  pull_request:            # drop these three lines when the repository has no develop
    types: [closed]
    branches: [develop]
  workflow_dispatch:

jobs:
  tests:
    if: github.event_name != 'pull_request' || github.event.pull_request.merged == true
    uses: mtejedorg/claude-skills/.github/workflows/tests.yml@main
    with:
      install: pip install -r requirements.txt pytest
      test: python -m pytest -q
```

A caller with several jobs repeats the `if:` line on each of them.

| Input | Default | What it does |
|---|---|---|
| `test` | (required) | Shell command that runs the tests; a non-zero exit fails the run |
| `install` | empty | Shell command that installs dependencies; empty skips it |
| `python-version` | `3.12` | Python for `actions/setup-python`; empty skips Python setup |
| `working-directory` | `.` | Where both commands run, relative to the repository root |
| `browser-env` | empty | Name of a variable (e.g. `CHROME_PATH`) set to a headless-Chrome launcher (Chrome with `--no-sandbox`); empty means no browser |
| `runs-on` | `ubuntu-latest` | Runner label |
| `timeout-minutes` | `15` | Job timeout |

The browser option uses the Chrome that GitHub's Ubuntu runners already have; it was
checked by printing an HTML page to PDF and reading the text back with PyMuPDF.

Callers that use `@main` pick up every change to this workflow; pin a commit SHA instead to
freeze it.
