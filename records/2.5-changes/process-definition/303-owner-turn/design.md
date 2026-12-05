# 303 What waits on the owner, and which thread to ask

The design of
[delphside/programme#303](https://github.com/delphside/programme/issues/303)
*Show what waits on the owner and which thread to ask*, whose requirements R1
to R6 are in its body. It changes the board flow of
[#176](https://github.com/delphside/programme/issues/176) *MAIN PROJECT:
Project Board flow*, whose standing rules are in
[1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep)
and [1.6](../../../../docs/1.6-github-project-board.md). Work package B (WP
B, under [P1](#p1-deliveries)) moves what this file decides into those two
documents.

## What is wrong today

The owner's check of #176's R14 on 2026-12-04 and 2026-12-05 found three
faults:

| Fault | Cause | Seen on |
| --- | --- | --- |
| the *Owner's turn* view lists the issue, not what waits on him | nothing on the issue says it in one line; the ask sits in a post-deployment table row, a box or a comment | delphside/programme#183 *#176 WP C Del 3 of 3: daily trigger and cloud hooks in force*, whose ask was on #181 *#176 WP A Del 1 of 3: Turn and Claimed by fields and the owner's view* |
| a thread-set `Owner` does not clear after he answers | `flow.owner_approval_pending` keeps it while the latest comment is not his, and he answers in the chat | delphside/tile-lite-elite#607 *#224 WP A Del 1 of 2: instance principal and alarms*; delphside/infrastructure#19 *Upgrade Tile Lite Elite hosts' Compose and sqlite* |
| nothing says which thread to ask | `Claimed by` exists, but no open issue carried it (0 of 108, read from the board on 2026-12-05) | every open issue |

## The model

```mermaid
flowchart LR
    dec["1 decision, asked of him"] --> sweep
    pr["2 pull request awaiting his review,<br/>on the issue it names"] --> sweep
    rec["3 owner recurrence, due"] --> sweep
    box["4 owner box, due"] --> sweep
    row["5 owner post-deployment row, due"] --> sweep
    state["6 state the owner holds"] --> sweep
    com["7 comment marked for him,<br/>no reply yet (fallback)"] --> sweep
    sweep[["daily sweep,<br/>or one item at once"]] --> turn["Turn = Owner"]
    sweep --> wait["Waiting on = what"]
    sweep --> claim["Claimed by = role, or role and thread"]
    turn --> view(["Owner's turn view"])
    wait --> view
    claim --> view
```

**Every owner wait has a source the tools can read**, and the sweep derives
`Turn` and `Waiting on` from the sources (R2), with its ledger supplying
since when an item has been in its state, the `Turn` last written and whether
the sweep stands in for a thread's `Hold`. The sources are those
`turn.waiting_on_owner` and the flow table (`model.FLOW`,
[1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep))
read today, with four differences: the thread-set `Owner` goes, Preview boxes
count by their label, and the post-deployment row and the comment fallback are
new. The order of this table is the order `Waiting on` uses:

| Source | Due when | `Waiting on` says | Clears when |
| --- | --- | --- | --- |
| a decision asked of him | `Decision State` is one of his (`DECISION_TURNS`) | the decision's title | its state moves to Claude's, or it closes |
| a pull request awaiting his review | `PR State` is `Awaiting review` | `review PR #N` | the review is given |
| an owner recurrence | its date has come (`turn.due_recurrences`) | the recurrence's text | its next date is written |
| an unticked **owner** box | `turn.due_boxes` says so, with [F1](#f1-a-box-behind-an-unticked-box)'s order | the box's text | the box is ticked |
| an unanswered **owner** row of *Post-deployment checks against requirements* | the row's check starts `**owner:**` and its last cell is empty, at `Post-deployment`: 7 days after reaching it, or for a `Release Check` package from its release milestone's close; at `Project Closedown`: at once | the requirement and its check | the last cell is filled |
| a state the owner holds | a Ticket state whose flow-table row gives `Owner`, except `Waiting on sender`, or a Requirement at `Triage` with no workstream, which the sweep gives the owner; in either case no valid `Hold` applies | the row's `owes`; for the Requirement, `comment first: triage` | a workstream is set, or the state moves |
| a comment marked for him, the fallback (R4) | its first line starts `**For the owner:**`, and no comment of his follows it | the rest of that line | he comments after it |

A pull request takes no issue field, so its wait shows on each issue its
`Refs` names. A `User testing` item's unticked Preview boxes count as their
labels say: the **owner** ones are the owner-box source.

**Recording his answer is the thread's move.** He answers in the chat; the
thread ticks the box, fills the row, or moves the decision or the state, then
refreshes that item ([T2](#t2-when-turn-clears)). A comment answered on GitHub
needs no thread (R4). At triage he comments on the issue first, and the thread
then sets the workstream.

**A thread writes an ask in one of three forms**: an owner box, an owner row
of the post-deployment checks, or, for a choice with options, a decision. A
thread marks a comment `**For the owner:**` only where the ask is already in a
comment of its own: it edits that comment, or posts a new one that quotes the
ask.

**`Turn` = `Owner` whenever one of his sources is due**, whatever role holds
the state ([F2](#f2-owner-wins-the-turn)). Otherwise `Turn` is derived as
today: the holder's, or `Hold` with a valid reason. A valid thread `Hold` that
a due source overrode is recorded in the ledger and comes back once no source
is due, while its reason still holds. The sweep rewrites any `Owner` with no
due source (R6).

**`Waiting on`** is a text issue field that the sweep writes and clears. With
several sources due it shows the first in the table's order, then
`(+N more)` ([F3](#f3-several-waits)).

**Moving over** (R6) is the technical test TT1, before WP B merges.

## The simple core

Under the sources is a simple core of three properties, which every source is
built to:

- **Every ask has one shape.** Each source is read into the same small
  record: the item, the source, what is asked and since when. `Turn` =
  `Owner` whenever any record is due, and `Waiting on` shows the first due
  record in the sources table's order. A new source is one more reader, and
  the working-out stays the same.
- **The sweep works each wait out afresh every run.** Between runs it keeps
  only its ledger
  ([1.6](../../../../docs/1.6-github-project-board.md)), which supplies each
  record's since when, the `Turn` last written and whether the sweep stands in
  for a thread's `Hold`. It reads each issue as it stands, works out both fields,
  and writes only what differs. A missed event or
  a failed write is put right by the next daily sweep; `--item`
  ([T2](#t2-when-turn-clears)) only makes that sooner.
- **The sweep fails towards showing him.** Where the sweep cannot read a
  source, each item the source covers keeps `Turn` and `Waiting on` as they
  were, and the sweep reports it with the exit status and *needs a look* that
  [1.1](../../../../docs/1.1-programme-tooling.md) gives for the daily sweep.
  An ask stays shown until its answer is recorded.

## Claims

The standing rules on claims are in
[1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep).
This adds who writes `Claimed by`, and when (R5):

| Who | When | Writes |
| --- | --- | --- |
| the sweep | an item has no claim, or the claim names a role with no part in the state | the holding role alone |
| the demand manager's thread | it starts a thread for the item | the role, then the new thread's link |
| a thread | it picks the item up | the role, then its own link |
| the thread | its part ends: the item leaves the role's states or closes, or the thread is resolved | the role it claimed, alone again |

A thread's link is its project thread's address, which the owner can open
([1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep)
gives its form). `flow.parse_claim` and `flow.pull_claim` accept any link.

## The view

The *Owner's turn* view ([1.6](../../../../docs/1.6-github-project-board.md))
gains two columns, `Waiting on` and `Claimed by`.

## Questions answered by the owner

In the programme's order: document structure, functional, technical, then
delivery.

### D1 Document structure

Decided by the owner, 2026-12-05: option 1.

1. This file, in the project's own folder, holding the design and the test
   approach. Recommended: one small file, reviewed alone.
2. Amending #176's design and test design: one place, but it reopens a
   closed design.
3. Three files for #303, as #176 has (design, options, test design):
   fuller, more to review.

### F1 A box behind an unticked box

Decided by the owner, 2026-12-05: option 1.

1. A box is due only once every earlier box in its section is ticked.
   Recommended: delphside/infrastructure#19's upgrade box would have waited
   until the local session recorded the hosts' waiting packages, the box
   before it.
2. Every box in a due section is due at once, as today: simpler, but it asks
   him for steps that cannot start yet.

### F2 Owner wins the turn

Decided by the owner, 2026-12-05: option 1.

1. While any of his sources is due, `Turn` is `Owner`, even where a thread
   holds the phase; the thread still sees the item on its own list.
   Recommended: the view then shows everything that waits on him.
2. `Turn` stays the holder's, and his part shows only in `board-actions.py`:
   the view stays incomplete.

### F3 Several waits

Decided by the owner, 2026-12-05: option 1.

1. `Waiting on` shows the first due source, then `(+N more)`. Recommended:
   one line fits the column.
2. It lists every source: complete, but cut off in the column.

### F4 The comment fallback's marker

Decided by the owner, 2026-12-05: option 1.

1. A comment whose first line starts `**For the owner:**`. Recommended: a
   fixed marker is the one content check R4 needs.
2. Any comment that mentions him: no marker to remember, but every note that
   names him becomes an ask.

### T1 Where the sources are read

Decided by the owner, 2026-12-05: option 1.

1. `turn.waiting_on_owner` returns every due source, and the sweep,
   `board-actions.py` and the session-start list all read it. Recommended:
   one reading of what waits on him.
2. The sweep gets its own reader: two readings that can disagree.

### T2 When Turn clears

Decided by the owner, 2026-12-05: option 1.

1. `board-flow.py --item owner/repo#N` judges and writes one item at once, so
   a thread that records his answer clears it within the hour. Recommended:
   the view is right as soon as his answer is recorded.
2. The next daily sweep clears it: nothing new, but the view is wrong until
   the next morning.

### P1 Deliveries

Decided by the owner, 2026-12-05: option 1.

1. Two work packages. Recommended:

   | Package | Route | Delivers | Who | Waits on |
   | --- | --- | --- | --- | --- |
   | WP A | `Other` | the `Waiting on` field and the view's two columns, in the GitHub UI | owner | — |
   | WP B | `Docs and Programme Tooling` | the sweep, `turn.py` and the claim reader; [1.2 §2.24](../../../../docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep) and [1.6](../../../../docs/1.6-github-project-board.md); the claim duty of the demand manager's thread and of every thread; each application's pin move | Claude | WP A |

2. One package, both routes: against the rule that a work package has one
   route.

## Non-functional design

- **Capacity**: one more field write per changed item per sweep, and one per
  `--item` run. The comments of each open issue are read once per sweep, adding
  about 28 s to each sweep, and about 22 s to each `board-actions.py` run,
  which surveys a held item afresh (a listing of each watched repository
  and the item's own reads) where its state would otherwise put it on the
  owner. The
  sweep's reads and writes stay within the token's hourly REST limit,
  which `gh api rate_limit` reported as 15,000 for the session's token on
  2026-12-05.
- **Failure**: a write that fails leaves the old value, which the next sweep
  rewrites; the sweep's exit 2 reports it, as today.
- **Limits and timeouts**: `Waiting on` is at most 120 characters, its
  `(+N more)` suffix included: the text is cut with `…` to leave room for
  the suffix, so one line fits the view's column. The number is an estimate of
  the column at its default width, which the user acceptance test UA1 checks.
- **Secrets and access**: none, because the sweep already holds the token that
  writes `Turn`.

## Test approach

The tests derive from R1 to R6, [The model](#the-model) and
[Claims](#claims). Programme tooling has no environment between CI and `main`
([1.9 *What tests the tooling*](../../../../docs/1.9-testing-standards.md#what-tests-the-tooling)):
CI tests run in `scripts/board/tests/`, and technical tests (TT) run once
against the live board before the merge. The two test headings keep the names
the tooling reads.

### Functional user tests — Preview

- [ ] **owner** — UA1, the user acceptance test: open the *Owner's turn* view
  and, for each row, say what waits on you and which thread to ask, without
  opening the issue, and with `Waiting on` readable in one line (R1, R5)

### Technical tests — Rehearsal

The test manager's conditions of 2026-12-05 (A1 to A11, and B1) are on #306
and #305.

- [ ] **Claude** — CI: each source in the table makes `Turn` = `Owner` and
  writes its `Waiting on`, and only while due (R2)
- [ ] **Claude** — CI: each source's clearing event in the table clears both
  fields (R3, R4)
- [ ] **Claude** — CI: an `Owner` with no due source is rewritten (R6)
- [ ] **Claude** — CI: two due sources show the first and `(+1 more)`; a long
  text is cut so the field, suffix included, is at most 120 characters (F3,
  limits)
- [ ] **Claude** — CI: the sweep writes the role alone on an unclaimed item,
  and keeps a thread's link (R5)
- [ ] **Claude** — TT1: a dry run on the live board before the merge lists
  every `Owner` it would set or rewrite; Claude checks each by hand and makes
  each ask that still stands a box or a decision on its issue (R2, R6)
- [ ] **Claude** — TT2: `--item` on one test issue sets and clears both
  fields within a minute (T2)

## Post-deployment checks against requirements

After a week of daily sweeps:

| Requirement | How the check is done | |
| --- | --- | --- |
| R1 | **owner:** every row of the view says what waits, in one line | |
| R2 | **Claude:** every `Owner` in the sweep's ledger has a due source | |
| R3 | **Claude:** each answer recorded that week cleared within the hour | |
| R4 | **Claude:** each marked comment he answered on GitHub cleared at the next sweep | |
| R5 | **owner:** every row names a role, and a thread where one is working it | |
| R6 | **Claude:** no `Owner` without a source survived the first sweep | |
