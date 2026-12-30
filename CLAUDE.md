# The process on one page

Each thing has one owner:

- **A rule on this page**: the rule register, `config/rules/rules.toml`, which
  fills it in here, in the numbered document's section that the rule links to
  and in the skills (owner, 2026-12-27). docs/1.5 *The rule register* says how
  to change one.
- **A rule that only a numbered document states**: that document.
- **A procedure or a reason**: the numbered documents.
- **An argument**: the issue or the commit.

These `docs/`, `config/` and `scripts/` paths are the programme repository's.

If this page and a document disagree, one of them has a defect: read how they
came apart (the rule on disagreements under *Write a document*), then fix it; do
not work around it. docs/1.2 §1's key terms table defines the terms.

A *cloud session* is a Claude Code session on the web (claude.ai/code), and
docs/1.6 records the app it works through. It works without the local session's
memory, and with git hooks only where its application's cloud setup switches
them on (Tile Lite Elite's does).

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
- **A cloud session answers questions and comments on issues freely.** ([1.2](docs/1.2-change-lifecycle.md#a-session-that-cannot-push-to-main))
- **A *delivery* is a change reaching its users, and every change has one; a *release* is a new version of the application, delivered to production with a new semver.** Any update to a programme asset is a delivery, documents included. ([1.2](docs/1.2-change-lifecycle.md#what-counts-as-a-delivery))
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
- **A decision is worth an issue only while there is a choice to discuss, while anybody still has to be convinced.** A settled answer takes no issue and no `D` number: it goes to the rule register where the rule is new or already there, otherwise to its owning document, with the argument in the commit message. ([1.2](docs/1.2-change-lifecycle.md#decisions))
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
- **`Route` belongs to the artefact, and a delivery has one route.** Work touching artefacts with different routes is split into a delivery per route. ([1.2](docs/1.2-change-lifecycle.md#route))
- **Every delivery is one or more work packages, each carried by a sub-project or by the parent.** ([1.2](docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
  - Packages that share a milestone are delivered together, a grouping with no issue of its own.
  - A parent lists what it delivers, and each row names the packages that share a milestone or says straight to `main`.
- **A project that is one package is its own work package; otherwise every package in a milestoned delivery has a sub-project.** A package in a delivery with no milestone may have one, for its steps, tests or checks. ([1.2](docs/1.2-change-lifecycle.md#the-model-and-the-four-cases-that-follow-from-it))
- **A work package is titled `#N WP A Del 1 of 2: what it delivers`, and a parent `#N MAIN PROJECT: what it is`.** The counts are kept though they go stale, and nothing checks them yet. ([1.2](docs/1.2-change-lifecycle.md#naming))
- **The parent owns the requirements, the design and the documents.** A work package links to them, and owns its artefacts, test approach and post-deployment checks. ([1.2](docs/1.2-change-lifecycle.md#what-each-owns))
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
- **The merge that delivers a work package moves a Production Release one to `Deployment`, and one on a tooling route to `Post-deployment`.** ([1.2](docs/1.2-change-lifecycle.md#a-problem-found-before-the-merge-and-one-found-after))
- **A milestone marks a delivery made at one point in time: the semver where it includes a release, otherwise the day it lands, `YYYY.MM.DD-n`.** ([1.2](docs/1.2-change-lifecycle.md#11-what-a-milestone-says))
  - A release not yet made has the milestone of its planned release, `plan-N`.
  - A date is set on the day the delivery lands and never renamed.
  - Semvers and dates are independent sequences: a release's semver is fixed when the release is made, and a date says only when.
  - No other kind of milestone is used: `pre-approved`, `no-release`, `patch`, `minor` and `major` are retired.
- **A planned release lists the work packages it should ship, under a name of its own, `plan-N`, and no semver.** ([1.2](docs/1.2-change-lifecycle.md#11-what-a-milestone-says))
  - Several can be open at once, and a number is never used again.
  - A project adds, moves or removes its packages at any time until the release is made, packages raised during development included.
  - Only Production Release packages go in one.
- **A requirement never carries a milestone.** It delivers by folding into a project, whose work package carries the milestone, or straight to `main` with none. ([1.2](docs/1.2-change-lifecycle.md#11-what-a-milestone-says))
- **A parent with sub-projects carries no milestone and no `Route`.** Settling a milestone leaves a parent out, and `board-check.py` reports a `Route` on one. ([1.2](docs/1.2-change-lifecycle.md#why-the-parent-carries-no-delivery-fields))
- **A parent runs `Scope`, the queue and `Design and Test Approach`, then stops.** It reaches `Post-deployment` only for a requirement no single delivery satisfies, and `Project Closedown` to close. ([1.2](docs/1.2-change-lifecycle.md#the-parents-lifecycle-is-shorter))
<!-- /rules -->

## Review the week's improvements

<!-- rules when: weekly-review -->
- **A change the weekly review proposes is a fix or an improvement.** ([1.11](docs/1.11-continual-improvement.md#reviewing-the-registers-and-the-digest))
  - A fix cites what went wrong and what it cost the owner, and goes ahead as business as usual or a project, as its type decides.
  - An improvement makes something that works better, and waits for the owner to pick it at the monthly `improvement-review`.
  - A mistake is left to review the first time, and after it recurs is a candidate for an automatic check.
<!-- /rules -->

## Edit a file, branch or push

<!-- rules when: branch-or-push -->
- **A cloud session changes things only by branch and pull request, never by pushing to `main`.** ([1.2](docs/1.2-change-lifecycle.md#a-session-that-cannot-push-to-main))
- **A document changed on its own goes straight to `main`, unless it is an application document whose change is large enough to be given the Application Tooling route.** A cloud session's branch and pull request are incidental to the route. ([1.2](docs/1.2-change-lifecycle.md#22-when-to-branch-and-what-pre-approved-means))
- **A project has one branch at a time, and everything the project touches goes on it, its technical documentation included.** A dependency update project keeps a branch per update. ([1.2](docs/1.2-change-lifecycle.md#212-a-branch-belongs-to-a-project))
- **Programme documents, generic assets and records belong to no project and change on `main`.** ([1.3](docs/1.3-workstreams.md#programme-and-application))
  - `scripts/board/documents.py` says which documents these are, from the programme's own list and each technical profile's `documents` table.
  - The generic deliver tool, in `scripts/deliver/`, is the exception: it takes a branch, and so do its tests.
- **Before editing a file another thread might change, a thread checks the file with `board-overlap.py` and settles the order with any thread listed.** A thread with a pull request names the file on the `Claims:` line from its first push. ([1.2](docs/1.2-change-lifecycle.md#naming-the-files-a-change-will-touch))
- **While its work is in progress, a branch takes `main` in by merge.** ([1.2](docs/1.2-change-lifecycle.md#when-main-moves-under-a-branch))
  - Where both have changed the same text, whoever holds the branch redoes its edit on `main`'s text.
  - What came out different from what was reviewed is reviewed again.
- **A session force-pushes only a branch of its own, and with a lease.** Its own branch is its `claude/` branch or the project branch it is working on, never `main`, another session's branch or a release branch. ([1.2](docs/1.2-change-lifecycle.md#when-main-moves-under-a-branch))
<!-- /rules -->

## Commit

<!-- rules when: commit -->
- **Every commit subject starts with the application's stamp, from its `CLAUDE.md`, and a space.** ([1.2](docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production))
- **Commits and pull requests say `Refs #N` or `Delivers #N`, never `Closes #N`.** No merge closes an issue: the deploy settles its milestone, and any other issue is closed by hand. ([1.2](docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production))
- **The commit that lands a finished work package on `main` says `Delivers #N`, and every other commit about the package says `Refs #N`.** ([1.2](docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production))
  - The commit that finishes an emergency's package, or one that a release branch carries, says it on that branch, where the release is made.
  - The line holds the number and nothing after it, and a commit that lands several packages has a line for each.
  - Neither line needs to name the requirements folded into the package, and no commit delivers a parent project.
  - A dependency update's commit says `Delivers` for the release's dependency update project, because each update is finished when it lands.
  - Where the branch lands by rebase, the author rewords a commit written before its work package was raised, ahead of the branch's first test deployment, or of its merge if it has none.
- **Programme business-as-usual (BAU) work needs no issue: its commits say `Activity: <id>`, from the activity register of 1.4, and `Initiative: <id>` where there is one.** A change that would benefit from a project's controls, or that touches an asset BAU does not own, becomes a project, never a requirement. ([1.11](docs/1.11-continual-improvement.md#bau-is-its-own-triage))
- **Push immediately after committing: until a change is pushed, it does not exist.** An unpushed script is run only to test it. ([1.2](docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production))
<!-- /rules -->

## Open or land a pull request

<!-- rules when: open-or-land-a-pull-request -->
- **The pull request body says which part of the project's scope is being requested, and what is deliberately left out.** It restates nothing that the issue or the documents hold. ([1.2](docs/1.2-change-lifecycle.md#35-pull-requests-and-what-they-are-for-here))
- **Where the owner's review is owed, Claude adds him as reviewer when it opens the pull request, and asks him in the chat.** He approves, and Claude lands the pull request by fast-forward, or by the merge commit of a change freeze. ([1.2](docs/1.2-change-lifecycle.md#35-pull-requests-and-what-they-are-for-here))
- **Where the owner's review is owed, an approval is of a commit and covers the branch's own changes.** ([1.2](docs/1.2-change-lifecycle.md#35-pull-requests-and-what-they-are-for-here))
  - A new edit of the branch's own returns the pull request to him.
  - A merge, rebase or redo that brings in newer text of its base or `main` keeps the approval, unless it substantially alters those changes.
  - After *changes requested*, Claude makes the changes and re-requests the review.
- **A cloud session lands its own pull request after the required checks pass and its review rounds find nothing material.** An application change waits for the owner's review. ([1.2](docs/1.2-change-lifecycle.md#a-session-that-cannot-push-to-main))
- **A project's branch, or a session's own, is folded onto `main` before it lands, or rebased where it never took `main` in by merge.** ([1.2](docs/1.2-change-lifecycle.md#when-main-moves-under-a-branch))
  - A project's branch then lands by fast-forward, or by the merge commit of a change freeze.
  - A release branch is never folded, and an emergency's branch is merged back into `main` by a merge commit.
- **A change merged after the build for *rehearse the release* started waits for the next release.** ([1.2](docs/1.2-change-lifecycle.md#scheduling-a-release))
  - It joins this release only for a good reason the owner accepts, and the regression then runs again.
  - A change that cannot wait for the next release is an emergency.
- **A change freeze, declared and lifted by the release manager, holds a repository's `main` while a release candidate's branch runs its landing tests.** ([1.2](docs/1.2-change-lifecycle.md#when-main-moves-under-a-branch))
  - A release works with the commit its tests ran, which need not be `main`'s tip.
  - A change that the release does not use may therefore still land, and the tested commit then joins `main` by one merge commit.
<!-- /rules -->

## Ship a change

<!-- rules when: ship-a-change -->
- **The route decides whether a delivery takes a milestone, a branch, a pull request and a row in the delivery log.** ([1.2](docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
  - Production Release always takes all four, and its milestone is a planned release, which becomes a semver when the release is made.
  - Application Tooling takes all four, and its milestone is a date.
  - Other takes a date and a row, with no branch or pull request, and host maintenance takes them in the infrastructure application.
  - Docs and Programme Tooling takes none of them, and goes straight to `main`.
- **A change to an application's own asset that reaches the image is a Production Release, and takes a new semver.** The application's artefact register (`3.n.2`) lists those assets. ([1.2](docs/1.2-change-lifecycle.md#route))
- **Documentation that rides on a release is a pre-approved add-on, delivered with it under the release's semver.** It takes no milestone, pull request or delivery-log row of its own. ([1.2](docs/1.2-change-lifecycle.md#route))
- **A Production Release change merges to `main` after preview, user testing and rehearsal pass at its branch tip, and ships then or later.** ([1.2](docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
  - An application without one of these environments leaves it out.
  - The owner's user test or preview check is left out where 1.7 *When the owner does not answer* lets the change merge without it.
- **A problem found in testing is fixed on the branch, and the branch is retested.** A problem found after the merge reopens the package or goes in a later one. ([1.2](docs/1.2-change-lifecycle.md#a-problem-found-before-the-merge-and-one-found-after))
- **A release branch is for a release that must stabilise while `main` moves on, or for several projects proven as a set before any lands, not for one delivery.** ([1.2](docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
- **An emergency is cut from the release currently deployed to production, never from `main`.** ([1.2](docs/1.2-change-lifecycle.md#10-the-shape-of-a-delivery))
- **A routine update owes what its route owes, and nothing more.** ([1.2](docs/1.2-change-lifecycle.md#221-business-as-usual-updates))
  - A Production Release update reaches `main` by pull request, with CI as its regression check, rides the next release and never justifies one.
  - Each update is tested for what it changes, on preview and rehearsal (where the application has them) at the branch tip, where only a deployed stack can show it.
- **A dependency update takes the least ceremony its route allows.** ([1.2](docs/1.2-change-lifecycle.md#221-business-as-usual-updates))
  - An Application Tooling one takes none: its pull request and commit message are the record.
  - A Production Release one, whoever raised it, is a row in the release's dependency update project, with no project of its own.
  - A host change the owner decides on is host maintenance.
- **Host maintenance (a host package, the container runtime, a kernel, a reboot or hand-set host configuration) is the infrastructure application's delivery, numbered by date.** What an application installs on its host (its scripts, its systemd units and the packages it needs) is part of the application's next release. ([1.2](docs/1.2-change-lifecycle.md#host-maintenance-is-the-infrastructure-applications))
- **A release contains the work packages delivered by those of its commits that no earlier valid release contains.** The commits decide this, not the plan: a package that has landed is left out only by reverting it, or by releasing an earlier commit. ([1.2](docs/1.2-change-lifecycle.md#what-a-release-contains))
- **A release is made only when its plan, its commits' `Delivers` lines and the files that ship agree.** ([1.2](docs/1.2-change-lifecycle.md#what-a-release-contains))
  - A package planned and not delivered is moved to another planned release, and one delivered and not planned is added to this one.
  - Where a difference is right as it stands, such as a forgotten `Delivers` line, whoever makes the release confirms it with a reason. A package delivered and not planned cannot be confirmed.
- **A release is made once, at the end of regression, and deploying it is choosing a version.** ([1.2](docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it))
  - It is made after the test manager has checked the regression results and the owner, or Claude for an application only he uses, judges rehearsal passed.
  - Making it checks its plan, writes its record, tags the version, renames the plan's milestone to the version and bumps `main` to the next patch.
  - A deploy checks only the release's validity, its record, the schema and a smoke test.
- **After a deploy, run the application's verification and trust its exit status, not its output.** The application's `CLAUDE.md` names the verification and says what a deploy does. ([1.2](docs/1.2-change-lifecycle.md#making-a-release-then-deploying-it))
<!-- /rules -->

## Change or read production

<!-- rules when: change-or-read-production -->
- **A change to production is the owner's to run, except a release and its deploy of an application only he uses, which are Claude's.** ([1.7](docs/1.7-roles-and-responsibilities.md#who-changes-production-and-who-reads-it))
  - A deploy, a database write, a restart and a configuration change are each a change.
  - Claude asks him for the change, and works from what comes back.
- **A read of production is Claude's to run where it can reach production, and the owner's whenever he chooses.** ([1.7](docs/1.7-roles-and-responsibilities.md#who-changes-production-and-who-reads-it))
  - The deployed version and commit, an admin listing, a database query and a log dump are each a read.
  - Claude asks him for a read it cannot reach.
- **Copying production's data into a closed-access rehearsal, where technical testing or a deployment rehearsal needs it, is Claude's to run.** Copying it anywhere else is the owner's, as it changes who can see it. ([1.7](docs/1.7-roles-and-responsibilities.md#who-changes-production-and-who-reads-it))
<!-- /rules -->

## Run a programme tool

<!-- rules when: run-a-programme-tool -->
- **A programme change reaches an application when the application's pin moves.** A Docs and Programme Tooling delivery that changes anything outside `records/` and `applications/` plans each pin move in its steps. ([1.1](docs/1.1-programme-tooling.md#two-kinds-of-tooling))
- **Whoever runs a programme tool from an application first moves the pin where the programme has changed.** A release branch under test and an emergency keep their pin. ([1.1](docs/1.1-programme-tooling.md#two-kinds-of-tooling))
<!-- /rules -->

## Launch an agent or start a review

<!-- rules when: launch-an-agent -->
- **Reading jobs with a defined file set, and a work package's change, go to an agent; triage, decisions and anything touching production stay with Claude.** An agent runs on the model its file sets, except where 1.1 *Which model each agent runs on* names another. ([1.1](docs/1.1-programme-tooling.md#what-makes-a-good-agent-task))
- **A review runs in rounds until one finds nothing material.** ([1.1](docs/1.1-programme-tooling.md#how-a-review-runs))
  - A document change is reviewed against 1.5 by `document-reviewer-reader` and `document-reviewer-truth`.
  - A pull request carrying code is reviewed by `change-reviewer`, whoever wrote the code.
  - Some changes owe no rounds, such as a bot's pull request.
<!-- /rules -->

## Write a test or a check

<!-- rules when: write-a-test-or-check -->
- **Test conditions derive from stated rules, not from the code.** An application's rules are stated in its documents, and the programme tooling's in the numbered ones. ([1.9](docs/1.9-testing-standards.md#the-test-policy))
- **A gate refuses and work stops; a check reports and a person decides.** ([1.2](docs/1.2-change-lifecycle.md#216-a-gate-refuses-a-check-reports))
- **A new check is shown to fail before it ships.** ([1.9](docs/1.9-testing-standards.md#a-new-check-is-shown-to-fail-before-it-ships))
<!-- /rules -->

## Write a document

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

## Name an issue or pull request

<!-- rules when: name-an-issue -->
- **An issue or pull request is named by its number and its title, as `#N *title*`, wherever Claude names one.** ([1.5](docs/1.5-writing-documents.md#how-an-issue-or-pull-request-is-named))
  - A commit body uses `#N "title"`; a commit subject or pull request title stays as it is.
  - Another repository's number, and any in the chat, takes its repository: `delphside/programme#N`.
  - A project's or work package's title drops its own leading `#N`.
  - A line the tooling reads keeps its parsed form: a `Refs #N` or `Delivers #N` trailer takes no title, and a dependency is one line, `**waits on #N** *title*: why` or `**is needed by #N** *title*: why`, its repository first where another's.
  - Text written before 2026-11-16 takes the form when next edited; records, closed issues and posted comments stay as they are.
<!-- /rules -->

## Finish a thread

<!-- rules when: finish-a-thread -->
- **A cloud session leaves the local session a note before it finishes, on the issue the work concerns or else on the application's notes issue.** The application's `CLAUDE.md` names the notes issue, and the local session reads the note at its next start. ([1.2](docs/1.2-change-lifecycle.md#a-session-that-cannot-push-to-main))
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
