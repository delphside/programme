# 2.5 Programme change documents

This folder holds the change documents of the programme's own projects, one
folder per parent project. The layout is `<workstream>/<issue>-<name>/`, as
[1.2 §2.4](../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it)
sets out; a work package's design goes in its parent's folder.

- The programme's projects belong to Process Definition, Programme Tooling and
  Delivery Tooling ([2.6](../2.6-workstreams.md)). A Delivery Tooling project
  is filed under `programme-tooling/`, as
  [117-generic-deliver-tool](programme-tooling/117-generic-deliver-tool/) is.
- A new folder takes its delphside/programme issue number. The folders for 100,
  117, 176 and 303 carry delphside/programme's numbers; the others carry
  delphside/tile-lite-elite's.
- [process-review.md](process-definition/process-review.md) and
  [glossary.md](process-definition/glossary.md) sit directly in
  `process-definition/` and are closed records.

| Folder | Holds |
| --- | --- |
| [process-definition/](process-definition/) | the rules, and the documents that state them; [glossary.md](process-definition/glossary.md) holds the early decisions |
| [programme-tooling/](programme-tooling/) | the programme's own scripts, hooks, skills and agents, the board model, this repository's design and the generic deliver tool |

The project folders are
[100-1.5-gaps](process-definition/100-1.5-gaps/),
[176-project-board-flow](process-definition/176-project-board-flow/),
[206-how-we-use-github](process-definition/206-how-we-use-github/),
[303-owner-turn](process-definition/303-owner-turn/),
[427-documentation-by-type](process-definition/427-documentation-by-type/) and
[515-support-desk](process-definition/515-support-desk/) in Process
Definition, and
[117-generic-deliver-tool](programme-tooling/117-generic-deliver-tool/),
[383-one-board-model](programme-tooling/383-one-board-model/) and
[485-programme-repository](programme-tooling/485-programme-repository/) in
Programme Tooling.

## What a parent project's folder holds

- Design documents: what is wrong now, what replaces it and what migration
  does.
- The test approach, and a test design specification for the tests it
  produces, from the
  [test design specification template](../../docs/templates/test-design-specification.md).
- The post-deployment review, from the
  [post-deployment review template](../../docs/templates/post-deployment-review.md).

A change document is written to be argued with, so it may record what was
rejected and why. What stays true once the change ships goes to the `docs/1.x`
document that owns it.
