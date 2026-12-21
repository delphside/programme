---
name: ship-a-change
description: Take a change through preview, rehearsal and a production release, or deliver a tooling or Other change. Use when a change is ready to go out, or when a release is being cut or run against preview or rehearsal.
---

# Ship a change

**The application's release document has the steps, and
[1.2](../../../docs/1.2-change-lifecycle.md) the rules.** Tile Lite Elite's
release document is
[4.3.3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md)
§1. This skill gives the route, an example lap and Tile Lite Elite's traps.

## First, the route

The route decides which steps apply. Which artefacts take which route is
[1.2 §2.15 *Route*](../../../docs/1.2-change-lifecycle.md#route), and each
application's artefact register (`3.n.2`) applies it. The milestone and
delivery-log columns are in
[1.2 §1.0 *The shape of a delivery*](../../../docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery).

| Route | Shipping means | Tried | Milestone | Delivery-log row | Live |
| --- | --- | --- | --- | --- | --- |
| Production Release | a branch and pull request, and the full lap ([*The lap*](#the-lap-for-a-production-release)) | the lap | a semver | yes | at the production deploy |
| Application Tooling | a branch and pull request, with no deploy | its tests and CI, on its branch | the date it merges (`YYYY.MM.DD-n`) | yes | at merge |
| Docs and Programme Tooling | straight to `main` (by pull request from a cloud session), with no deploy; the programme's `scripts/deliver/` and its tests are the exception and take Application Tooling's route | its review rounds; `check-docs.sh` for a document, its tests for a script | none | no; its record is the commit | at the push or merge |
| Other | applied by hand: whatever applying it takes | as applying it allows | the date it is applied (`YYYY.MM.DD-n`); for host maintenance, in the infrastructure application | yes; for host maintenance, in the infrastructure application's log | when applied |

The local session closes a dated milestone by hand, because the deploy
settles only a semver milestone. A package upgrade and a reboot are two
deliveries
([1.2 §2.2.1](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates)).

A delivery has one route. Work spanning several splits into a delivery each.
Documentation is the exception: it rides the branch of the delivery it
accompanies, where that has one
([1.2 §2.15 *Route*](../../../docs/1.2-change-lifecycle.md#route)).

## Before merging

Before merging a pull request, whatever its route, Claude reads the *Review
record* check's report where the repository runs it, and corrects the *Review
rounds* record until the check reports nothing. The programme's check blocks
the merge on a finding.

For more information, see
[1.1 *The review record*](../../../docs/1.1-programme-tooling.md#the-review-record).

## The lap, for a Production Release

*The lap* is the release's steps in order, each scripted step proved by its
exit status, never its output; user testing, the bench figures and the
regression judgement are judgements. The application's release document lists
the steps for each shape of delivery
([4.3.3 *Which steps each shape runs*](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#which-steps-each-shape-runs)
is Tile Lite Elite's). Tile Lite Elite's single-delivery release runs these
steps, numbered by the steps of its 4.3.3 pipeline, with steps 1.9 and 1.10 in
[4.3.13](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.13-branches.md);
`SHA` is the commit being released and `VERSION` the release's version:

| Step | What | Who |
| --- | --- | --- |
| 1.1 | record the change | Claude |
| 1.2 | push, and let CI judge it | Claude |
| 1.9 step 1 | rebase onto `main` | Claude |
| 1.3 | `turpin build SHA`, then `turpin deploy preview SHA` | Claude |
| 1.4 | user testing, on preview | the owner |
| 1.2.4 | at the release build, set and check the version, and rename the milestone and each open title carrying the version to it | the owner |
| 1.5 | rehearse the release on rehearsal, and run the technical tests | Claude |
| 1.5.3 | regression on rehearsal | Claude runs the suite, the test manager checks the results and the owner judges whether rehearsal passed |
| 1.9 step 3 | fast-forward `main` to the proven branch | Claude |
| 1.6 | read the milestone, then `turpin release`, from the `main` tree | the owner |
| 1.6 | write the release's delivery-log row (`3.n.1`), saying *released, not deployed* ([1.2 §2.14](../../../docs/1.2-change-lifecycle.md#the-delivery-log-row-is-part-of-the-delivery)) | Claude |
| 1.6 | `turpin deploy production VERSION`, from the `main` tree | the owner |
| 1.7 | verify what is live with `verify.sh` | Claude or the owner |
| 1.10 | delete the branch | Claude |

## Tile Lite Elite's traps

**The commit shipped is the commit rehearsed.** `turpin release` refuses a
commit that rehearsal has not run, and preview has no such check
([4.3.3 §1.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#14-user-testing)).
A rebase after the preview deploy is a new commit, so 1.3 to 1.5 run again,
1.4 being the owner's. After the version commit of 1.2.4, Claude runs 1.2, 1.3
and 1.5, with nothing for 1.4 to judge, because the version commit changes only
the version lines. After a later commit, such as a fix found in regression, the
lap starts again from 1.1 and the owner redoes 1.2.4 from its step 4
([4.3.3 §1.2.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#124-set-the-version-at-the-release-build)).

**Read the milestone before `turpin release`**
([4.3.3 §1.6](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#16-ship-it)):

```bash
gh issue list --milestone X.Y.Z --state open --json number,title,issueType
```

The owner's local `gh` has `issueType` in `--json`. On the cloud session's `gh`
2.89.0, which refuses the field, leave `issueType` out of `--json`.

Making the release checks that the milestone holds only what ships
([1.2 *Making the release*](../../../docs/1.2-change-lifecycle.md#making-the-release)).
When `turpin release` asks about an open issue that no commit names and that
is not a project, the owner chooses among the three options of
[4.3.3 §1.6](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#16-ship-it).

**Regression runs with one worker and the rate limits relaxed, then restored.**
Restore the limits always, even when the suite fails. The commands, the
rehearsal URL and what to do when the cleanup fails are in
[4.3.3 §1.5.3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#153-regression-on-rehearsal-then-judge-it)
and the [`e2e/` README](https://github.com/delphside/tile-lite-elite/blob/main/e2e/README.md).

**Run each `turpin` command bare.** A pipe into `tail` reports `tail`'s exit
status, which hides `turpin`'s. Redirect to a file where the output is needed.

## After the production deploy, by hand

- **The delivery-log row**: Claude completes the row written when the release
  was made, with its deployed date and outcome.
- **Post-deployment checks**: Claude answers each row on the work package from
  its reads of production: `passed`, `cannot be tested` or `failed`.

## An emergency

The owner runs each step in the order of the application's guide to a release
that goes wrong (Tile Lite Elite's is
[4.3.6 §3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.6-when-a-release-goes-wrong.md#3-ship-an-emergency-change));
for an application only he uses, Claude runs the release and its deploy
([1.7 *When the owner does not answer*](../../../docs/1.7-roles-and-responsibilities.md#when-the-owner-does-not-answer)).
[1.2 *An emergency*](../../../docs/1.2-change-lifecycle.md#an-emergency)
gives the commands in order. Three points the steps turn on:

- Where going back can help, roll back first: it takes seconds and needs no
  build.
- Cut the branch from the release currently deployed to production, never from
  `main`: `main` accumulates tested but unshipped image changes, and shipping it
  carries them beside the fix. After a rollback, production runs an earlier
  release than the last released tag.
- Merge the fix back into `main`, never by rebase or cherry-pick: rebase
  rewrites `main` and orphans every artefact built from it, and cherry-pick
  leaves production running a commit that is not an ancestor of `main`.
