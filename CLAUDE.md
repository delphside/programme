# The process on one page

Each thing has one owner:

- **A rule that carries a link to a numbered document's section, such as
  `([1.5](…))`**: the rule register, `config/rules/rules.toml`, which fills it
  in here, in that section and in the skills (owner, 2026-12-27). docs/1.5 *The
  rule register* says how to change one.
- **Any other rule**: its numbered document, or this page where none states it.
- **A procedure or a reason**: the numbered documents.
- **An argument**: the issue or the commit.

These `docs/`, `config/` and `scripts/` paths are the programme repository's.

If this page and a document disagree, one of them has a defect: read how they
came apart (the rule on disagreements under *Documentation*), then fix it; do
not work around it. docs/1.2 §1's key terms table defines the terms.

**A Claude Code session on the web** (claude.ai/code) works without the local
session's memory, and with git hooks only where its application's cloud setup
switches them on (Tile Lite Elite's does). It:

- answers questions and comments on issues freely;
- changes things only by branch and pull request, never by pushing to `main`;
- takes `main` into its branch by merge, redoing its edit on `main`'s text
  where both changed it, and has what came out different reviewed again
  (owner, 2026-11-23 and 2026-12-23; docs/1.2 *When `main` moves under a
  branch*);
- folds its branch onto `main` before landing, or rebases one that never took
  `main` in, and force-pushes, with a lease, only a branch of its own (docs/1.2
  *When `main` moves under a branch*);
- merges its own pull request once the required checks pass and its review
  rounds find nothing material, except an application change, which waits for
  the owner's review (docs/1.2 §2.2); a new or changed rule is agreed with him
  in the chat first;
- leaves the local session a note before it finishes, on the issue the work
  concerns or else on the notes issue named in its application's CLAUDE.md,
  read by the local session at its next start.

docs/1.6 records the app it works through.

## Rules that always apply

<!-- rules when: always -->
- **At a process step, consult the document that owns it.** ([1.2](docs/1.2-change-lifecycle.md#what-the-process-is-for))
  - A process question with a choice still open is a `Decision` issue.
  - Claude applies its answer to the one place that part of the process is documented, and the owner closes the issue after he has read the outcome.
  - The process-definition glossary's D1 to D38 are history, and nothing is added to them.
- **The rules serve the project; the project does not serve the rules.** ([1.2](docs/1.2-change-lifecycle.md#what-the-process-is-for))
  - The owner may set any rule aside for a reason: Claude says which, does what he decided and records it on the issue, the delivery-log row or the commit.
  - A rule that is continually set aside suggests a defect in the rule: consider changing it.
- **A change that seems possible is raised quickly, as one or more of four vehicles: a pre-approved change, a `Requirement`, a project or a note in the next weekly digest.** Discussion goes in the issue's comments, and conclusions in its body, kept current. ([1.2](docs/1.2-change-lifecycle.md#where-a-possible-change-goes))
- **Make a tooling change when something first needs it, and raise its requirement at once.** ([1.2](docs/1.2-change-lifecycle.md#make-tooling-changes-when-they-are-first-needed))
- **Documentation, process and tooling changes merge without the owner's review.** ([1.2](docs/1.2-change-lifecycle.md#the-standing-pre-approval-for-process-changes))
  - Only two things about them go to him: a new or changed rule, for his agreement before it lands, and an action or a question that blocks the work.
  - Those go to him in the chat, and are never left in a document, pull request or issue.
  - A change to the application still takes his review.
- **Claude sweeps, the owner reacts: Claude looks across every open item, brings the owner what needs him and moves the rest.** ([1.2](docs/1.2-change-lifecycle.md#224-whose-move-it-is-the-flow-and-the-daily-sweep))
<!-- /rules -->

## Ask the owner

<!-- rules when: ask-the-owner -->
- **An ask the owner has not answered in 2 days goes ahead by *lazy consensus*, and in 1 day while he says he is away.** What always waits for him is the exception, such as a release to a production that people other than the owner use. ([1.7](docs/1.7-roles-and-responsibilities.md#when-the-owner-does-not-answer))
<!-- /rules -->

## Raise or edit an issue

<!-- rules when: raise-or-edit-an-issue -->
- **Before raising an issue, look for a requirement or project that covers the area, and add the change to it.** A new issue is right where the subject is genuinely separate, or where widening a scoped one would reopen it. ([1.2](docs/1.2-change-lifecycle.md#where-a-possible-change-goes))
- **Triage is joint: the owner comments first, and Claude writes the triage comment and sets the fields from his.** ([1.2](docs/1.2-change-lifecycle.md#what-triage-asks))
  - Claude triages alone in Process Definition, Programme Tooling and each application's Delivery Tooling, and for type `tooling` or `documentation` in any workstream.
  - Claude triages a dependency advisory alone too, except whether it can wait, which goes to the owner.
  - What the owner decides, listed in 1.7 *Owner*, goes to him whatever the workstream: for example, a change reaching production, the product and its rules, anything irreversible outside git and a new or changed rule.
- **Whether to do something is a requirement; how to do it is a decision.** An idea not yet agreed is raised as a requirement. ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **Options live in the issue's body, numbered, each saying what it constrains.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **A dependency is declared from both ends, `waits on` in one body and `is needed by` in the other, and as a GitHub dependency link.** `board-check.py` reports a line with no link behind it, within the issue's own repository. ([1.2](docs/1.2-change-lifecycle.md#where-a-dependency-is-recorded))
- **Every checkbox names whose move it is, on the box itself: `- [ ] **owner** — run the browser tests` or `- [ ] **Claude** — write the tests`.** ([1.9](docs/1.9-testing-standards.md#the-test-strategy))
  - An unlabelled box waits on nobody, and `board-check.py` reports it.
  - A check that needs a host a cloud session cannot reach is the local session's: its box reads `- [ ] **Claude** — (WSL) …` from the day it is written, and Claude asks for it on the application's notes issue that day.
<!-- /rules -->

## Record a decision

<!-- rules when: record-a-decision -->
- **A decision is made on the requirement or project it decides, and takes a `Decision` issue of its own only where it spans several or its argument would bury the requirement.** A process question with a choice still open always takes one. ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **A decision is worth an issue only while there is a choice to discuss, while anybody still has to be convinced.** A settled answer takes no issue and no `D` number: it goes to the rule register where the rule is new or already there, otherwise to its owning document and `CLAUDE.md`, with the argument in the commit message. ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **A settled decision is never maintained: when the answer later changes, the document that carries it changes, and its `Decision` issue, where it has one, does not.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **Claude applies a decision in the same commit that marks it answered, or raises an issue and names it in the decision.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **A project's decisions are logged by link, in a *Decisions* table in the project's body.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
  - The owner closes each `Decision` issue after it is applied and he has read the outcome.
  - Where the design states a decision's conclusion, it cites the decision in a footnote.
- **A decision is not a change vehicle; it routes work: it raises a requirement, adds one to a project or updates a project.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
  - It makes a pre-approved change (a document, a small tooling change, a closure) only where no suitable requirement or project exists.
  - It takes no semver, no dated milestone and no row in the delivery log.
<!-- /rules -->

## Plan a project

<!-- rules when: plan-a-project -->
- **Related change goes in one project, so it is designed once, with as little design as possible coordinated across projects.** ([1.2](docs/1.2-change-lifecycle.md#related-change-belongs-in-the-same-project))
  - A different route splits a delivery, not a project.
  - Two projects are right only where deciding one does not constrain the other.
- **A mechanism that several functions share is owned by one workstream, in a delivery project of its own, and the others design to it.** ([1.2](docs/1.2-change-lifecycle.md#the-exception-a-shared-mechanism-is-owned-once-and-designed-to))
  - Every use case is a customer that feeds the project requirements, and each workstream builds its own functionality on top, in its own project.
  - A mechanism that would exist for only one caller belongs to that caller's project.
- **A shared mechanism ships in the same release as its first customers.** It is scoped and designed independently, and scheduled jointly, on its first callers' milestone. ([1.2](docs/1.2-change-lifecycle.md#the-exception-a-shared-mechanism-is-owned-once-and-designed-to))
- **A project owns its requirements: whoever raises it folds its sources into it and closes them.** ([1.2](docs/1.2-change-lifecycle.md#the-project-owns-the-requirements-so-its-sources-are-folded))
- **A project's issue carries seven headings, each holding its content or a link to the document that holds it, never both.** A heading is never absent and never empty. ([1.2](docs/1.2-change-lifecycle.md#2-the-rules))
- **A work package is at most one delivery, and so one route.** ([1.2](docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
  - A delivery may carry several work packages.
  - Building a tool and running it are two packages.
<!-- /rules -->

## Design a project

<!-- rules when: design-a-project -->
- **A project answers its decisions in order: the structure of its documents, then functional requirements, then technical decisions, with delivery planning last.** ([1.2](docs/1.2-change-lifecycle.md#decisions))
- **Non-functional design is four questions, and *none, because…* answers any of them: capacity, failure, limits and timeouts, secrets and access.** ([1.2](docs/1.2-change-lifecycle.md#non-functional-design-is-four-questions))
- **The post-deployment checks have one row per requirement.** ([1.2](docs/1.2-change-lifecycle.md#answering-a-post-deployment-check))
<!-- /rules -->

## Set a field or a milestone

<!-- rules when: set-a-field-or-milestone -->
- **A project moves through the `Project State` field, in the field's own words: `Scope`, `Q3`, `Q2`, `Q1`, `Design and Test Approach`, `Development`, `User testing`, `Deployment`, `Post-deployment`, `Project Closedown`.** Whoever holds a phase moves the project on where no tool does: the design authority at `Scope` and `Design and Test Approach`, the technical lead from `Development` to closing (for a parent, its design authority). ([1.2](docs/1.2-change-lifecycle.md#a-projects-phases-and-who-moves-it-on))
- **The test manager approves the test approach before a project or work package moves to `Development`.** A release's dependency update project is the exception: the test manager approves its template, on each pull request that changes the template. ([1.9](docs/1.9-testing-standards.md#the-test-policy))
- **At each `board-sweep`, Claude proposes moving a workstream's `Q1` project to `Design and Test Approach` where the workstream has none there, and the owner agrees it.** ([1.2](docs/1.2-change-lifecycle.md#222-triage-and-planning-are-separate-steps))
<!-- /rules -->

## Review the week's improvements

<!-- rules when: weekly-review -->
- **A change the weekly review proposes is a fix or an improvement.** ([1.11](docs/1.11-continual-improvement.md#reviewing-the-registers-and-the-digest))
  - A fix cites what went wrong and what it cost the owner, and goes ahead as business as usual or a project, as its type decides.
  - An improvement makes something that works better, and waits for the owner to pick it at the monthly `improvement-review`.
  - A mistake is left to review the first time, and after it recurs is a candidate for an automatic check.
<!-- /rules -->

## Changes

- **A Production Release always takes a branch, a pull request, a semver
  milestone and a row in the delivery log** (docs/1.2 §2.2).
- **Proven and unshipped is the normal state** (delphside/tile-lite-elite#388
  *[Decision]: D55 · Whether a release-route change may reach main before its
  release*). A release change merges to `main` once preview, user testing and
  rehearsal (where the application has them) pass at its branch tip, the owner's
  user test or preview check aside where docs/1.7 lets it merge without them,
  and ships then or later. A release branch is for a release that must stabilise
  while `main` moves on, not for one delivery. An emergency is cut from the
  release currently deployed to production, never from `main`.
- **Otherwise the route decides the branch** (docs/1.2 §2.2):
  - Application Tooling takes one;
  - Docs and Programme Tooling goes straight to `main`, which is what
    pre-approved means;
  - so does a document change, unless it is large enough to be given
    Application Tooling;
  - a cloud session's branch and pull request are incidental to the route.
- **One branch per project at a time, and everything the project touches goes
  on it**, its technical documentation included; a dependency update project
  keeps a branch per update.
- **Programme documents, generic assets and records belong to no project and
  change on `main`** (docs/1.3): the programme's own list and each technical
  profile's `documents` table, as `scripts/board/documents.py` reads them.
- **The pull request body says which part of the project's scope is being
  requested, and what is deliberately left out** (owner, 2026-09-17): the
  review surface, restating nothing the issue or documents hold. Where his
  review is owed (docs/1.2 §2.2), add the owner as reviewer at creation and ask
  in the chat; he approves, and Claude lands it by fast-forward, a project
  branch folded first.
- **Where the owner's review is owed, an approval is of a commit and covers the
  branch's own changes: a new edit of the branch's own returns the pull request
  to him; a merge, rebase or redo bringing in newer text of its base or `main`
  keeps the approval unless it substantially alters those changes; after
  *changes requested*, fix and re-request the review** (owner, 2026-12-17;
  docs/1.2 §3.5).
- **A problem found in testing is fixed on the branch, and the branch is
  retested** (owner, 2026-09-26; docs/1.2 §2.1); one found after the merge
  reopens the package or goes in a later one. A merge moves a Production
  Release package to Deployment, a tooling-route one to Post-deployment.
- **Commits and pull requests say `Refs #N`, never `Closes #N`** (owner,
  2026-10-26; docs/1.2 §2.5): no merge closes an issue, and GitHub's
  auto-close is off (docs/1.6). The deploy settles its milestone; the rest is
  closed by hand.
- **Programme business-as-usual (BAU) work needs no issue**: its commits say
  `Activity: <id>` from docs/1.4's register, and `Initiative: <id>` where there
  is one. BAU is its own triage, so a change that would benefit from a
  project's controls (docs/1.11's table decides), or touches an asset BAU does
  not own, becomes a project, never a requirement.
- **Every commit subject starts with the application's stamp**, from its
  CLAUDE.md, and a space.
- **A commit on a project's branch says `Refs` for the work package it
  delivers**, and need not name the requirements folded into it (docs/1.2
  §2.5). The author rewords one written before its work package was raised,
  ahead of the branch's first test deployment, or of its merge if it has none.
- **Before editing a file another thread might change, a thread checks the
  file with `board-overlap.py` and settles the order with any thread listed;
  with a pull request, it names the file on the `Claims:` line from its first
  push** (owner, 2026-11-23; docs/1.2 *Naming the files a change will
  touch*).
- **Push immediately after committing**: until pushed, a change does not exist.
  Run an unpushed script only to test it.

## Deliveries and releases

- **A *delivery* is a change reaching its users, and every change has one**:
  any update to a programme asset, documents included. A *release* is a new
  version of the application, delivered to production with a new semver.
- **A programme change reaches an application when its pin moves** (owner,
  2026-11-09; docs/1.1, docs/1.2). A Docs and Programme Tooling delivery
  changing anything outside `records/` and `applications/` plans each pin
  move in its steps. Whoever runs a programme tool from an application first
  moves the pin where the programme changed, except on a release branch under
  test or in an emergency.
- **The route decides a delivery's shape** (docs/1.2 §1.0, §1.1):

  | Route | Milestone | Branch and pull request | Delivery log |
  | --- | --- | --- | --- |
  | Docs and Programme Tooling, straight to `main` | none | none, except a web session's own pull request | none |
  | Other, by hand | a date | none | a row |
  | Other, host maintenance | the infrastructure application's date | none | a row in its log |
  | Application Tooling | a date | yes | a row |
  | Production Release | a semver | yes | a row |

- **A milestone marks a delivery made at one point in time** and places it in
  the sequence: the semver where it includes a release, otherwise the day it
  lands, `YYYY.MM.DD-n`, set then and never renamed. **Milestones are only
  semvers and dates, two independent sequences** (owner, 2026-10-26 and
  2026-11-03): a release's semver is fixed when it is made, and a date says
  only when. `pre-approved`, `no-release`, `patch`, `minor` and `major` are
  retired (docs/1.2 §2.15).
- **A change to an application's own asset that reaches the image takes a new
  semver**, being a Production Release; its artefact register (`3.n.2`) lists
  them.
- **`Route` belongs to the artefact, and a delivery has one route.** Work
  touching artefacts with different routes is split into a delivery per route.
- **Documentation riding on a release is a pre-approved add-on**: still one
  delivery under the release's semver, with no milestone, pull request or row
  of its own.
- **A Requirement never carries a milestone.** It delivers by folding into a
  project, whose work package carries the milestone, or straight to `main` with
  none. An application's deploy script can warn about a milestone on a
  requirement.
- **A routine update owes what its route owes, and nothing more** (docs/1.2
  §2.2.1, §2.15):
  - a Production Release bump reaches `main` by pull request, CI its regression
    check, rides the next release and never justifies one;
  - each update is tested for what it changes, on preview and rehearsal (where
    the application has them) at the branch tip, where only a deployed stack
    can show it;
  - host maintenance (a host package, the container runtime, a kernel, a
    reboot, hand-set host configuration) is the infrastructure application's
    delivery, numbered by date; what an application installs on its host (its
    scripts, systemd units and the packages it needs) is its release.
- **A dependency update takes the least ceremony its route allows**:
  - an Application Tooling one takes none: its pull request and commit message
    are the record (owner);
  - a Production Release one, whoever raised it, is a row in the release's
    dependency update project (`#N Dependency updates for the next release`,
    renamed for its semver at the release build), with no project of its own
    (owner, 2026-11-04 and 2026-12-18);
  - a host change the owner decides on is host maintenance.
- **Every delivery is one or more work packages**, each carried by a
  sub-project or by the parent (docs/1.2 §1.1). Packages sharing a milestone
  are delivered together, a grouping with no issue of its own. A parent lists
  what it delivers, each row naming the packages that share a milestone or
  saying straight to main.
- **A project that is one package is its own work package; otherwise every
  package in a milestoned delivery has a sub-project.** A delivery with no
  milestone may have one for its steps, tests or checks (docs/1.2).
- **A work package is titled `#N WP A Del 1 of 2: what it delivers`, a parent
  `#N MAIN PROJECT: what it is`** (docs/1.2 *Naming*). The counts are kept
  though they go stale; nothing checks them yet.
- **The parent owns the requirements, the design and the documents**; a work
  package links to them and owns its artefacts, test approach and
  post-deployment checks.
- **A parent with sub-projects carries no milestone and no Route**; settling a
  milestone leaves it out, and `board-check.py` reports a Route on one.
- **The parent runs Scope, the queue and Design and Test Approach, then
  stops**, reaching Post-deployment only for a requirement no single delivery
  satisfies, and Project Closedown to close.
- **A release is made once, at the end of regression; deploying it is choosing
  a version.** Making it, once the test manager has checked the regression
  results and the owner judges rehearsal passed (Claude, for an application
  only he uses: docs/1.7), checks the milestone, writes its record, tags the
  version and bumps `main` to the next patch; a deploy checks only the
  release's validity, its record, the schema and a smoke test (docs/1.2 *Making
  a release, then deploying it*).
- **A release milestone is a shipping list**: move out what is not shipping
  before the release is made (docs/1.2 §2.5).
- **A change merged after the build for *rehearse the release* started waits
  for the next release** (owner, 2026-11-18; docs/1.2 *Scheduling a release*):
  - it joins this release only for a good reason the owner accepts, and the
    regression then runs again;
  - a change that cannot wait for the next release is an emergency.
- **A change freeze holds a repository's `main` while a release candidate's
  branch runs its landing tests**, declared and lifted by the release manager
  (owner, 2026-12-23; docs/1.2 *When `main` moves under a branch*): a release
  works with the commit its tests ran, which need not be `main`'s tip, so a
  change the release does not use may still land, and the tested commit then
  joins `main` by one merge commit.
- **After deploying, run the application's verification and trust its exit
  status**, not its output; its CLAUDE.md names it and what a deploy does.
- **A change to production is the owner's to run, except a release and its
  deploy of an application only he uses (docs/1.7); either may read it, Claude
  by default** (owner, 2026-09-21, 2026-11-18 and 2026-12-20). Claude asks him
  for a change, or a read it cannot reach, and works from what comes back:
  - a change (a deploy, a database write, a restart, a configuration change):
    the owner's, except as above;
  - a read (the deployed version and commit, an admin listing, a database
    query, a log dump): Claude's where it can reach production, the owner's
    whenever he chooses;
  - copying production's data into a closed-access rehearsal, where technical
    testing or a deployment rehearsal needs it: Claude's; elsewhere: the
    owner's, as it changes who can see it.

## Tests, checks and agents

- **Reading jobs with a defined file set, and a work package's change, go to an
  agent; triage, decisions and anything touching production stay with Claude.**
  An agent runs on the model its file sets; a review runs in rounds until one
  finds nothing material (owner, 2026-10-14; docs/1.1, which also says what owes
  no rounds). A document change is reviewed against docs/1.5 by
  `document-reviewer-reader` and `document-reviewer-truth`, and a pull request
  carrying code by `change-reviewer`, whoever wrote the code.
- **Test conditions derive from stated rules, not from the code**: an
  application's in its documents, the programme tooling's in the numbered ones.
- **A gate refuses and work stops; a check reports and a person decides.** A
  new check is shown to fail before it ships.

## Documentation

<!-- rules when: write-a-document -->
- **A fact is stated in the document that owns its subject, and every other mention links there.** A rule that the rule register holds is changed there alone, and the register fills each place that states it. ([1.5](docs/1.5-writing-documents.md#one-fact-one-home))
- **Each numbered document covers one scope, set by its number, and says what is true now with at most a line of reason.** ([1.5](docs/1.5-writing-documents.md#each-range-covers-one-scope))
  - History, argument and quotations go in the issue or the commit.
  - Evidence that would be costly to acquire again, such as a measurement or a negative result, stays in the document.
- **Where two documents disagree, or a document and the code, read the commit history for how the disagreement came about before resolving it.** ([1.5](docs/1.5-writing-documents.md#where-documents-or-code-disagree))
- **Every setting an application has is listed in its configuration reference, (3+n).4.1.** ([1.5](docs/1.5-writing-documents.md#where-an-applications-settings-are-listed))
  - Deployment settings (addresses, keys, hosts) are environment variables.
  - Product settings (defaults, rate limits, retention, time limits) are in one code module per area.
- **When something changes, change the document, and never edit a closed issue to agree with it.** ([1.2](docs/1.2-change-lifecycle.md#the-documents-live-the-issues-expire))
  - A closed issue is never cited as a rule's authority.
  - A line added to a closed issue as it is superseded, pointing at what replaced it, is a record and is allowed.
- **A change document lives in its parent project's folder, under its application's `3.n.7-changes/` or the programme's `records/2.5-changes/`.** A work package has no folder of its own. ([1.2](docs/1.2-change-lifecycle.md#which-document-goes-where))
- **A report the programme produces on a cadence is one file per period, in a folder named for the report, and the next one does not supersede it.** ([1.2](docs/1.2-change-lifecycle.md#which-document-goes-where))
  - The weekly digest is the exception: each period has a page and its companion file.
  - A report may be regenerated until the owner has reviewed it, and is afterwards corrected but never reworked.
- **Templates live together in `docs/templates/`, each linked from the numbered document that owns the rule it serves.** ([1.5](docs/1.5-writing-documents.md#templates))
  - A template carries the form and no argument.
  - GitHub's issue and pull request forms stay in `.github/`, where it reads them.
- **Look up the industry's word before inventing one, and look inside the standard already adopted: ITIL, where it has the practice.** ([1.2](docs/1.2-change-lifecycle.md#look-it-up-before-naming-it))
  - Take the standard's term and shape, and leave ceremony that needs more people than the programme has.
  - The document that adopts an answer says which practice it came from.
- **Before naming anything, read the adopted standard's own list of terms, including its supplementary parts, then one neighbouring standard's.** *We named it ourselves* is never the reason to keep a name: one that only this repository knows costs every future reader. ([1.2](docs/1.2-change-lifecycle.md#look-it-up-before-naming-it))
<!-- /rules -->

## The name of an issue or pull request

<!-- rules when: name-an-issue -->
- **An issue or pull request is named by its number and its title, as `#N *title*`, wherever Claude names one.** ([1.5](docs/1.5-writing-documents.md#how-an-issue-or-pull-request-is-named))
  - A commit body uses `#N "title"`; a commit subject or pull request title stays as it is.
  - Another repository's number, and any in the chat, takes its repository: `delphside/programme#N`.
  - A project's or work package's title drops its own leading `#N`.
  - A line the tooling reads keeps its parsed form: a `Refs #N` trailer takes no title, and a dependency is one line, `**waits on #N** *title*: why` or `**is needed by #N** *title*: why`, its repository first where another's.
  - Text written before 2026-11-16 takes the form when next edited; records, closed issues and posted comments stay as they are.
<!-- /rules -->

## Where the detail is

| For | Read |
| --- | --- |
| the lifecycle | docs/1.2 |
| programme, application and workstreams | docs/1.3 |
| roles and who decides | docs/1.7 |
| the service desk | docs/1.8 |
| the test policy | docs/1.9 |
| how code is built | docs/1.10 |
| activities, the digest, improvement registers | docs/1.4, docs/1.11; records/2.7 |
| classifying a change, and routes | docs/1.2 §2.15 |
| artefacts outside git | each application's 3.n.2; docs/1.6 for GitHub's |
| issue fields and the strings tooling reads | docs/1.6 |
| every tool, agents and reviews | docs/1.1 |
| daily state | `scripts/board/`'s `board-inbox.py`, `board-status.py`, `board-actions.py` |
| where a fact belongs | the root README's layout; the change-a-document skill |
| how a document is written | docs/1.5 |
| raising or retitling an issue | the triage skill |
| raising a project or work package | the raise-project skill, loaded first |
