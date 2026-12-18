# Dependency update project

The body of a release's dependency update project.
[1.2 §2.2.1](../1.2-change-lifecycle.md#221-business-as-usual-updates) holds:

- the rule and the title;
- the fields;
- what changes from release to release;
- what a row needing a test this template lacks adds;
- what the `Technical tests` heading says where the application has no
  rehearsal environment.

<!--
Claude copies only the fenced block into the project's body when raising it.

Placeholders: `#N` is this project's number; `X.Y.Z` is the release it rides,
written *the next release* until the release build sets its version;
`#nnn` is a pull request; `#aaa` is an advisory requirement; `n` in `3.n.6` is
the application's index.

Fixed wording, which the tooling reads: the `Raised from:` prefix
([1.2 §2.17](../1.2-change-lifecycle.md#217-triage-what-happens-to-an-issue-when-it-is-raised)),
and these headings:

- `Requirements`
- `Design`
- `Non-functional design`
- `Test approach`
- `Functional user tests`
- `Technical tests`
- `Dependencies and related work`
- `Deliveries`
- `Post-deployment checks against requirements`

`board-check.py` and `scripts/board/turn.py` match the
literal `Functional user tests — Preview`, so that heading keeps `Preview`.

The text after the dash in `Technical tests` names the rehearsal environment
from the application's `3.n.6` (Tile Lite Elite's is Rehearsal), or is
*none*, as 1.2 §2.2.1 says.
-->

````markdown
Raised from: *`#nnn *title*` or `#aaa *title*` of its first update row, or the chat thread or `owner` for a planned one*

## Requirements

**Source requirements**: *the advisory requirements folded in, or "none — raised directly as a project"*.

| Requirement | From | Statement |
| --- | --- | --- |
| R1 | | Every update in the table reaches production in `X.Y.Z` without changing behaviour |
| R2 | *advisory requirements, or "none"* | None of the advisories the update rows fix reaches the application in what `X.Y.Z` ships |

| Update | Why | Pull request | Targeted test | Result |
| --- | --- | --- | --- | --- |
| *what moves, from and to which version* | *Dependabot · advisory `#aaa` · planned* | `#nnn` | *the test aimed at the change, or "CI"; for an advisory, that the advisory check at the branch tip clears it* | *passed · failed* |

## Design

None: each row is a version change, made as [1.2 §2.2.1](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#221-business-as-usual-updates) says.

## Non-functional design

Capacity, failure, limits and timeouts, secrets and access: none, because a version bump changes none by intent.

## Test approach

### Functional user tests — Preview

None, unless a row a user could notice adds a box here.

### Technical tests — *rehearsal environment*

- [ ] **Claude** — each row's targeted test at its pull request's branch tip: where only a deployed stack can show the change, on the application's user-testing and rehearsal environments where it has them (its `3.n.6`); otherwise where the table says (CI)
- [ ] **Claude** — the release's regression run, at a `main` tip that includes every merged row; a row merged after the build for *rehearse the release* started moves to the next release's project, unless the owner takes it into this one ([1.2 *Scheduling a release*](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#scheduling-a-release)) and the run is repeated

## Dependencies and related work

None.

## Deliveries

| # | What it delivers | Route | Milestone | Work package or steps |
| --- | --- | --- | --- | --- |
| 1 | the updates in the table | Production Release | `X.Y.Z` | this project |

## Post-deployment checks against requirements

| Requirement | How the check is done | Result |
| --- | --- | --- |
| R1 | the application's verification passes after the production deploy | |
| R2 | the application's advisory check, run against the release's tag, reports none of the advisories the update rows fix | |
````
