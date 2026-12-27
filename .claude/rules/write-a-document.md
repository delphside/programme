---
paths:
  - "**/*.md"
---

# Rules that apply before writing to a numbered document, a change document, a report, a template, CLAUDE.md, a skill, an agent file or a README

<!-- Written by scripts/docs/rules.py from config/rules/: change the rule there. -->

The `change-a-document` skill holds the procedure.

- **A fact is stated in the document that owns its subject, and every other mention links there.** A rule that the rule register holds is changed there alone, and the register fills each place that states it. ([1.5](../../docs/1.5-writing-documents.md#one-fact-one-home))
- **Each numbered document covers one scope, set by its number, and says what is true now with at most a line of reason.** ([1.5](../../docs/1.5-writing-documents.md#each-range-covers-one-scope))
  - History, argument and quotations go in the issue or the commit.
  - Evidence that would be costly to acquire again, such as a measurement or a negative result, stays in the document.
- **Where two documents disagree, or a document and the code, read the commit history for how the disagreement came about before resolving it.** ([1.5](../../docs/1.5-writing-documents.md#where-documents-or-code-disagree))
- **Every setting an application has is listed in its configuration reference, (3+n).4.1.** ([1.5](../../docs/1.5-writing-documents.md#where-an-applications-settings-are-listed))
  - Deployment settings (addresses, keys, hosts) are environment variables.
  - Product settings (defaults, rate limits, retention, time limits) are in one code module per area.
- **When something changes, change the document, and never edit a closed issue to agree with it.** ([1.2](../../docs/1.2-change-lifecycle.md#the-documents-live-the-issues-expire))
  - A closed issue is never cited as a rule's authority.
  - A line added to a closed issue as it is superseded, pointing at what replaced it, is a record and is allowed.
- **A change document lives in its parent project's folder, under its application's `3.n.7-changes/` or the programme's `records/2.5-changes/`.** A work package has no folder of its own. ([1.2](../../docs/1.2-change-lifecycle.md#which-document-goes-where))
- **A report the programme produces on a cadence is one file per period, in a folder named for the report, and the next one does not supersede it.** ([1.2](../../docs/1.2-change-lifecycle.md#which-document-goes-where))
  - The weekly digest is the exception: each period has a page and its companion file.
  - A report may be regenerated until the owner has reviewed it, and is afterwards corrected but never reworked.
- **Templates live together in `docs/templates/`, each linked from the numbered document that owns the rule it serves.** ([1.5](../../docs/1.5-writing-documents.md#templates))
  - A template carries the form and no argument.
  - GitHub's issue and pull request forms stay in `.github/`, where it reads them.
- **Look up the industry's word before inventing one, and look inside the standard already adopted: ITIL, where it has the practice.** ([1.2](../../docs/1.2-change-lifecycle.md#look-it-up-before-naming-it))
  - Take the standard's term and shape, and leave ceremony that needs more people than the programme has.
  - The document that adopts an answer says which practice it came from.
- **Before naming anything, read the adopted standard's own list of terms, including its supplementary parts, then one neighbouring standard's.** *We named it ourselves* is never the reason to keep a name: one that only this repository knows costs every future reader. ([1.2](../../docs/1.2-change-lifecycle.md#look-it-up-before-naming-it))
