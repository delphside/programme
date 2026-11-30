# Change documents by workstream

One folder per workstream, named in the following table. Whoever writes a
workstream's first change document creates its folder
([1.2 §2.4](../../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it)).
The workstreams are [3.1.4](../../3.1.4-workstreams.md).

| Folder | Workstream |
| --- | --- |
| [application-game-architecture/](application-game-architecture/) | TLE: Application Architecture |
| [capacity-planning/](capacity-planning/) | Capacity & Performance |
| [delivery-tooling/](delivery-tooling/) | TLE: Delivery Tooling |
| [operations/](operations/) | Operations & Infrastructure |

The programme's own change documents are in
[`records/2.5-changes/`](../../../../records/2.5-changes/README.md).

Inside each folder, a folder per parent project that has documents of its own,
named `<issue>-<name>`: the parent project's issue number and a kebab-case
name
([1.2 §2.4](../../../../docs/1.2-change-lifecycle.md#24-where-a-document-lives-about-the-work-or-a-product-of-it)).
The documents at the top level of a workstream's folder stay where they are,
outside the layout, as
[`records/2.5-changes/`](../../../../records/2.5-changes/README.md) treats its
own. One is
[`benchmark-run-runbook.md`](capacity-planning/benchmark-run-runbook.md), the
live procedure of the `benchmark-run` activity.

**The folder makes the writer choose the workstream when a document is
created**, while the answer is still cheap.
