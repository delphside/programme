# 303 What waits on the owner, and which thread to ask

The design of
[delphside/programme#303](https://github.com/delphside/programme/issues/303)
*Show what waits on the owner and which thread to ask*, whose requirements R1
to R6 are in its body. It changes the board flow that
[#176](https://github.com/delphside/programme/issues/176) designed
([176's design.md](../176-project-board-flow/design.md)), and says only what
changes: *The turn* and *Claims* there are amended by this file once it lands.
The test approach is the last section.

## What is wrong today

The owner's check of R14 on 2026-12-04 and 2026-12-05 found two faults:

| Fault | Cause | Seen on |
| --- | --- | --- |
| The *Owner's turn* view lists the issue, not what waits on him | nothing on the issue says it in one line; the ask sits in a box or a comment | delphside/programme#183, whose ask was on #181 |
| A thread-set `Owner` does not clear after he answers | `flow.owner_approval_pending` keeps it while the latest comment is not his, and he answers in the chat | delphside/tile-lite-elite#607, delphside/infrastructure#19 |

A third gap was found with them: `Claimed by` exists
([1.6](../../../../docs/1.6-github-project-board.md)) but no open issue
carries it (0 of 108 on 2026-12-05), so nothing tells him which thread to ask.

## The model

```mermaid
flowchart LR
    box["owner box, due"] --> sweep
    dec["decision, asked of him"] --> sweep
    pr["pull request awaiting his review"] --> sweep
    com["comment marked for him,<br/>no reply yet (fallback)"] --> sweep
    sweep[["daily sweep,<br/>or one item at once"]] --> turn["Turn = Owner"]
    sweep --> wait["Waiting on = what"]
    claim["Claimed by = role and thread"] --> view
    turn --> view(["Owner's turn view"])
    wait --> view
```

**Every owner wait has a source the tools can read**, and the sweep derives
`Turn` and `Waiting on` from the sources alone (R2). No thread sets `Owner` by
hand. The sources, in the order they cost him time:

| Source | Due when | `Waiting on` says | Clears when |
| --- | --- | --- | --- |
| a decision asked of him | `Decision State` is one of his (`DECISION_TURNS`) | the decision's title | its state moves to Claude's |
| a pull request awaiting his review | `PR State` is `Awaiting review` | `review PR #N` | the review is given |
| an unticked **owner** box | the step makes it due (`turn.DUE_AT`, `DUE_SECTIONS`), and [F1](#f1-a-box-behind-an-unticked-step) | the box's text | the box is ticked |
| a comment marked for him, the fallback (R4) | its first line is `**For the owner:**`, and no comment of his follows it | the marked line's text | he comments after it |

**Recording his answer is the thread's move, as the rules already ask.** He
answers in the chat; the thread ticks the box or moves the decision, then
refreshes that item ([T2](#t2-when-turn-clears)). A comment answered on GitHub
needs no thread (R4).

**`Turn` = `Owner` whenever one of his sources is due**, whatever role holds
the phase ([F2](#f2-owner-wins-the-turn)). Otherwise `Turn` is derived as
today: the holder's, or `Hold` with a valid reason.

**`Waiting on`** is a text issue field the sweep writes and clears; nobody
types it. With several sources due it shows the first in the table's order,
then `(+N more)` ([F3](#f3-several-waits)).

**A thread-set `Owner` is no longer kept** (R6). When this lands, every
`Owner` without a due source is rewritten to the derived value on the first
sweep, and an ask that matters is re-made as a box or a decision before then.

## Claims

*Claims* in 176's design stands; this adds who writes the field and when (R5):

- **Whoever starts work on an issue sets `Claimed by`**: the coordinator when it
  starts a thread for the issue, or the thread when it picks the issue up. The
  value is the role, then the project thread's link
  (`https://claude.ai/code/project/<project>?thread=<thread>`), which the owner
  can open.
- **The thread clears it** when its part ends: the issue leaves its role's
  states, closes, or the thread is resolved.
- **An unclaimed item shows its role** in the view's `Claimed by` column, read
  from the flow table, so the coordinator can route his question.
- Stale and malformed claims are reported as 176's design says.

## The view

The *Owner's turn* view (`turn:Owner is:open`, grouped by type) gains two
columns, `Waiting on` and `Claimed by`. Nothing else in it changes.

## Questions for the owner

In the programme's order: document structure, functional, technical, then
delivery. Each is put to the owner on a card with the recommendation shown.

### D1 Document structure

This file, in the project's own folder, holds the design and the test
approach, and links 176's design for the rest. *Open.*

### F1 A box behind an unticked step

A box in a numbered list of steps is due only once every earlier step is
ticked; a box in a bulleted list (a test list) is due as the step allows
today. Recommended: infrastructure#19 would then have waited on the local
session's reading, not on him. *Open.*

### F2 Owner wins the turn

While any of his sources is due, `Turn` is `Owner`, even where a thread holds
the phase; the thread still sees the item on its own list. Recommended: the
view is then complete. *Open.*

### F3 Several waits

`Waiting on` shows the first due source, then `(+N more)`. Recommended over
listing all, which a column cannot show. *Open.*

### F4 The comment fallback's marker

A comment whose first line starts `**For the owner:**` is a source until he
comments after it. Recommended: a fixed marker is the one content check R4
needs. *Open.*

### T1 Where the sources are read

`turn.waiting_on_owner` becomes the one function the sweep, `board-actions.py`
and the session-start list all read, returning every due source, not only the
first. Recommended. *Open.*

### T2 When Turn clears

`board-flow.py --item owner/repo#N` judges and writes one item at once, so a
thread that records his answer clears it the same hour; the daily sweep
catches the rest. Recommended over waiting for the next morning. *Open.*

### P1 Deliveries

Two work packages: WP A, `Other`, the owner adds the `Waiting on` field and
the two columns in the GitHub UI; WP B, `Docs and Programme Tooling`, the
sweep, `turn.py`, docs/1.2 §2.24, 1.6, the coordinator's and threads' claim
duty, and each application's pin move. WP B waits on WP A. *Open.*

## Non-functional design

- **Capacity**: one more field write per changed item per sweep, and one per
  `--item` run; well inside the REST rate limit the sweep already respects
  (5,000 requests an hour, GitHub's documented limit for a token).
- **Failure**: a write that fails leaves the old value, which the next sweep
  rewrites; the sweep's existing exit 2 reports it.
- **Limits and timeouts**: `Waiting on` is cut to 120 characters with `…`, so
  one line fits the view's column; the number is the view's width at its
  default zoom, to be confirmed in WP A's user test.
- **Secrets and access**: none, because the sweep already holds the token that
  writes `Turn`.

## Test approach

The tests derive from R1 to R6 and the rules above. Programme tooling has no
environment between CI and `main` (docs/1.9 *What tests the tooling*).

### Functional user tests — Preview

- [ ] **owner** — UA1: open the *Owner's turn* view and, for each row, say
  what waits on you and which thread to ask, without opening the issue (R1, R5)

### Technical tests — Rehearsal

- [ ] **Claude** — CI: each source in the table makes `Turn` = `Owner` and
  writes its `Waiting on`, and only while due (R2)
- [ ] **Claude** — CI: ticking the box, moving the decision, the review given
  and his comment after a marked one each clear both fields (R3, R4)
- [ ] **Claude** — CI: a thread-set `Owner` with no due source is rewritten
  (R6)
- [ ] **Claude** — CI: two due sources show the first and `(+1 more)`; a long
  text is cut at the limit (F3, limits)
- [ ] **Claude** — TT1: a dry run on the live board before the merge lists
  every `Owner` it would set or clear, and each is checked by hand (R2, R6)
- [ ] **Claude** — TT2: `--item` on one test issue sets and clears both
  fields within a minute (T2)

## Post-deployment checks against requirements

One per requirement, after a week of daily sweeps: the owner answers R1 and
R5 from the view; Claude answers R2, R3, R4 and R6 from the sweep's ledger and
the issues it changed.
