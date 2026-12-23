# 372 One structured review record, written by a helper

The design of
[delphside/programme#372](https://github.com/delphside/programme/issues/372)
*Review record: one structured form, written by a helper*, whose requirements
R1 to R12, decisions and test approach are in its body. It replaces the
review record that
[1.1 *The review record*](../../../../docs/1.1-programme-tooling.md#the-review-record)
defines today, and the older forms
[1.11](../../../../docs/1.11-continual-improvement.md#what-the-digest-reviews-each-week)
lists as also read.

## What is wrong today

The record is a small language that a session types into the pull request
body. `scripts/board/digest.py` reads it with about 25 regular expressions,
and `board-review-record.py` reports what they cannot read. Each week's
misreads were fixed one form at a time under `CI-3` (records/2.7, `P-8`): the
`(also …)` marker in three spellings, `Recorded on` with and without lines of
its own, cost lines per heading, round 0, owner lines in several forms. Every
fix widened the language, and the weekly digest still needed hand correction.

## The model

One model of a review. Every record, wherever it is kept, is this model
written down. The helper, the check and the digest hold it as the same data
types, in one module, `scripts/board/review.py`.

![The review model](model.png)

Source: [model.mmd](model.mmd).

| Entity | What it is | Its fields |
| --- | --- | --- |
| Review | one sequence of rounds (1.1 *How a review runs*), held on one Change | its Changes, Rounds and OwnerResult |
| Change | a pull request, or a commit straight to `main` | `ref`; `owes`: `rounds`, or `none` with a reason; `holder`: the Change holding its Review where that is another |
| Document | a document or code file the Change changes | `path`; `type` and `kind`, Claude's judgment; `words`, `lines` and `places`, measured from git; `last_review`; `terms_added` |
| Round | one round, 0 for the `reference-reviewer` | `n`, its Runs and Findings |
| Run | one reviewer's work in the round | `reviewer` (`reader`, `truth`, `change` or `reference`); `ordinal`, 1 for the first reviewer of its `reviewer` and scope in a round, counting up with no gap for each further, independent one; `scope`, a Document or the whole Review; `tokens` and `runs`, as reported; `estimate`, none for `reference` |
| Finding | a material finding; a minor one is not recorded | `reviewers`, a set of Runs' reviewer and ordinal; `rule`; `text`; `document`, or none for the whole Review; `count`; `caused_by`, a Finding or the owner; `on_resume`; `missed_in` |
| OwnerResult | the owner's result, last | `not reviewed`, `reviewed, none`, or his Findings, each with an `after_merge` date where it came after the merge |

### How each of today's cases follows from the model

| Today's case | In the model |
| --- | --- |
| `(also <reviewer>)`, `R1 reader and R1 truth`, an `also` inside another marker | a Finding's `reviewers` is a set |
| `Recorded on owner/repo#N`, with or without lines of its own | one Review covering several Changes; the others name its `holder`; a Document belongs to one Change, so the digest counts it once |
| cost lines per heading, before the first heading, written twice | `tokens` is on the Run, whose `scope` is a Document or the whole Review; a Run is written once for its reviewer, scope and ordinal |
| a second, independent reviewer of the same `reviewer` and scope, as 1.1's *anything hard to undo* row can give (R12) | two Runs of the same `reviewer` and `scope`, `ordinal` 1 and 2, each with its own cost and estimate; a Finding names each by reviewer and ordinal |
| the `reference` reviewer's round 0 | a Round with `n` 0 and one Run by `reference`, with no `estimate` |
| `(count N)` | a Finding's `count` |
| `(from a fix to …)`, `(on resume)`, `(missed in Rn)` | a Finding's `caused_by`, `on_resume` and `missed_in` |
| `None owed`, or a section left out | a Change whose `owes` is `none`, with its reason; the `owes_none_prefixes` rule still decides where the section may be absent |
| owner lines in several forms, `(after merge, date)` | one OwnerResult |
| a commit straight to `main` | a Change whose `ref` is a commit; its record is in the digest draft's note, in the same form |
| `R2 — none material`, `minor` on a line, an unread figure such as `1,200k` | cannot be written: only the helper writes the data, and the check refuses anything else |

## Where the record is kept

Decision 1: in the pull request body's `## Review rounds` section, as a
hidden data block and a visible view rendered from it:

```text
## Review rounds

<!-- review-record {"version": 2, "change": {...}, "holder": null, "changes": [...], "documents": [...], "rounds": [...], "owner": {...}} -->

<the view, rendered from the data>
```

- The data is JSON (decision 2), on one line inside an HTML comment, so
  GitHub does not show it. The helper writes `-->` inside a string as
  `-->`, so the comment cannot end early.
- The view is plain text the owner reads (R11): a line per Document's
  inputs, a line per Finding and per Round's cost, and the owner's line, in
  the order 1.1 gives. Its exact text is whatever the renderer writes; no
  reader parses it.
- The check renders the data again and refuses a view that differs, so a
  hand edit is refused and every change goes through the helper.
- A commit straight to `main` has the same block and view in its note in the
  week's digest draft.
- No pull request template opens the section: a template cannot know the
  pull request's own reference. The helper writes it, `none-owed` for a
  change that owes none, and a change whose files all owe none may leave it
  out.
- A "recorded on" Change's section holds only its `holder`; the holder's
  record lists every Change and every Document, each Document naming its
  Change.

Every tool reads only the current `version` (decision 3). A change to the
model ships with a one-off conversion of the records of open pull requests.

## The flow

![The flow from reviewers to the digest](flow.png)

Source: [flow.mmd](flow.mmd).

1. Each reviewer agent ends its report with a findings block, a fenced
   `json` block holding one object per finding: `document`, `rule`, `text`,
   `grade` (`material` or `minor`), `evidence` (`verified` or `inferred`) and
   its completeness `estimate` once for the run. The agents give these today
   in prose; `agents-common.md` fixes the form (R10).
2. At step 5 of a round, Claude runs the helper with the reports, a
   judgments file and each run's tokens from its task notification. The
   judgments are Claude's alone: which findings are material, the rule where
   it differs from the reviewer's, which findings from different reviewers
   are the same fault, which fix caused a finding, and each Document's `type`
   and `kind` the first time it appears.
3. The helper measures `words`, `lines` and `places` from the change's diff
   (R9), adds the Round to the Review and writes the section through the
   REST API (R8). It refuses, and writes nothing, where a report's block is
   malformed, a judgment names a finding no report holds, or the body would
   pass GitHub's limit.
4. The owner's result is added the same way, after the merge too.
5. The required check and `board-digest.py` read the section through
   `review.py`.

## The helper's commands

One script, `board-review-record.py`, keeps its name, since the required
check runs it:

| Command | Does |
| --- | --- |
| `check` (the default) | what the workflow runs: refuses a section the model cannot read, or whose view differs from its data; a pull request with no section is judged as today |
| `round` | adds a Round from the reports, the judgments and the tokens |
| `owner` | sets the OwnerResult, or adds the owner's Finding, with `--after-merge` |
| `recorded-on` | makes this Change part of the Review held on another |
| `none-owed` | marks this Change as owing none, with its reason |

Each command that writes takes `--pr OWNER/REPO#N`, or `--note PATH --commit
SHA` for a change straight to `main`.

## What changes in the documents

| Document | Change |
| --- | --- |
| docs/1.1 *The review record* | the model and the helper's commands replace the line forms and markers tables |
| docs/1.11 *What the digest reviews each week* | the counts name the model's fields; the list of older forms it also reads goes |
| `.claude/agents-common.md` | the findings block |
| the reviewer agents' files | *How to report* ends with the block |
| each pull request template | the section's opening block |
| records/2.7 | `CI-3`'s record fixes and `CI-12`'s record format close, citing #372 |

## A second, independent reviewer (R12)

R12 adds a Run's `ordinal`, and makes the model version 2:

- **Model.** A Run's `ordinal` is as *The model* gives; round 0's run has
  ordinal 1. A round's Runs are unique by `reviewer`, `scope` and `ordinal`.
  A Finding's `reviewers` is a sorted set of `[reviewer, ordinal]` pairs,
  each naming a Run of its round, so a finding both change reviewers made is
  one Finding.
- **View.** A reviewer of ordinal 1 is written by its name, as before; one of
  ordinal 2 or more as its name and ordinal, such as `change 2`, in its
  findings' lines, the `also` marker, the `from a fix to` marker and the cost
  line.
- **Digest.** Tokens and findings by reviewer are counted under the same
  label, so `change 2` has its own figures. A fault from a fix is
  [*crossed*](../../../../docs/1.11-continual-improvement.md#what-the-digest-reviews-each-week)
  when no Run that made it made the finding fixed: the second change
  reviewer is another reviewer. *Found by both* (same section) still means
  `reader` and `truth`.
- **Judgments.** A run takes an optional `ordinal`, 1 where it is left out.
  A finding's `from` pair names a reviewer and a finding, as
  `<report>#<id>` where the reviewer gave several reports; the helper takes
  the ordinal from the run naming that report, so a reviewer with runs of two
  ordinals names each run's reports. A reviewer agent's findings
  block is unchanged.
- **Conversion.** Every tool reads only version 2 (decision 3). At the
  delivery, Claude runs `review-convert.py --upgrade --write`, which rewrites
  a version 1 record as version 2:
  - in the pull request `--pr` names;
  - in every open pull request, with `--open`;
  - in each pull request merged since the last digest was written, into any
    base, with `--merged-since`;
  - in each note record of a file, with `--note`.

  Every Run gains `ordinal` 1 and every reviewer in a Finding becomes the
  pair with 1. Only the record's JSON changes, so every version 1 record
  converts; without `--write` it prints only. Every application's open
  records are upgraded in the same run, because each application's
  `review-record.yml` runs the check from the programme's `main`; Claude then
  moves each application's pin.

## Migration

Decision 4: the delivery lands on a Monday once that week's digest is
written. Most old records cannot be converted (on the W47 to W50 records,
W47 0 of 29, W48 0 of 27, W49 6 of 24, W50 14 of 38), so an open pull
request with an old record would be refused by the required check from the
cut-over. The steps:

1. The Friday before: `review-convert.py --open`, without `--write`, lists
   every open pull request's record as convertible or not, with reasons.
   Claude messages the thread named in each unconvertible one's issue
   `Claimed by` field, or the coordinator where none is named, with the
   date.
2. The Monday, once the digest is written: the delivery merges; then
   `review-convert.py --open --write` rewrites each convertible record.
3. The same day, each unconvertible open pull request's record is written
   anew with the helper, by its thread, from its reviewers' reports where
   they still exist, or else from reports and judgments files rebuilt from
   the old record's lines; the helper's `--replace-old` flag replaces the
   old-form section, printing it first, and never replaces a record. Until
   then its check fails and it cannot merge.
4. Each application's programme pin moves, so its `review-record.yml` copy
   runs the new check, and its pull request template drops its *Review
   rounds* section. With their template changes, the copies gain the check's
   `--ref` flag naming the pull request, so that the check refuses a record
   whose change is another pull request's; the programme's workflow passes it
   from the start.
5. `review-convert.py` and its tests are removed once no open pull request
   holds an old or version 1 record.

The next digest reads only the new form.
