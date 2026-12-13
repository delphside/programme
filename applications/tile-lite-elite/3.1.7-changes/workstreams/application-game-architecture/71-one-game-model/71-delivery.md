# 71 Delivery

**What #71's body does not say about how it reaches production.** The packages,
their requirements and their deliveries are in #71's body, which the board
reads; the design is in [`71-02-overview.md`](71-02-overview.md) and how it is proved is
in [`71-test-approach.md`](71-test-approach.md).

## Core ships as one release

Core Game Lifecycle (#268) and Core Client UI (#269) are two packages and one
delivery, because the server and client must agree on the API: a server ahead of
its client moves the version pair and breaks the contract that exists to prevent
exactly that.[^d56] The other packages decide their own deliveries.

**Core ships from a release branch, `release/1.0.0`** [^d64]. The project is
too wide to sit on `main` unshipped: once there, a smaller unrelated project
could only release from a branch of its own. So `main` stays releasable for
everybody else, and `main` is merged into `release/1.0.0` after every release
([4.3.3 §1.8](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.3-testing-ci-and-release.md#18-keep-a-release-branch-current)),
so the project does not drift. 1.0.0 ships as soon as Core and Core Client UI
are proven, and `main` then fast-forwards to it.

## How the 1.0.0 line is built

The *1.0.0 line* is WP A's branch until `release/1.0.0` is cut, and
`release/1.0.0` after. WP A and WP F start in parallel, and the four branches
are built as follows (owner, 2026-12-13):

```mermaid
flowchart LR
  main["main"] -->|branch| A["WP A, #268"]
  main -->|branch| F["WP F, #290"]
  main -->|"merge, once #576 lands"| A
  F -->|"merge, once tested alone"| A
  A -->|"branch, once WP F is in"| B["WP B, #269"]
  A -.->|"later contract commits"| B
  A -->|"cut, once WP A passes its tests"| R["release/1.0.0"]
  B -->|"merge, once tested"| R
```

- **WP A** branches off `main`. Its first commit makes `game-wire` from the
  sketch in the project files (`notes/71/game-wire-sketch/`) as the compiled
  contract, with the error body of #402 *Server error handling*.
- **WP F, #290, ships in 1.0.0**, its milestone. It is built on its own branch
  off `main` and tested alone on Preview and Rehearsal, so a breakage still
  points at the upgrade, then merges into the 1.0.0 line.
- **WP B, #269, starts when WP F has finished**: tested alone and merged into
  the 1.0.0 line. It branches from the 1.0.0 line,
  which by then holds WP A's contract commit and WP F, and merges WP A's later
  contract commits as they land. Until the two meet, it is built and tested
  against a stub server behind the client's link
  ([`71-test-approach.md`](71-test-approach.md)).
- **`release/1.0.0`** is cut from WP A's branch once WP A passes its own tests.
  WP B merges into it once tested, and the two are then tested together there.

**#576 *sqlx 0.9 upgrade* merges straight to `main`**, at sqlx 0.9.1, with
#596 *libsqlite3-sys 0.39 when sqlx allows it* in the same pull request. WP A
needs it for its migration
([*Migration, and what it costs*](#migration-and-what-it-costs)), so WP A
merges `main` once it lands.

**Every schema change the project needs goes in 1.0.0**, including those the
later packages need, so the migration that deletes games and rewrites tables
runs once, and #270, #271 and #272 ship as ordinary releases with no
schema change of their own. Each later package's design names its schema needs
before #268's migration is written.

**#582, WP G, ships alone ahead of 1.0.0**, as Application Tooling, with no
release.

**#270, #271 and #272 carry no milestone until each is scheduled**, and then
take the normal route: a work-package branch off `main`, merged once tested.

**#268 can be exercised in full on its own**, with the test client as the second
observer, while still not being shippable alone. That gives the project a test
gate in the middle rather than only at the end.

## Expect `crates/ui` to change in #268

`crates/ui` is in the same workspace, so the moment #268 touches `crates/api`
the real client stops compiling. #268's branch will carry mechanical changes to
it, such as renamed fields and adapted call sites, purely to keep the workspace
green.

**Those changes are WP A's**, made only to keep the workspace green, though a
diff shows them as client work.

## Migration, and what it costs

Existing games are deleted rather than migrated; users, ratings and rating
history are kept. That makes the delivery a schema change with a data loss that
has already been agreed, so the release owes a rehearsal against production's
data shape and a plainly worded note about what players lose. The migration
also needs sqlx 0.9 (delphside/tile-lite-elite#576) first
([*Migration*](71-08-storage.md#migration)).

## Workstream

It spans two: the model is Application & Game Architecture's, and the client
rework touches Client UI's artefacts. A project may span workstreams where it
simplifies delivery, and it carries **Application & Game Architecture**, where
its content is defined.

[^d56]: Decision #442 (D56): six work packages, deliveries decided per package.
[^d64]: Decision #464 (D64): a 1.0.0 release branch for Core, shipped as soon as
    Core and Core Client UI are proven, with every schema change in it (owner,
    2026-10-14).
