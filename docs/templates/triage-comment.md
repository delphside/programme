# Triage comment

The comment triage leaves on an issue. The rule is
[1.2 *What triage asks*](../1.2-change-lifecycle.md#what-triage-asks).
Whoever triages from GitHub's web interface saves the block's contents,
without its fence, as a saved reply (**Settings** > **Saved replies**).

````markdown
<!--
The rule is docs/1.2 *What triage asks*.
The fields triage sets in the sidebar depend on the issue's level: 1.6 *Which
level carries which field* lists them.
*Context* and *What triage found that the raiser did not know* are never
blank: where triage found nothing new, say so. Add the impact where it is not
obvious.
Delete this comment.
-->

## Triage

### Impacted artefacts

| Artefact | New, modified or reuse, and why | Route |
| --- | --- | --- |
| *artefact* | *new · modified · reuse*: *why* | *Production Release · Application Tooling · Docs and Programme Tooling · Other* |

### Context

*Dependencies, overlaps and whether to plan it alone.*

### What triage found that the raiser did not know

*What the raiser did not know, and its impact where it is not obvious.*
````
