# Change documents

Tile Lite Elite's change documents: the working documents for one parent
project each, such as its design, impact assessment and test approach. They
describe a *transition*: what is wrong now, what replaces it and what
migration does. Where each kind of document goes, and when it changes, is
[1.2 §2.4](../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it).

## Where they are

- [workstreams/](workstreams/README.md): a folder per workstream, and in it a
  folder per parent project.
- `releases/<version>/user-testing.md`: a release's testing record, whose place
  [1.2 §2.4](../../../docs/1.2-change-lifecycle.md#which-document-goes-where)
  leaves to this README.
- The grandfathered documents at the top level, listed in
  [3.1.6](../3.1.6-profile.md#grandfathered-change-documents):
  [0.6.0-user-testing.md](0.6.0-user-testing.md),
  [25-rate-limiting-test-design.md](25-rate-limiting-test-design.md) and
  [41-user-deletion-test-design.md](41-user-deletion-test-design.md).

## What a parent project's folder holds

- Design documents: the transition, as the opening paragraph describes.
- The test approach, and a test design specification for the tests it
  produces, from the
  [test design specification template](../../../docs/templates/test-design-specification.md).
- The post-deployment review, from the
  [post-deployment review template](../../../docs/templates/post-deployment-review.md).

## Conventions

**What stays true once a change ships goes into the application's
documents**, and the change document holds no second copy of it:

| What stays true | Goes to |
| --- | --- |
| the end state | the application's overview and design documents (4.1 and 4.2) |
| a how-to or runbook | 4.3 |
| an as-built fact | the reference (4.4) |
| a decision about how the service behaves | [4.1.0 Rules](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md), with an ID |
| a choice of technology | [4.1.3 Technology decisions](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.3-technology-decisions.md) |

**The application's documents change on the code's branch.** Whoever changes a
diagram or a schema edits its numbered document in the same commits as the
code ([1.2 §2.4](../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it)),
so every commit is internally consistent.

The exception is a change still waiting for its code: a diagram or a schema of
the *agreed* design may live in the change document, and the change's author
moves it into its numbered document on the code's branch, in the same commits
as the code.

**A change document is written to be argued with**, so it may record what was
rejected and why.
