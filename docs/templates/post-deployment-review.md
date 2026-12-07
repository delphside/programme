<!-- markdownlint-disable-file MD041 -->
<!--
**Where it goes**:
[1.2](../1.2-change-lifecycle.md#the-parents-lifecycle-is-shorter).

- Review in the body: section 6 takes the title `## Lessons learnt` without its
  number, and the review's other headings sit one level below the body's.
- Review as a file in the project's folder: it is named
  `<N>-post-deployment-review.md`, where `N` is the work package's issue
  number, and section 6 is also copied into the issue body under
  `## Lessons learnt`.
- A work package that delegates its lessons writes `Delegated to #<parent>`,
  where `<parent>` is its parent's issue number, under `## Lessons learnt` and
  no review.

**Findings**: Claude takes them to the next weekly digest, and a finding that
needs a change is raised as
[1.2](../1.2-change-lifecycle.md#where-a-possible-change-goes) says.

**The milestone**: the deploy settles it, as
[1.2 §2.5](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#25-tracking-a-change-to-production)
says.

**Placeholders**: `#N` is the work package's number; the date is ISO 8601,
`2026-10-17`.

Replace each italic placeholder with its answer, and delete a section 5 area
that does not apply. Delete these comments as you go.
-->

# Post-deployment review: *work package*

Work package: `#N` · delivery: *milestone or `main`* · reviewed: *date*

## 1. Was the intended scope delivered?

<!-- The scope as the project issue fixed it, compared with what is live, item
by item, with anything dropped or deferred named as such. -->

| In scope | Delivered | Note |
| --- | --- | --- |
| | | |

**Anything deferred**: *where did it go (a pre-approved change, a requirement,
a project or nowhere)? Record "nowhere" as such.*

## 2. What happened that was not planned for?

<!-- Surprises, in both directions. A thing that turned out easier belongs here
as much as a thing that broke. -->

## 3. Why — what was the cause?

<!-- For each surprise: the mechanism, not the blame. Prefer "the check ran
only when someone looked" to "somebody forgot to check". -->

## 4. What happens next?

<!-- Every finding is an action or a deliberate non-action. -->

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| | | |

## 5. Areas to consider

<!-- Prompts; answer those that apply. -->

- **Scope**: *did it change mid-project, and was the change recorded where the
  scope was fixed?*
- **The milestone**: *did anything settle with the milestone that had not
  shipped?*
- **Testing**: *was anything marked deferred and then released anyway? Did the
  tests derive from the rules, or from the code they were testing?*
- **Documentation**: *is any numbered document now wrong? Did a rule end up in
  two places?*
- **The deploy itself**: *were gates skipped, was a rollback needed, did a
  migration want more care than it got?*
- **Environments**: *did preview and rehearsal, where the application has them,
  hold what production got?*
- **Data**: *did anything irreversible happen: a deletion, a migration, a
  change to retention?*
- **Tooling**: *did a script do something surprising, or fail silently? Did a
  tool read its own documentation as live input?*
- **Time**: *where did it go, against where it was expected to go?*
- **The process**: *which rule helped, which was in the way and which was
  quietly ignored?*

## 6. Lessons learnt

<!-- The one or two sentences a future project would want. If there are none,
say so. The weekly digest collates the body's `## Lessons learnt`
([1.11](../1.11-continual-improvement.md#what-the-digest-reviews-each-week)). -->
