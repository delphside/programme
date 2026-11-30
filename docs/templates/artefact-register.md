<!-- markdownlint-disable-file MD041 -->
<!--
The instance is an application's artefact register, 3.n.2, a programme record
that changes on main. The owning document is docs/1.3, "The generic assets, and
an application's instances"; the rule is docs/1.2 §2.13 (naming, and what
counts as an artefact) and §2.15 (route).

1. Copy this to `applications/<application>/3.n.2-artefacts.md`, once, when the
   programme takes the application on.
2. Replace the italic text, and each `n`, with the application's own.
3. Add a section for each place the application's artefacts live outside git,
   and leave out the Exit statuses and Not yet recorded sections when they have
   nothing in them.
4. Host maintenance is the infrastructure application's delivery: in any other
   register, list it in the Other row as a link to Infrastructure's register,
   and use the route `Other, host maintenance` only in Infrastructure's.
5. Optional, after the route table: a section on the cases a reader might
   misplace, each with the register or route that holds it.

Delete this comment.
-->

# 3.n.2 *Application's* artefacts

This file holds two things:

- the application's artefacts by route
- the register of everything under change control that exists only outside git

This file is the only record of the second. Each entry carries what
[1.2 §2.13](../../docs/1.2-change-lifecycle.md#213-the-impacted-artefacts-and-why-they-are-listed-early)
says it owes, or links to the document that holds the detail.

## Artefacts by route

The rule is [1.2 §2.15](../../docs/1.2-change-lifecycle.md#route); this is its
answer here.

| Route | *Application's* artefacts |
| --- | --- |
| Production Release | *its artefacts on this route* |
| Application Tooling | *its artefacts on this route* |
| Docs and Programme Tooling | *its artefacts on this route* |
| Other | *its artefacts on this route, host maintenance excepted, which is linked to Infrastructure's register* |

## *Where they live: a host, a cloud provider, a hosted service*

*When and how this list was last verified.*

| Artefact | Route | What it is | Why it is not in the repository |
| --- | --- | --- | --- |
| *canonical name ([1.2 §2.13](../../docs/1.2-change-lifecycle.md#213-the-impacted-artefacts-and-why-they-are-listed-early))* | *Production Release or Other; Other, host maintenance in Infrastructure's register only* | *what it does* | *a secret, a console setting, a copy made by a deploy* |

## Exit statuses in *Application's* scripts

*Each script whose exit statuses do not yet follow the scheme in
[1.10](../../docs/1.10-development-standards.md#what-a-scripts-exit-status-means),
linking to the script and to the issue that will change it.*

## Not yet recorded

*Artefacts known to exist and not yet described, each with the issue that will
record it.*
