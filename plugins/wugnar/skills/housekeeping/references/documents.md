# Documents in the memory: formats and steps

Read by housekeeping Step 2g. The rule itself (what a drawer may be) is in the user's global
`knowledge` rules; this file holds the formats and the per-document steps.

## What counts as a document

A tracked or untracked `.md`, `.txt`, `.rst`, `.adoc`, `.pdf` or `.docx` file under the roots
on the project's `- Docs:` line. Never a document: `CLAUDE.md`, `.claude/**`, `SKILL.md` and
agent files, `BACKLOG.md`, `MANIFEST.md`, `CHANGELOG`, `LICENSE`, generated files, build output.
An untracked file that git does not ignore is waiting for a commit (Step 1) and is filed after it
lands.

The `- Docs:` line, written by `/setup`:

```markdown
- Docs: enabled, `docs/`, `README.md`; unversioned `private/`, `notes/`
```

Roots before the semicolon hold documents in git. `unversioned` roots are the only places scanned
for git-ignored documents. A project with none leaves that part out. A file the user hands over
needs no root: the session that received it files it. A local palace may add `unversioned mined`.

## The card (room `docs` of the project's wing)

One per document; a folder of many small files of one kind gets one card whose path ends in `/`.
The first line is fixed and at most 180 characters, so a listing shows it:

```
[DOC YYYY-MM-DD] <path | wiki/<project>/<type>/<Name>.md | handed/<YYYY-MM-DD>-<file name>> - <title>
Kind: spec | plan | research | guide | reference | record. Status: current | draft | superseded by <path> | original gone (YYYY-MM-DD).
Says: 3 to 6 lines in the words someone would search for: scope, main conclusions, what it decides.
Reading view: <wiki path>                         (only if one exists)
Pointer: <path> @ <short commit hash>             (in git)
Full text: wing docs_source, room <wing>, <N> part(s), sha256 <first 16 hex of the file>, drawers <id>[, <id>...]   (not in git, stored)
Not stored: <secret-like content | personal data, no yes | over the size limit, no yes | no text layer>   (not in git, not stored)
```

A card never holds values that change, personal data or a secret.

How to write cards (measured in a trial on a repository of mostly documents):
- Read the document before writing its card. A card drafted from a file or folder name alone
  must say `Says: inferred from names, not read` on that line.
- No filler lines shared by every card. A folder of many similar items (one per application, per
  report, per run) gets one card for the folder, or one per state folder, listing what is in it,
  not one card per item.
- Keep a card short, about 600 characters: the server stores a drawer in chunks of about 1,000
  characters, and a long card is found by pieces.
- In a wing shared by several repositories (a project container and its tools), the wing the
  project's CLAUDE.md names is used as it is: setup never offers to split it. The cards go in
  room `docs`, and the full text in `docs_source` with the same room name as the wing.
- Searching for a decision: pass `room=decisions` (or `lessons`) as well as the wing, because a
  broad query ("what was decided about X", a generic topic) can return cards ahead of decisions
  when many cards exist.

## The full text (wing `docs_source`, room = the project's wing)

Only for a document that is not in git. One drawer per part:

```
[SRC YYYY-MM-DD] <wing>:<same path as the card> sha256:<first 16 hex of the file> part <n>/<N>
<the text of that part, exactly as in the file>
```

- A part is up to 12,000 characters, split at the heading or blank line nearest under that
  (`doc_check.py --parts <text file>` prints the plan). The server splits long drawers for search
  and returns them whole on read, so no smaller hand chunks.
- Above 60,000 characters, or with personal data, ask the user once for the run, listing the
  documents. A no leaves a card with `Not stored: ...`.
- PDF and DOCX: extract the text with the session's own reader and file that; the hash is of the
  original file's bytes. No text layer (a scan): card only.
- Use the default `added_by`, so a census never counts these drawers as mined copies.
- **Never set `source_file`** on a card or a full-text drawer: `mempalace_sync` prunes drawers
  whose source is ignored or missing, which is exactly the state of these documents. Never run
  `mempalace_sync` with `apply` over `docs_source`.
- Search that wing only on purpose: `mempalace_search(query, wing="docs_source", room="<wing>")`.
  Decision searches always pass the project's wing and never see it.

## Per document

In git: added, file a card; changed, read the card and rewrite it only if its `Says` no longer
holds; renamed, update the path; deleted, delete the card.

Not in git:
1. `doc_check.py --scan <path>`. Secret-like: not filed, card with `Not stored: secret-like
   content`, say so in the report. Personal hints: the document goes on the run's one question.
2. Over 60,000 characters: the same question.
3. New: `--parts`, one `mempalace_add_drawer(wing="docs_source", room=<wing>)` per part, then the
   card with the returned ids. A text with a date or timestamp in it can make the personal-data
   scan print a false phone hint: judge it before asking the user. For the first document of its kind in a project, read one part back.
4. Changed (`changed-text` from `--have`): `mempalace_update_drawer` on each part; add or delete
   parts if the count changed; update hash and ids in the card. Never delete first.
5. Gone (`gone`): the card says `original gone`; the drawers stay. Housekeeping never deletes
   full-text drawers on its own.

This is a search copy, not a backup: the original stays where it is. Tell the user so once when
a project first turns documents on.

## Comparing with what the memory holds

List the cards (`mempalace_list_drawers(wing, room="docs")`) and the parts
(`mempalace_list_drawers(wing="docs_source", room=<wing>)`); write one line per drawer to a temp
file, `card<TAB><path>` or `src<TAB><path><TAB><sha16><TAB><n>/<N>`, and run
`doc_check.py --root . --have <file>`. It prints `missing-card`, `orphan-card`, `missing-text`,
`changed-text`, `gone` and `incomplete-text`, or one `ok:` summary line when nothing differs.

## Local palaces: optional mining

With a `local` memory backend, `mempalace mine` is an option the user picks in `/setup`, only for
the `unversioned` roots into wing `docs_source` (exact bytes, no typing), never for code, the
repository root or documents in git. Run `mempalace mine --help` for the current flags and a
`--dry-run` first. On a memory server, never mine.
