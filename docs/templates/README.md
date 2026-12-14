# Templates

Documents you copy and fill in.

**The numbered document owns the rule and links to the template; the template
names that document and carries no reasoning.** The templates are filed
together because a template is looked for as a template, and the link from the
owning document is what keeps each one findable from the rule.

A template says **what must be included**; the worked examples beside it show
**how to complete it**.

## How a template is filled in

- **A comment block (`<!-- … -->`) is guidance**: it names the owning document
  and the steps, and is deleted once the template is filled in.
- **A link is a full GitHub URL**, because the filled copy lives elsewhere and a
  relative link would break there (owner, 2026-12-14).
- **Italic text is a placeholder**, replaced with the application's or the
  change's own.
- **A letter or a word in code font standing for a value is a placeholder
  too**: `n` in `3.n.x`, `(3+n)`, `CODE`, `owner/repository` and a name in
  angle brackets, such as `<application>` or `<issue>`. The template's
  comment names each one it uses.
- **Everything else is kept as written**: the headings, the column order and
  any wording the tooling reads, which the comment names.

| Template | The numbered document that links it, and its rule |
| --- | --- |
| [test-design-specification.md](test-design-specification.md) | [1.9](../1.9-testing-standards.md#how-a-test-design-specification-is-built), *How a test design specification is built* |
| [post-deployment-review.md](post-deployment-review.md) | [1.2](../1.2-change-lifecycle.md#the-parents-lifecycle-is-shorter), *The parent's lifecycle is shorter*: lessons learnt |
| [capacity-plan.md](capacity-plan.md) | [1.4](../1.4-programme-activities.md#the-capacity-plan), *The capacity plan*; where it goes is [1.2](../1.2-change-lifecycle.md#which-document-goes-where), *Which document goes where*: reports |
| [agent-handover.md](agent-handover.md) | [1.1](../1.1-programme-tooling.md#claudes-tooling), *Claude's tooling* |
| [triage-comment.md](triage-comment.md) | [1.2](../1.2-change-lifecycle.md#what-triage-asks), *What triage asks* |
| [workstream-register.md](workstream-register.md) | [1.3](../1.3-workstreams.md#the-generic-assets-and-an-applications-instances), *The generic assets, and an application's instances*; the rule is [*Generic workstreams*](../1.3-workstreams.md#generic-workstreams) and [*What makes something a workstream*](../1.3-workstreams.md#what-makes-something-a-workstream) |
| [artefact-register.md](artefact-register.md) | [1.3](../1.3-workstreams.md#the-generic-assets-and-an-applications-instances), *The generic assets, and an application's instances*; the rule is [1.2 §2.13](../1.2-change-lifecycle.md#213-the-impacted-artefacts-and-why-they-are-listed-early) and [§2.15](../1.2-change-lifecycle.md#route) |
| [role-assignment.md](role-assignment.md) | [1.7](../1.7-roles-and-responsibilities.md#who-holds-each-role), *Who holds each role*; the rule is [*The roles*](../1.7-roles-and-responsibilities.md#the-roles) and [*Permanent and on-call authorities*](../1.7-roles-and-responsibilities.md#permanent-and-on-call-authorities); it serves [2.2](../../records/2.2-roles.md) and each `3.n.5` |
| [delivery-log.md](delivery-log.md) | [1.2 §2.14](../1.2-change-lifecycle.md#the-delivery-log-row-is-part-of-the-delivery), *The delivery log row is part of the delivery* |
| [application-profile.md](application-profile.md) | [1.3](../1.3-workstreams.md#the-generic-assets-and-an-applications-instances), *The generic assets, and an application's instances* |
| [dependency-update-project.md](dependency-update-project.md) | [1.2 §2.2.1](../1.2-change-lifecycle.md#221-business-as-usual-updates), *Business-as-usual updates* |

**Whoever adds a template adds its row to both tables and links it from its
numbered document.**

| Template | Copy it to | Worked examples |
| --- | --- | --- |
| [test-design-specification.md](test-design-specification.md) | with its change, as [1.9](../1.9-testing-standards.md#how-a-test-design-specification-is-built) says | [the project board flow](../../records/2.5-changes/process-definition/176-project-board-flow/test-design.md) |
| [post-deployment-review.md](post-deployment-review.md) | the issue's body or the project's folder, as [1.2](../1.2-change-lifecycle.md#the-parents-lifecycle-is-shorter) says | [documentation by type](../../records/2.5-changes/process-definition/427-documentation-by-type/post-deployment-review.md) · [the programme repository](../../records/2.5-changes/programme-tooling/485-programme-repository/post-deployment-review.md) · Tile Lite Elite's [Claude sessions from the workspace root](../../applications/tile-lite-elite/3.1.7-changes/workstreams/delivery-tooling/452-claude-sessions-from-workspace-root/post-deployment-review.md) |
| [capacity-plan.md](capacity-plan.md) | the application's capacity plans (`3.n.3-capacity-plan/`), monthly, named as [1.2](../1.2-change-lifecycle.md#which-document-goes-where) says | [TLE_CP_2026_09](../../applications/tile-lite-elite/3.1.3-capacity-plan/TLE_CP_2026_09.md), the first |
| [dependency-update-project.md](dependency-update-project.md) | a new project's body, once per release, as [1.2](../1.2-change-lifecycle.md#221-business-as-usual-updates) says | [delphside/tile-lite-elite#569 *Dependency updates for 0.10.2*](https://github.com/delphside/tile-lite-elite/issues/569) |
| [agent-handover.md](agent-handover.md) | an agent's prompt, as [1.1](../1.1-programme-tooling.md#claudes-tooling) says | none yet |
| [triage-comment.md](triage-comment.md) | an issue comment, as [1.2](../1.2-change-lifecycle.md#what-triage-asks) says | none yet |
| [workstream-register.md](workstream-register.md) · [artefact-register.md](artefact-register.md) · [role-assignment.md](role-assignment.md) · [delivery-log.md](delivery-log.md) · [application-profile.md](application-profile.md) | a new application's programme records, once each, when the programme takes it on | Tile Lite Elite's: [3.1.4](../../applications/tile-lite-elite/3.1.4-workstreams.md) · [3.1.2](../../applications/tile-lite-elite/3.1.2-artefacts.md) · [3.1.5](../../applications/tile-lite-elite/3.1.5-roles.md) · [3.1.1](../../applications/tile-lite-elite/3.1.1-delivery-log.md) · [3.1.6](../../applications/tile-lite-elite/3.1.6-profile.md) |

## The forms GitHub offers

**The forms GitHub offers when an issue or pull request is opened live in a
repository's `.github/`**, which is where GitHub reads them. Tile Lite Elite's
repository has both kinds; the programme's and Dark Portal's have the pull
request form only:

| Template | Offered when |
| --- | --- |
| [`Requirement`](https://github.com/delphside/tile-lite-elite/blob/main/.github/ISSUE_TEMPLATE/requirement.yml) · [`Project`](https://github.com/delphside/tile-lite-elite/blob/main/.github/ISSUE_TEMPLATE/project.yml) · [`Decision`](https://github.com/delphside/tile-lite-elite/blob/main/.github/ISSUE_TEMPLATE/decision.yml) | raising an issue of that type |
| [Tile Lite Elite's `PULL_REQUEST_TEMPLATE.md`](https://github.com/delphside/tile-lite-elite/blob/main/.github/PULL_REQUEST_TEMPLATE.md) · [the programme's `pull_request_template.md`](../../.github/pull_request_template.md) · [Dark Portal's `pull_request_template.md`](https://github.com/delphside/dark-portal/blob/main/.github/pull_request_template.md) | opening a pull request |

GitHub fills those in front of you. The templates in this folder are copied to
the place the *Copy it to* column names.

## Reports

**A report keeps its template's shape every period, so the series stays
comparable.** A capacity plan is written every month to the same rows.
