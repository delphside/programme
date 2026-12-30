---
name: ship-a-change
description: "Take a change through preview, rehearsal and a production release, or deliver a tooling or Other change. Use when a change is ready to go out, or when a release is being cut or run against preview or rehearsal."
---

# Ship a change

**The application's release document has the steps, and
[1.2](../../../docs/1.2-change-lifecycle.md) the rules.** Tile Lite Elite's
release document is
[4.3.3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md)
§1. This skill gives the rules, the route, an example lap and Tile Lite Elite's
traps.

<!-- rules when: ship-a-change -->
- **The route decides whether a delivery takes a milestone, a branch, a pull request and a row in the delivery log.** ([1.2](../../../docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
  - Production Release always takes all four, and its milestone is a planned release, which becomes a semver when the release is made.
  - Application Tooling takes all four, and its milestone is a date.
  - Other takes a date and a row, with no branch or pull request, and host maintenance takes them in the infrastructure application.
  - Docs and Programme Tooling takes none of them, and goes straight to `main`.
- **A change to an application's own asset that reaches the image is a Production Release, and takes a new semver.** The application's artefact register (`3.n.2`) lists those assets. ([1.2](../../../docs/1.2-change-lifecycle.md#route))
- **Documentation that rides on a release is a pre-approved add-on, delivered with it under the release's semver.** It takes no milestone, pull request or delivery-log row of its own. ([1.2](../../../docs/1.2-change-lifecycle.md#route))
- **A Production Release change merges to `main` after preview, user testing and rehearsal pass at its branch tip, and ships then or later.** ([1.2](../../../docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
  - An application without one of these environments leaves it out.
  - The owner's user test or preview check is left out where 1.7 *When the owner does not answer* lets the change merge without it.
- **A problem found in testing is fixed on the branch, and the branch is retested.** A problem found after the merge reopens the package or goes in a later one. ([1.2](../../../docs/1.2-change-lifecycle.md#a-problem-found-before-the-merge-and-one-found-after))
- **A release branch is for a release that must stabilise while `main` moves on, or for several projects proven as a set before any lands, not for one delivery.** ([1.2](../../../docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
- **An emergency is cut from the release currently deployed to production, never from `main`.** ([1.2](../../../docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
- **A routine update owes what its route owes, and nothing more.** ([1.2](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates))
  - A Production Release update reaches `main` by pull request, with CI as its regression check, rides the next release and never justifies one.
  - Each update is tested for what it changes, on preview and rehearsal (where the application has them) at the branch tip, where only a deployed stack can show it.
- **A dependency update takes the least ceremony its route allows.** ([1.2](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates))
  - An Application Tooling one takes none: its pull request and commit message are the record.
  - A Production Release one, whoever raised it, is a row in the release's dependency update project, with no project of its own.
  - A host change the owner decides on is host maintenance.
- **Host maintenance (a host package, the container runtime, a kernel, a reboot or hand-set host configuration) is the infrastructure application's delivery, numbered by date.** What an application installs on its host (its scripts, its systemd units and the packages it needs) is part of the application's next release. ([1.2](../../../docs/1.2-change-lifecycle.md#host-maintenance-is-the-infrastructure-applications))
- **A release contains the work packages delivered by those of its commits that no earlier valid release contains.** The commits decide this, not the plan: a package that has landed is left out only by reverting it, or by releasing an earlier commit. ([1.2](../../../docs/1.2-change-lifecycle.md#what-a-release-contains))
- **A release is made only when its plan, its commits' `Delivers` lines and the files that ship agree.** ([1.2](../../../docs/1.2-change-lifecycle.md#what-a-release-contains))
  - A package planned and not delivered is moved to another planned release, and one delivered and not planned is added to this one.
  - Where a difference is right as it stands, such as a forgotten `Delivers` line, whoever makes the release confirms it with a reason. A package delivered and not planned cannot be confirmed.
- **A release is made once, at the end of regression, and deploying it is choosing a version.** ([1.2](../../../docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it))
  - It is made after the test manager has checked the regression results and the owner, or Claude for an application only he uses, judges rehearsal passed.
  - Making it checks its plan, writes its record, tags the version, renames the plan's milestone to the version and bumps `main` to the next patch.
  - A deploy checks only the release's validity, its record, the schema and a smoke test.
- **After a deploy, run the application's verification and trust its exit status, not its output.** The application's `CLAUDE.md` names the verification and says what a deploy does. ([1.2](../../../docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it))
<!-- /rules -->

## First, the route

The route decides which steps apply. Which artefacts take which route is
[1.2 §2.15 *Route*](../../../docs/1.2-change-lifecycle.md#route), and each
application's artefact register (`3.n.2`) applies it.

| Route | Shipping means | Tried | Live |
| --- | --- | --- | --- |
| Production Release | a branch and pull request, and the full lap ([*The lap*](#the-lap-for-a-production-release)) | the lap | at the production deploy |
| Application Tooling | a branch and pull request, with no deploy | its tests and CI, on its branch | at merge |
| Docs and Programme Tooling | straight to `main` (by pull request from a cloud session), with no deploy; the programme's `scripts/deliver/` and its tests are the exception and take Application Tooling's route | its review rounds; `check-docs.sh` for a document, its tests for a script | at the push or merge |
| Other | applied by hand: whatever applying it takes | as applying it allows | when applied |

The local session closes a dated milestone by hand, because the deploy
settles only a semver milestone. A package upgrade and a reboot are two
deliveries
([1.2 §2.2.1](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates)).

## Before merging

Before merging a pull request, whatever its route, Claude reads the *Review
record* check's report where the repository runs it, and clears each finding
as [1.1 *The review record*](../../../docs/1.1-programme-tooling.md#the-review-record)
says. The programme's check blocks the merge on a finding.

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
| 1.9 step 1 | merge `main` in, then fold onto `main` | Claude |
| 1.3 | `turpin build SHA`, then `turpin deploy preview SHA` | Claude |
| 1.4 | user testing, on preview | the owner |
| 1.2.4 | at the release build, set and check the version, and rename the dependency update project for it | the owner |
| 1.5 | rehearse the release on rehearsal, and run the technical tests | Claude |
| 1.5.3 | regression on rehearsal | Claude runs the suite, the test manager checks the results and the owner judges whether rehearsal passed |
| 1.9 step 3 | fast-forward `main` to the proven branch | Claude |
| 1.6 | compare the plan with `main`, then `turpin release`, with `--plan plan-N` where several plans are open, from the `main` tree | the owner |
| 1.6 | write the release's delivery-log row (`3.n.1`), saying *released, not deployed* ([1.2 §2.14](../../../docs/1.2-change-lifecycle.md#the-delivery-log-row-is-part-of-the-delivery)) | Claude |
| 1.6 | `turpin deploy production VERSION`, from the `main` tree | the owner |
| 1.7 | verify what is live with `verify.sh` | Claude or the owner |
| 1.10 | delete the branch | Claude |

## Tile Lite Elite's traps

**The commit shipped is the commit rehearsed.** `turpin release` refuses a
commit that rehearsal has not run, and preview has no such check
([4.3.3 §1.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#14-user-testing)).
A fold or rebase after the preview deploy is a new commit, so 1.3 to 1.5 run
again, 1.4 being the owner's. After the version commit of 1.2.4, Claude runs
1.2, 1.3 and 1.5, with nothing for 1.4 to judge, because the version commit
changes only the version lines. After a later commit, such as a fix found in
regression, the lap starts again from 1.1 and the owner redoes 1.2.4 from its
step 4
([4.3.3 §1.2.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#124-set-the-version-at-the-release-build)).

**Compare the plan with `main` before `turpin release`**
([4.3.3 §1.6](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#16-ship-it)):

```bash
programme/scripts/board/board-release.py plans
```

It prints each open planned release and each difference between the plan and
the commits that would stop `turpin release`, such as a package planned and not
delivered, or shipping in part
([1.2 *What a release contains*](../../../docs/1.2-change-lifecycle.md#what-a-release-contains)).
Correct the plan first. For each difference left that can be right as it stands,
`turpin release` asks for a reason, and `--confirm N=REASON` gives one ahead, as
`turpin release --check` needs. `turpin release` refuses every other difference,
such as a package delivered and not planned.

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
- After a rollback, production runs an earlier release than the last released
  tag, so the branch is cut from that earlier one.
- Merge the fix back into `main`, never by rebase or cherry-pick: rebase
  rewrites `main` and orphans every artefact built from it, and cherry-pick
  leaves production running a commit that is not an ancestor of `main`.
