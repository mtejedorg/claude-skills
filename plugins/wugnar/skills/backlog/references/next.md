# /backlog next

`/backlog next [amount] [mode] [filters]` picks the next few items to work on together, puts
every decision they need in front of the user at once, then resolves all of them in one pull
request. It is the attended counterpart of `loop` (which skips items that need a person).

**Arguments** (any order):
- **amount**: a bare number counts items (`next 5`). A number with a time unit is a workload
  budget (`next 5 hours`, `next 5 horas`, `next 90 min`): see "Size". No amount means 3 items.
- **mode** (default `top`): `top` by priority P0 to P4 · `easiest` smallest and clearest first ·
  `longest` largest first · `auto` only items marked `auto` (no decisions are asked).
- **filters**: the usual `list` words (`P1`, `bug`, `comp:web`, a text).

## 1. Pick

1. `list undecided [filters]` (items in `[?]` and open items of type `decision`), then
   `list open [filters]` (`[?]`, `[!]`, `[/]` and `[u]` items are not in `open`). With mode `auto`,
   use `list open auto [filters]` only.
2. Order: decision-bound items first, then the rest. Within each group the mode decides:
   `top` by priority then id; `easiest` / `longest` by estimated size (below), ties by priority.
3. Skip, without touching them, items that need what this session cannot run (local GPU, desktop
   apps, a phone, credentials) and items that wait on a step by a person other than a decision.
4. Take the first N items, or fill the hour budget (stop before the item that would exceed it;
   always take at least one).

## 2. Size

No item has an effort field. For `easiest`, `longest` and an hour budget, one agent
(`model: "sonnet"`) reads the picked pool (at most 25 candidates, top by priority) and returns one
line per item: id, size `S` (under 30 min), `M` (about 1 to 2 h), `L` (half a day or more), and a
few words why. Budget arithmetic uses S=0.5 h, M=1.5 h, L=4 h, and says it is an estimate. Plain
`top` needs no sizing; show sizes only when it was done.

## 3. Show and ask

1. Show the picked items (id, priority, type, title, size if known) and the total.
2. For each item that needs a decision, gather the question and the options found by reading the
   item (`get`), its refs and the code. One decision with two to four options goes on a decision
   card with a recommendation; several decisions go together on one review-site page (see
   `review-site`), with the recommendation per decision. Ask everything in one round.
3. Nothing is changed before the answers. Items whose answer is "not now" go back untouched
   (`decide` with the answer noted if the user said why).

## 4. Resolve and deliver

Deliver like the weekly run (`loop.md`, "Weekly run"): ONE branch `claude/backlog-next-<YYYY-MM-DD>`
from the project's base branch (default branch of the `Backlog:` line), ONE pull request into it,
one commit per item with its id, narrow tests per item and the project's gate once at the end, an
earlier `claude/backlog-next-*` pull request still open is rebased and extended as the weekly run
does. Never merge or close it.

Per item, in the foreground, one at a time: `start <id> "next"`, an agent chosen by the project's
routing with an explicit `model`, a brief with the item line, refs, the user's answer and the
rule "if it needs a decision or person that the answer does not cover, undo your edits and report
`NEEDS PERSON: <what>`". Then as in `loop.md`: done (`done <id> "commit <hash>"`; an item with a
test step ends `[u]`), needs a person (`decide` / `block`, go on), failed (`block`, go on).

## 5. Report

Run `housekeeping` once. Report: the pull request link, items resolved (ids), items held and why,
the `[u]` items to test (`list untested`), the sizes were estimates.
