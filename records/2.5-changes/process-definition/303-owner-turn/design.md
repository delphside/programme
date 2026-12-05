# 303 What waits on the owner, and which thread to ask

The design of
[delphside/programme#303](https://github.com/delphside/programme/issues/303)
*Show what waits on the owner and which thread to ask*, whose requirements R1
to R6 are in its body. It changes the board flow of
[#176](https://github.com/delphside/programme/issues/176) *MAIN PROJECT:
Project Board flow*, whose standing rules are in
[1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep)
and [1.6](../../../../docs/1.6-github-project-board.md). Work package B moves
what this file decides into those two documents.

## What is wrong today

The owner's check of #176's R14 on 2026-12-04 and 2026-12-05 found three
faults:

| Fault | Cause | Seen on |
| --- | --- | --- |
| The *Owner's turn* view lists the issue, not what waits on him | nothing on the issue says it in one line; the ask sits in a box or a comment | delphside/programme#183 *#176 WP C Del 3 of 3: daily trigger and cloud hooks in force*, whose ask was on #181 *#176 WP A Del 1 of 3: Turn and Claimed by fields and the owner's view* |
| A thread-set `Owner` does not clear after he answers | `flow.owner_approval_pending` keeps it while the latest comment is not his, and he answers in the chat | delphside/tile-lite-elite#607 *#224 WP A Del 1 of 2: instance principal and alarms*; delphside/infrastructure#19 *Upgrade Tile Lite Elite hosts' Compose and sqlite* |
| Nothing says which thread to ask | `Claimed by` exists, but no open issue carried it (0 of 108, read from the board on 2026-12-05) | every issue |

## The model

```mermaid
flowchart LR
    box["owner box, due"] --> sweep
    dec["decision, asked of him"] --> sweep
    pr["pull request awaiting his review,<br/>on the issue it names"] --> sweep
    rec["owner recurrence, due"] --> sweep
    com["comment marked for him,<br/>no reply yet (fallback)"] --> sweep
    sweep[["daily sweep,<br/>or one item at once"]] --> turn["Turn = Owner"]
    sweep --> wait["Waiting on = what"]
    sweep --> claim["Claimed by = role, or role and thread"]
    turn --> view(["Owner's turn view"])
    wait --> view
    claim --> view
```

**Every owner wait has a source the tools can read**, and the sweep derives
`Turn` and `Waiting on` from the sources alone (R2). The sources are those
`turn.waiting_on_owner` reads today, less the thread-set `Owner`, plus the
comment fallback:

| Source | Due when | `Waiting on` says | Clears when |
| --- | --- | --- | --- |
| a decision asked of him | `Decision State` is one of his (`DECISION_TURNS`) | the decision's title | its state moves to Claude's |
| a pull request awaiting his review | `PR State` is `Awaiting review`; shown on each issue its `Refs` names, since a pull request takes no issue field | `review PR #N` | the review is given |
| an unticked **owner** box | `turn.due_boxes` says so, with [F1](#f1-a-box-behind-an-unticked-box)'s order | the box's text | the box is ticked |
| an owner recurrence | its date has come (`turn.due_recurrences`) | the recurrence's text | its next date is written |
| a comment marked for him, the fallback (R4) | its first line starts `**For the owner:**`, and no comment of his follows it | the rest of that line | he comments after it |

A `User testing` item with Preview boxes unticked is the owner-box row: those
boxes are labelled **owner**.

**Recording his answer is the thread's move, as the rules already ask.** He
answers in the chat; the thread ticks the box or moves the decision, then
refreshes that item ([T2](#t2-when-turn-clears)). A comment answered on GitHub
needs no thread (R4).

**`Turn` = `Owner` whenever one of his sources is due**, whatever role holds
the phase ([F2](#f2-owner-wins-the-turn)). Otherwise `Turn` is derived as
today: the holder's, or `Hold` with a valid reason. The sweep rewrites any
`Owner` with no due source (R6).

**`Waiting on`** is a text issue field that the sweep writes and clears. With
several sources due it shows the first in the table's order, then
`(+N more)` ([F3](#f3-several-waits)).

**Moving over** (R6): before WP B merges, Claude runs the sweep's dry run,
lists every `Owner` it would rewrite, and makes each ask that still stands a
box or a decision on its issue (TT1).

## Claims

The standing rules on claims are in
[1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep).
This adds who writes `Claimed by`, and when (R5):

| Who | When | Writes |
| --- | --- | --- |
| the sweep | an item has no claim, or its holding role changes | the holding role alone |
| the demand manager's thread | it starts a thread for the item | the role, then the new thread's link |
| a thread | it picks the item up | the role, then its own link |
| the thread | its part ends: the item leaves the role's states or closes, or the thread is resolved | the role alone again |

A thread's link is its project thread's address
(`https://claude.ai/code/project/<project>?thread=<thread>`), which the owner
can open. `flow.parse_claim` accepts any link today; the pull-request claim
reader matches only `session_` links, and WP B widens it.

## The view

The *Owner's turn* view ([1.6](../../../../docs/1.6-github-project-board.md))
gains two columns, `Waiting on` and `Claimed by`.

## Questions for the owner

In the programme's order: document structure, functional, technical, then
delivery. Claude puts each to the owner on a card, the recommended option
first.

### D1 Document structure

1. This file, in the project's own folder, holding the design and the test
   approach. Recommended: one small file, reviewed alone.
2. Amending #176's design and test design: one place, but it reopens a
   closed design.
3. #176's three files again (design, options, test design): fuller, more to
   review.

### F1 A box behind an unticked box

1. A box is due only once every earlier box in its section is ticked.
   Recommended: infrastructure#19's upgrade box would have waited until the
   local session recorded the hosts' waiting packages, the box before it.
2. Every box in a due section is due at once, as today: simpler, but it asks
   him for steps that cannot start yet.

### F2 Owner wins the turn

1. While any of his sources is due, `Turn` is `Owner`, even where a thread
   holds the phase; the thread still sees the item on its own list.
   Recommended: the view then shows everything that waits on him.
2. `Turn` stays the holder's, and his part shows only in `board-actions.py`:
   the view stays incomplete.

### F3 Several waits

1. `Waiting on` shows the first due source, then `(+N more)`. Recommended:
   one line fits the column.
2. It lists every source: complete, but cut off in the column.

### F4 The comment fallback's marker

1. A comment whose first line starts `**For the owner:**`. Recommended: a
   fixed marker is the one content check R4 needs.
2. Any comment that mentions him: no marker to remember, but every note that
   names him becomes an ask.

### T1 Where the sources are read

1. `turn.waiting_on_owner` returns every due source, and the sweep,
   `board-actions.py` and the session-start list all read it. Recommended:
   one reading of what waits on him.
2. The sweep gets its own reader: two readings that can disagree.

### T2 When Turn clears

1. `board-flow.py --item owner/repo#N` judges and writes one item at once, so
   a thread that records his answer clears it within the hour. Recommended.
2. The next daily sweep clears it: nothing new, but the view is wrong until
   the next morning.

### P1 Deliveries

1. Two work packages. Recommended:

   | Package | Route | Delivers | Who | Waits on |
   | --- | --- | --- | --- | --- |
   | WP A | `Other` | the `Waiting on` field and the view's two columns, in the GitHub UI | owner | — |
   | WP B | `Docs and Programme Tooling` | the sweep, `turn.py` and the claim reader; [1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep) and [1.6](../../../../docs/1.6-github-project-board.md); the claim duty of the demand manager's and every thread; each application's pin move | Claude | WP A |

2. One package, both routes: against the rule that a work package has one
   route.

## Non-functional design

- **Capacity**: one more field write per changed item per sweep, and one per
  `--item` run. The sweep's reads and writes stay within the token's hourly
  REST limit, which `gh api rate_limit` reported as 15,000 for the session's
  token on 2026-12-05.
- **Failure**: a write that fails leaves the old value, which the next sweep
  rewrites; the sweep's exit 2 reports it, as today.
- **Limits and timeouts**: `Waiting on` is cut to 120 characters with `…`, so
  one line fits the view's column. The number is an estimate of the column at
  its default width, confirmed in UA1.
- **Secrets and access**: none, because the sweep already holds the token that
  writes `Turn`.

## Test approach

The tests derive from R1 to R6, [The model](#the-model) and
[Claims](#claims). Programme tooling has no environment between CI and `main`
([1.9 *What tests the tooling*](../../../../docs/1.9-testing-standards.md#what-tests-the-tooling)):
CI tests run in `scripts/board/tests/`, and technical tests (TT) run once
against the live board before the merge. The headings below keep the names the
tooling reads.

### Functional user tests — Preview

- [ ] **owner** — UA1, the user acceptance test: open the *Owner's turn* view
  and, for each row, say what waits on you and which thread to ask, without
  opening the issue, and with `Waiting on` readable in one line (R1, R5)

### Technical tests — Rehearsal

- [ ] **Claude** — CI: each source in the table makes `Turn` = `Owner` and
  writes its `Waiting on`, and only while due (R2)
- [ ] **Claude** — CI: ticking the box, moving the decision, giving the
  review, writing the recurrence's next date and his comment after a marked
  one each clear both fields (R3, R4)
- [ ] **Claude** — CI: an `Owner` with no due source is rewritten (R6)
- [ ] **Claude** — CI: two due sources show the first and `(+1 more)`; a long
  text is cut at 120 characters (F3, limits)
- [ ] **Claude** — CI: the sweep writes the role alone on an unclaimed item,
  and keeps a thread's link (R5)
- [ ] **Claude** — TT1: a dry run on the live board before the merge lists
  every `Owner` it would set or rewrite; Claude checks each by hand and
  re-makes each standing ask as a box or a decision (R2, R6)
- [ ] **Claude** — TT2: `--item` on one test issue sets and clears both
  fields within a minute (T2)

## Post-deployment checks against requirements

After a week of daily sweeps:

| Requirement | How the check is done | Who |
| --- | --- | --- |
| R1 | every row of the view says what waits, in one line | owner |
| R2 | every `Owner` in the sweep's ledger has a due source | Claude |
| R3 | each answer recorded that week cleared within the hour | Claude |
| R4 | each marked comment he answered on GitHub cleared at the next sweep | Claude |
| R5 | every row names a role, and a thread where one is working it | owner |
| R6 | no `Owner` without a source survived the first sweep | Claude |
