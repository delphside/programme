---
name: triage
description: Raise, title and triage any issue, whether requirement, project or decision. The minimum fields, how to write a short title that names the thing, what carries a milestone and when Claude triages alone. Use when raising or retitling an issue, or when sweeping the board for untriaged ones.
---

# Triage

**Triage is joint, except where Claude triages alone.** By default the owner
comments first, and Claude writes the triage comment and sets the fields from
his ([1.2 *What triage asks*](../../../docs/1.2-change-lifecycle.md#what-triage-asks)).
Raising a project folds and closes requirements, and setting a state or a
milestone commits to a shape; none of that is cheap to reverse.

The issue waits for him until either:

- he comments;
- for a new requirement, the period of
  [1.7 *When the owner does not answer*](../../../docs/1.7-roles-and-responsibilities.md#when-the-owner-does-not-answer)
  ends, which starts when Claude puts the ask to him in the chat.

Once the period has ended, Claude triages the issue alone, unless 1.7 keeps it
waiting.

**Claude triages alone**
([1.7 *Who decides*](../../../docs/1.7-roles-and-responsibilities.md#who-decides)):

- in Process Definition;
- in Programme Tooling;
- in each application's Delivery Tooling;
- for type `tooling` or `documentation`, in any workstream;
- for a dependency advisory, except whether it can wait, which goes to the
  owner
  ([1.2 §2.2.1](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates)).

There, Claude classifies, scopes, groups, folds and closes, except what comes
to the owner whatever its workstream
([1.7 *Owner*](../../../docs/1.7-roles-and-responsibilities.md#owner)):

- anything reaching production;
- the product and its rules;
- anything irreversible outside git;
- a new or changed rule;
- anything another role judges he would want to see.

[`CLAUDE.md`](../../../CLAUDE.md) and
[1.2](../../../docs/1.2-change-lifecycle.md) hold the rules, with
[1.6](../../../docs/1.6-github-project-board.md) for the fields and
[1.7](../../../docs/1.7-roles-and-responsibilities.md) for who decides.

## The three passes

### The minimum, before anything else

Triage gives the issue a short title and sets three fields:

| Field | What it holds |
| --- | --- |
| a short title | the name of the thing, by the title rules ([*Titles*](#titles)) |
| `Workstream` | who owns it; unset is the triage queue |
| `Priority` | a judgement |
| `Type of change` | `bug`, `functional`, `non-functional`, `cosmetic`, `documentation` or `tooling` |

Check also that a new issue carries its source, the `Raised from:` line or the
form's `Raised from` field (a Ticket owes none), and add the line where it
lacks one;
[1.2 §2.17](../../../docs/1.2-change-lifecycle.md#217-triage-what-happens-to-an-issue-when-it-is-raised)
says what a source is.

Three conditions on the fields
([1.6 *Which level carries which field*](../../../docs/1.6-github-project-board.md#which-level-carries-which-field)):

- A `Decision` issue carries neither `Type of change` nor `Priority`, because
  it routes work.
- A project's `Priority` is required once it is past Scope.
- A requirement's `Route` is known by Candidate Project; a work package or
  standalone project carries one, and a parent never does.

The questions behind the fields, and the triage comment that records the
answers, are 1.2's
[*What triage asks*](../../../docs/1.2-change-lifecycle.md#what-triage-asks)
and
[`docs/templates/triage-comment.md`](../../../docs/templates/triage-comment.md).

#### Titles

**A title is a short, memorable name that says what the thing is.** It lets the
owner recall an issue from the board without reading the body, so it holds the
key words of the change. It holds for every type of issue. Retitle on sight
when an existing title fails this test.

**Cut further than feels natural.** These examples are Tile Lite Elite's titles:

| Too long | Short |
| --- | --- |
| Monitoring and alarming: closing the remaining gaps | Monitoring and alarming gaps |
| Disaster recovery: untested VM rebuild | Test VM rebuild |
| Desktop client: is it a product, and where to get it | Desktop client download |
| Board tooling: verify matched field values still exist | Project Board: check field values exist |
| Rehearsal and production: infrastructure drift, no update procedure | VM updates |

Four things generalise from the set:

- **Drop the words that only describe.** A qualifier earns its place only
  where two issues look the same without it.
- **Fold a short answer into the noun phrase.** *X: closing the gaps* becomes
  *X gaps*. Keep the colon only for a genuine two-part subject.
- **Name the actionable subject.** Ask what the issue is for: *updates*, where
  the symptom was *drift*.
- **Pick the word a reader recognises with no other context**, especially
  where an application's own vocabulary collides with a common word. In Tile
  Lite Elite, *board* on its own reads as the game board, so the title says
  *Project Board*; *user name* means more out of context than *display name*,
  so *Display name rules* became *User name format*. The body carries the exact
  term.

The structural prefix (`#N MAIN PROJECT:`, `#N WP A Del 1 of 2:` and the other
forms in [1.2 *Naming*](../../../docs/1.2-change-lifecycle.md#naming)) is
never cut. These rules apply to what follows it.

### Scope

Claude records the options, the dependencies and the `Effort`, and moves
`Requirement State` to `Scope, Options and Dependencies`.

### Project planning

The outcome is one of five
([1.2 §2.17 *The outcomes*](../../../docs/1.2-change-lifecycle.md#the-outcomes)).
Every outcome but *on hold* ends with the requirement closed:

| Outcome | What to do |
| --- | --- |
| straight to `main` | make it as a pre-approved change, with no project and no milestone, and close the requirement by hand |
| solo project | raise the project and fold this requirement into it (`raise-project`) |
| grouped project | fold it into a project that exists ([`raise-project` *Fold the requirements it takes*](../raise-project/SKILL.md#fold-the-requirements-it-takes)) |
| on hold | set `Requirement State` to `On Hold`, and say in the body what it waits for |
| cancelled | close it as `not planned`, with why |

## What carries a milestone

The rules are
[1.2 §1.1](../../../docs/1.2-change-lifecycle.md#11-what-a-milestone-says); in
short:

| Issue | Milestone |
| --- | --- |
| a requirement | none: it delivers by a project's work package, or straight to `main` |
| a parent project | none: it has no delivery role |
| a change done straight on `main` | none: no single point in time |
| a work package shipping in a release | the semver |
| a work package on the `Application Tooling` or `Other` route | none until it lands, then the day it landed, `YYYY.MM.DD-n`; host maintenance takes the infrastructure application's milestones |
| work packages delivered together | the same milestone |
| a decision | none: it routes work |

**The route decides.** A `Production Release`, `Application Tooling` or
`Other` delivery is made at one point in time, so it takes a milestone and a
row in the delivery log (`3.n.1`); the route table in
[`CLAUDE.md`](../../../CLAUDE.md) *Deliveries and releases* gives each route's
branch, milestone and row. A cloud session's own pull request for a Docs and
Programme Tooling change is incidental to its route, which takes no milestone
and no row. Which deliveries need a sub-project issue is 1.2's table in
[*The model, and the four cases that follow from it*](../../../docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it).

## Common mistakes

**Triaging alone outside Claude's triage scope** (*Claude triages alone*).
This is the expensive mistake: check the workstream and the type first.

**Setting a milestone on a folded requirement.** The `folded` label marks a
requirement a project owns now: the project's work package carries the
milestone, and a parent carries none.

**Answering "does it reach users" from `Type of change`.** The answer is
`Route`. `Application Tooling` and `Docs and Programme Tooling` are routes,
and `documentation` and `tooling` are types of change.

## Checks after triage

In the programme's own checkout the paths are `scripts/board/…`.

```bash
programme/scripts/board/board-check.py             # has it done the work its state claims?
programme/scripts/board/board-actions.py           # is it waiting on the owner?
programme/scripts/board/board-actions.py --claude  # is it waiting on Claude?
```

An issue that is triaged and on neither list is the failure to look for: Claude
checks its `Workstream` and its state.
