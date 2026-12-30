---
name: raise-project
description: "Raise a project issue with the seven headings, set its fields and fold the requirements it takes. Use when a project is being raised, or a requirement is being converted into one."
---

# Raise a project

<!-- rules when: plan-a-project -->
- **Related change goes in one project, so it is designed once, with as little design as possible coordinated across projects.** ([1.2](../../../docs/1.2-change-lifecycle.md#related-change-belongs-in-the-same-project))
  - A different route splits a delivery, not a project.
  - Two projects are right only where deciding one does not constrain the other.
- **A mechanism that several functions share is owned by one workstream, in a delivery project of its own, and the others design to it.** ([1.2](../../../docs/1.2-change-lifecycle.md#the-exception-a-shared-mechanism-is-owned-once-and-designed-to))
  - Every use case is a customer that feeds the project requirements, and each workstream builds its own functionality on top, in its own project.
  - A mechanism that would exist for only one caller belongs to that caller's project.
- **A shared mechanism ships in the same release as its first customers.** It is scoped and designed independently, and scheduled jointly, on its first callers' milestone. ([1.2](../../../docs/1.2-change-lifecycle.md#the-exception-a-shared-mechanism-is-owned-once-and-designed-to))
- **A project owns its requirements: whoever raises it folds its sources into it and closes them.** ([1.2](../../../docs/1.2-change-lifecycle.md#the-project-owns-the-requirements-so-its-sources-are-folded))
- **A project's issue carries seven headings, each holding its content or a link to the document that holds it, never both.** A heading is never absent and never empty. ([1.2](../../../docs/1.2-change-lifecycle.md#2-the-rules))
- **A work package is at most one delivery, and so one route.** ([1.2](../../../docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
  - A delivery may carry several work packages.
  - Building a tool and running it are two packages.
- **`Route` belongs to the artefact, and a delivery has one route.** Work touching artefacts with different routes is split into a delivery per route. ([1.2](../../../docs/1.2-change-lifecycle.md#route))
- **Every delivery is one or more work packages, each carried by a sub-project or by the parent.** ([1.2](../../../docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
  - Packages that share a milestone are delivered together, a grouping with no issue of its own.
  - A parent lists what it delivers, and each row names the packages that share a milestone or says straight to `main`.
- **A project that is one package is its own work package; otherwise every package in a milestoned delivery has a sub-project.** A package in a delivery with no milestone may have one, for its steps, tests or checks. ([1.2](../../../docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
- **A work package is titled `#N WP A Del 1 of 2: what it delivers`, and a parent `#N MAIN PROJECT: what it is`.** The counts are kept though they go stale, and nothing checks them yet. ([1.2](../../../docs/1.2-change-lifecycle.md#naming))
- **The parent owns the requirements, the design and the documents.** A work package links to them, and owns its artefacts, test approach and post-deployment checks. ([1.2](../../../docs/1.2-change-lifecycle.md#what-each-owns))
<!-- /rules -->

**What goes in the project is a judgement**, made by these rules and
[1.2](../../../docs/1.2-change-lifecycle.md) and agreed with the owner. This
skill holds the mechanics, in this order:

1. agree the grouping ([*Agree before raising*](#agree-before-raising));
2. write the body ([*Write the body*](#write-the-body));
3. create the issue ([*Create the issue*](#create-the-issue));
4. set its fields ([*Set the fields*](#set-the-fields));
5. fold its requirements
   ([*Fold the requirements it takes*](#fold-the-requirements-it-takes));
6. regenerate the *context header* (the generated block at the top of an
   issue) and check ([*Regenerate and check*](#regenerate-and-check)).

## Agree before raising

**Triage comes first**, by
[1.2 *What triage asks*](../../../docs/1.2-change-lifecycle.md#what-triage-asks).
Where triage is joint and the grouping has not been agreed, ask the owner.
Raising a project folds and closes requirements, which is hard to reverse.

**Straight to project is allowed** when the change certainly needs doing and how
it is grouped or split into projects is decided: no requirement needs raising
first.

**Converting a requirement** is raising the project and folding the requirement
into it, as in [*Fold the requirements it takes*](#fold-the-requirements-it-takes).
Its body is never rewritten into the project's
([1.2 §2.11](../../../docs/1.2-change-lifecycle.md#211-what-a-project-is)), and
it keeps its type.

## The seven headings

A project with no parent and no sub-projects is a *standalone project*, which
carries all seven and a `Route`. A parent and a work package owe different
headings:

| Heading | Parent | Work package |
| --- | --- | --- |
| Requirements | owns | links |
| Design | owns | links, adding only what is its own |
| Non-functional design | owns | answers, or points at the parent's |
| Test approach | points at its packages' | owns |
| Dependencies and related work | owns | links |
| Deliveries | owns the list, each row a sub-project or straight to `main`, and points at each package for its subsection | owns its delivery's subsection: the artefacts by route, then the steps |
| Post-deployment checks | only for a requirement no single delivery satisfies | owns, because a check is answered per delivery |

`board-check.py` asks each for what it owes, telling them apart by the parent
link. The body follows this template:

```markdown
Raised from: <source>

## Requirements

**Source requirements**: #NNN *title*, #NNN *title*.

| | From | |
| --- | --- | --- |
| R1 | #NNN *title* | what must be true when this is done |

## Design

## Non-functional design

Capacity, failure, limits and timeouts, secrets and access: each answered, or
*none, because…*. A limit says where its number came from.

## Test approach

### Functional user tests — Preview

- [ ] **owner** —

### Technical tests — Rehearsal

- [ ] **Claude** —

## Dependencies and related work

- **waits on #NNN** *title*: why
- **is needed by #NNN** *title*: why

## Deliveries

| # | What it delivers | Route | Milestone | Work package or steps |
| --- | --- | --- | --- | --- |

### Delivery 1 — <what it delivers>

| Route | In this delivery | Artefacts | Branch | Pull request |
| --- | --- | --- | --- | --- |
| **Production Release** | yes/no | | **always yes** | **always yes** |
| **Application Tooling** | yes/no | | yes | yes |
| **Docs and Programme Tooling** | yes/no | | | |
| **Other** | yes/no | | | |

Steps: the runbook, in order, after the table.

## Post-deployment checks against requirements

| Requirement | How the check is done | |
| --- | --- | --- |
```

The Deliveries subsections follow
[1.2 *Deliveries: one subsection per delivery, a table per subsection*](../../../docs/1.2-change-lifecycle.md#deliveries-one-subsection-per-delivery-a-table-per-subsection).
A Docs and Programme Tooling delivery says whether each application's pin
moves, and where one does, ends with the move.
A delivery's steps live in one place: the subsection of the work package that
carries it, or the parent's where the project has no sub-project
([1.2 §2.14](../../../docs/1.2-change-lifecycle.md#214-the-delivery-runbook)).

Each `waits on` and `is needed by` is also set as a GitHub dependency link,
on the waiting issue, blocked by the other: GraphQL `addBlockedBy`, or REST
with the blocking issue's `id`:

```bash
gh api -X POST repos/$REPO/issues/N/dependencies/blocked_by -F issue_id=<id>
```

One link serves both ends, and the context header shows the links.
`board-check.py` reads only the *Dependencies and related work* section.

The two test headings are written exactly as the template has them, because the
tooling finds them by name, whatever an application calls its preview
environment. The one exception is a dependency update project for an
application with no rehearsal environment, which writes *none* after the dash
in the technical heading
([1.2 §2.2.1](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates)).
Write *None.* under a heading that does not apply, and keep the heading. What
each heading holds, and how a post-deployment check is answered, is in
[1.2 §2](../../../docs/1.2-change-lifecycle.md#2-the-rules).

**After an option is chosen, only it stays in the body**, and the reasoning goes
in a comment.

## Source requirements

| | Is | Changes when |
| --- | --- | --- |
| *Source requirements* | the issues this project took, by number and title | a requirement moves in or out |
| the *Requirements table* | R1…Rn, what must be true when this is done | scoping merges, splits or drops them |

- The source list matches the `Requirement` sub-issues exactly. The `From`
  column says which source produced an R, and goes incomplete when scoping
  merges or drops one.
- The source list holds requirements only, because nothing folds a decision;
  name a decision in the `From` column of the rows it produced.
- A project raised directly keeps the line and says
  `none: raised directly as a project, so R1 and R2 are its own`. Without the
  line, a project raised directly cannot be told from one whose sources were
  forgotten.
- A requirement parented here but not listed, or listed but parented elsewhere,
  is a defect: it sits under a project whose body does not claim it. Re-parent
  it, or list it.

## Work packages

A work package is carried by a sub-project or by the parent, and a milestone is
what groups packages that go live together
([1.2 §1.1](../../../docs/1.2-change-lifecycle.md#11-what-a-milestone-says)).
Whether a delivery needs a sub-project is
[1.2 *The model, and the four cases that follow from it*](../../../docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it).
Case A, one package, is the common shape and takes none.

## Naming

The forms, and what `WP A`, `Del 1 of 2` and `pt 1 of 2` mean, are in
[1.2 *Naming*](../../../docs/1.2-change-lifecycle.md#naming). A release's
dependency update project is created from
[`dependency-update-project.md`](../../../docs/templates/dependency-update-project.md).

**A branch is named `<N>-…` for the work package's number, not the parent's**,
and its commits name the work package, `Delivers` where one lands it finished
and `Refs` otherwise, as
[1.2 §2.5](../../../docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production)
sets out. Splitting a project that already has a branch means renaming the
branch to the package it now carries before the next commit, or
`board-status.py` reports the package *not started* after it has merged.

## Write the body

**The body carries a `Raised from: <source>` line**, written at its top
([1.2 §2.17](../../../docs/1.2-change-lifecycle.md#217-triage-what-happens-to-an-issue-when-it-is-raised)
says what a source is); `board-check.py` reports a new issue without it.

**An issue body takes one paragraph per line, however long.** GitHub renders a
single newline in an issue body as a line break, so a wrapped paragraph comes
out ragged. Headings, table rows, list items, block quotes and fenced code keep
their own lines.

## Create the issue

Write the body to a file and pass the file, never `--body`: the shell evaluates
the backticks in a body passed inline, and silently swallows whole spans.

**Set the type at creation**, so no window exists in which the issue is
untyped. The cloud session's `gh` 2.89.0 refuses `gh issue create --type`, so
the main path is the REST create, which takes the type by name and keeps the
issue's number and node ID in `NUM` and `PID`:

```bash
# The application's repository, from its programme profile (3.n.6, identity table).
REPO=$(programme/scripts/board/board-profile.py get profile.identity.repository)   # owner/name
IFS=$'\t' read -r NUM PID < <(gh api -X POST "repos/$REPO/issues" -f title="..." \
  -F body=@/tmp/body.md -f type=Project --jq '[.number,.node_id]|@tsv')
```

In the programme's own checkout, set `REPO=delphside/programme`
(`programme.repository` in `config/programme.toml`) instead of reading it from
the profile.

Use `-f type=Requirement` for a requirement. Where `gh` has `--type`, this
does the same:

```bash
gh issue create -R "$REPO" --type Project --title "..." --body-file /tmp/body.md
```

`board-check.py` treats an untyped issue as a requirement and reports it as
untyped, but an ad-hoc filter on type (a `jq select`, say) drops it silently.

## Set the fields

| New issue | Fields | Stage |
| --- | --- | --- |
| a requirement | none beyond its stage | `Requirement State` `Triage` |
| a project | `Workstream`, `Type of change`, `Effort`, `Priority` | `Project State` `Scope` |
| a work package or standalone project | those, and `Route`, the route of its delivery | `Project State` `Scope` |
| a parent | those, never `Route` | `Project State` `Scope` |
| a release's dependency update project | the fields [1.2 §2.2.1](../../../docs/1.2-change-lifecycle.md#221-business-as-usual-updates) lists | the stage it lists |

**Set the stage in the same call as the rest.** `board-check.py` reports a
requirement with no stage, and an unset `Requirement State` is read as
`Triage`, so a requirement left without one hides in that state.

**In a cloud session, REST sets a field by its option name.** For example:

```bash
gh api -X POST "repos/$REPO/issues/$NUM/issue-field-values" --input - <<'JSON'
{"issue_field_values":[
  {"field_id":46162136,"value":"Scope"},
  {"field_id":46217763,"value":"<workstream>"}
]}
JSON
```

The REST field IDs are numbers. `Project State`, `Workstream`,
`Requirement State` and `Route` are in `[flow.field_ids]` of
`config/programme.toml`; the others are:

| Field | REST ID |
| --- | --- |
| `Priority` | 46090971 |
| `Type of change` | 46117082 |
| `Effort` | 46090974 |

Read the ID of any other field from an issue that holds it:

```bash
gh api repos/$REPO/issues/N/issue-field-values
```

**In the local session, four GraphQL mutations set fields and the type**, each
on the issue's node ID (`$PID`, from the create, or the `node_id` of
`repos/$REPO/issues/N`):

| Mutation | Use it to | Input shape |
| --- | --- | --- |
| `setIssueFieldValue` | set several fields at once | `issueFields:[{fieldId:"…",singleSelectOptionId:"…"}]`, a list |
| `updateIssueFieldValue` | set one field | `issueField:{fieldId:"…",singleSelectOptionId:"…"}`, nested; `fieldId` at the top level is rejected |
| `deleteIssueFieldValue` | clear a field | `fieldId:"…"` directly; `clearIssueFieldValue` does not exist |
| `updateIssue` | change the type of an existing issue | `issueTypeId:"…"` |

```bash
gh api graphql -f query='mutation($i:ID!){setIssueFieldValue(input:{issueId:$i,issueFields:[
  {fieldId:"<field>",singleSelectOptionId:"<option>"}
]}){issue{number}}}' -f i="$PID"
```

The singular `createIssueFieldValue` refuses when a value already exists. When a
mutation is rejected, read its input type:

```bash
gh api graphql -f query='{__type(name:"IssueFieldCreateOrUpdateInput"){inputFields{name}}}'
```

**The IDs in the following tables are a cache and can go stale.** If one is
rejected, re-read them at organisation level, as `scripts/board/sources.py`
does:

```bash
gh api graphql -f query='{organization(login:"'"${REPO%/*}"'"){issueFields(first:50){nodes{... on IssueFieldSingleSelect{id name options{id name}}}}}}'
```

| Type | ID |
| --- | --- |
| Requirement | `IT_kwDOEyOvmc4yo-D-` |
| Project | `IT_kwDOEyOvmc4yo-D_` |

| Field or option | ID |
| --- | --- |
| `Workstream` | `IFSS_kgDOAsE6Iw` |
| … Process Definition | `IFSSO_kgDOBNJpTg` |
| … Programme Tooling | `IFSSO_kgDOBP3fBQ` |
| … Operations & Infrastructure | `IFSSO_kgDOBNJpTA` |
| … Capacity & Performance | `IFSSO_kgDOBNJpSw` |
| … TLE: Application Architecture | `IFSSO_kgDOBNJpRg` |
| … TLE: Delivery Tooling | `IFSSO_kgDOBNJpTQ` |
| … TLE: Security & Access | `IFSSO_kgDOBNJpSg` |
| … TLE: Client | `IFSSO_kgDOBNJpSA` |
| … TLE: Client Distribution | `IFSSO_kgDOBNJpSQ` |
| … TLE: Game Rules | `IFSSO_kgDOBNQ2zQ` |
| … TLE: Engine Player | `IFSSO_kgDOBNJpRw` |
| … DP: Application Architecture | `IFSSO_kgDOBRoupw` |
| … DP: Market Analysis | `IFSSO_kgDOBRouqA` |
| … DP: Client | `IFSSO_kgDOBRouqQ` |
| … DP: Delivery Tooling | `IFSSO_kgDOBRovkQ` |
| `Type of change` | `IFSS_kgDOAr-w2g` |
| … documentation | `IFSSO_kgDOBM-znA` |
| … tooling | `IFSSO_kgDOBM-zng` |
| … bug | `IFSSO_kgDOBM-zmA` |
| … cosmetic | `IFSSO_kgDOBM-zmw` |
| … functional | `IFSSO_kgDOBM-zmQ` |
| `Route` | `IFSS_kgDOAsQ80g` |
| … Production Release | `IFSSO_kgDOBNeykw` |
| … Application Tooling | `IFSSO_kgDOBPfgTQ` |
| … Docs and Programme Tooling | `IFSSO_kgDOBPfgTg` |
| … `DEPRECATED Repository Change` (never set) | `IFSSO_kgDOBNeylA` |
| … Other | `IFSSO_kgDOBNeylg` |
| `Priority` | `IFSS_kgDOAr9K2w` |
| … Urgent | `IFSSO_kgDOBM8AMw` |
| … High | `IFSSO_kgDOBM8ANA` |
| … Medium | `IFSSO_kgDOBM8ANQ` |
| … Low | `IFSSO_kgDOBM8ANg` |
| `Effort` | `IFSS_kgDOAr9K3g` |
| … High | `IFSSO_kgDOBM-0yw` |
| … Medium | `IFSSO_kgDOBM-0zA` |
| … Low | `IFSSO_kgDOBM-0zw` |
| `Requirement State` | `IFSS_kgDOAsC7CA` |
| … Triage | `IFSSO_kgDOBNJ-sg` |
| … Scope, Options and Dependencies | `IFSSO_kgDOBNJ-sw` |
| … On Hold | `IFSSO_kgDOBNQ6Fg` |
| … Ready for Project | `IFSSO_kgDOBNJ-tA` |
| … Candidate Project 1 | `IFSSO_kgDOBNJ9nA` |
| … Candidate Project 2 | `IFSSO_kgDOBNJ9nQ` |
| … Candidate Project 3 | `IFSSO_kgDOBNJ9ng` |
| `Project State` | `IFSS_kgDOAsBg2A` |
| … Scope | `IFSSO_kgDOBNDpUw` |
| … Q3 | `IFSSO_kgDOBNUxFg` |
| … Q2 | `IFSSO_kgDOBNUxFw` |
| … Q1 | `IFSSO_kgDOBNUxGA` |
| … Design and Test Approach | `IFSSO_kgDOBNUxGQ` |
| … Development | `IFSSO_kgDOBNDpVA` |
| … User testing | `IFSSO_kgDOBNDpVQ` |
| … Deployment | `IFSSO_kgDOBNDpVg` |
| … Post-deployment | `IFSSO_kgDOBNDpVw` |
| … Project Closedown | `IFSSO_kgDOBNU2qA` |

The cache leaves out these options:

- `non-functional`, of `Type of change`;
- the programme's own `Delivery Tooling` workstream;
- Advent of Code's workstreams, `AOC: Solutions` and `AOC: Delivery Tooling`.

Name them in the REST call, or read their IDs with the organisation-level
query earlier in this section.

After setting `Project State`, read the issue back: the IDs of `Deployment` and
`Development` differ in one character and are easily confused.

## Fold the requirements it takes

Requirements only: a `Project` absorbed into another follows
[*Move requirements between projects*](#move-requirements-between-projects).
For each requirement, in order:

1. Copy its content into the project.
2. Make it a sub-issue of the project.
3. Label it `folded`.
4. Close it as `completed` with a comment naming the project.
5. Remove its milestone, if it has one: a folded requirement carries none.

```bash
gh api graphql -f query='mutation($p:ID!,$c:ID!){addSubIssue(input:{issueId:$p,subIssueId:$c}){issue{number}}}' -f p="$PID" -f c="$CID"
gh issue edit NNN -R "$REPO" --add-label folded
gh issue close NNN -R "$REPO" --reason completed --comment "Folded into #$NUM *<title>*, which owns this requirement from here."
gh issue edit NNN -R "$REPO" --remove-milestone
```

`$PID` is the project's node ID, from the create, and `$CID` the requirement's,
read as `node_id` from `repos/$REPO/issues/NNN`. Where GraphQL is refused
(`gh issue edit` and `gh issue close` use it too), REST does each step. The
sub-issue call takes the requirement's numeric issue ID, the `id` of
`repos/$REPO/issues/NNN`:

```bash
gh api -X POST repos/$REPO/issues/$NUM/sub_issues -F sub_issue_id=<id>
gh api -X POST repos/$REPO/issues/NNN/labels -f 'labels[]=folded'
gh api -X POST repos/$REPO/issues/NNN/comments -f body="Folded into #$NUM *<title>*, which owns this requirement from here."
gh api -X PATCH repos/$REPO/issues/NNN -f state=closed -f state_reason=completed
gh api -X PATCH repos/$REPO/issues/NNN -F milestone=null
```

## Move requirements between projects

A requirement is folded into the project that takes it, once; nothing else is
folded. It can move on afterwards, from one project to another. Document the
move in both projects: the receiving one names the source (`#NNN *title*`, so
the trail survives), the losing one records that it has gone and where.

Move the sub-issue link with it, using `replaceParent:true` (REST:
`-F replace_parent=true` on the `sub_issues` call), or the requirement sits
under a project whose body no longer claims it:

```bash
gh api graphql -f query='mutation($p:ID!,$c:ID!){addSubIssue(input:{issueId:$p,subIssueId:$c,replaceParent:true}){issue{number}}}' -f p="$PID" -f c="$CID"
```

A project whose requirements have all moved out owns nothing and is closed.
Say in the comment which projects took what, and pick the close reason that
fits: *duplicate* where it was the same work seen twice, *not planned*
otherwise.

Two things must not happen to an absorbed project:

| Not this | Why |
| --- | --- |
| `addSubIssue` on the project itself | a `Project` sub-issue means a work package: `board-check.py` then asks the absorbing project for a parent's obligations and the absorbed one for a work package's |
| the `folded` label, and closing as `completed` | `folded` marks a requirement, and nothing was completed |

## Regenerate and check

```bash
programme/scripts/board/board-context.py --write N    # the context header, for N's whole family
programme/scripts/board/board-check.py                # has it done what its phase claims?
programme/scripts/board/roadmap-diagram.py --write    # only where the profile sets documents.roadmap
```

In the programme's own checkout the scripts are `scripts/board/…`.

**Set the facts and regenerate the context header.** It is generated from the
family's fields, milestones, pull requests and dependency links, and rewritten
whole, so a hand edit inside its markers is lost.

Where the profile sets `documents.roadmap` (Tile Lite Elite's `docs/4.1.5`),
commit the regenerated roadmap: the diagram is derived, and a stale copy is
wrong.

## Where a project's documentation is committed

Documentation for a project belongs on `main` unless the project has a branch;
programme documents and records always go on `main`. Check the branch before
committing.
