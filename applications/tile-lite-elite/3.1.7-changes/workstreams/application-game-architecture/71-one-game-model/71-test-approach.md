# 71 Test approach

**How #71 is built and tested.** The design is in
[`71-01-as-is.md`](71-01-as-is.md) to
[`71-10-documents-changed.md`](71-10-documents-changed.md), and this file
follows it; this says how it is proved. Agreed
with the owner on 2026-08-28.

**Each side is tested alone, then the two together.** Owner, 2026-08-28: *"maybe
we do the server first, and stub the client for testing. Then develop the real
client."* In ISTQB's terms, what stands in for the client is a set of drivers.

**The test levels are ISTQB's** (owner, 2026-12-13), whose terms
[docs/1.9](../../../../../../docs/1.9-testing-standards.md) adopts:

| Test level | What is tested | What stands in for the missing side |
| --- | --- | --- |
| component testing, WP A | the server alone | *drivers*: the [scripted test clients](#a-test-client-as-its-own-crate-wp-as-drivers), which call it as a client would |
| component testing, WP B | the client alone | a *stub* server behind the client's link, answering as WP A's server would ([*A stub server, for WP B*](#a-stub-server-for-wp-b)) |
| component integration testing | WP A's server and WP B's client together, on `release/1.0.0` | nothing |

The crate that holds the drivers keeps the name *test client*.

**Testing is organised by work package**, the seven in #71's body.[^d56]

## A test client, as its own crate: WP A's drivers

Owner, 2026-08-28: *"I would think we could have a test client as a separate
crate. When it ran it could connect in the same way as the real client. It is
the client that initiates everything."*

**Two instances of it cover the whole fault class.** Everything the server does
is either a response to a client, or an update provoked by another one — so
nothing needs a server-side harness to make it happen, only a second client
doing something. That is exactly the *"second client watching"* without which,
as #71 says, none of its three faults would have been caught.

**It compiles against `crates/game-wire`**, like both real sides
([`71-05-wire.md`](71-05-wire.md#the-interface-layer)), so it rebuilds the same
domain objects they do and asserts on the **state it receives** rather than on
rendered output. That is the right level for Core Game Lifecycle (#268): what
the server *sent* is the question, and a browser can only show what a client
chose to draw.

**The contract is never faked.** The DTOs are a shared crate both sides compile
against, so a disagreement is a build failure. A hand-maintained copy of the
DTOs would replace that guarantee with a fiction.

**It is #10 minus an engine.** A binary that logs in over the public API,
subscribes, and records what arrives is the bot harness's skeleton — so building
it here makes #10 *"attach `engine-core` and submit moves"* rather than *"build
a client"*. #10 stays its own project and builds on it (D63, #463).

## A stub server, for WP B

WP B is built before it can meet WP A's server (owner, 2026-12-13), so its
component tests run the real client against a stub server behind the client's
link. The stub answers each message with a scripted `game-wire` update, which
is enough to show the client does the right thing with what it gets. Whether
the server would ever send it is WP A's question, and whether the two agree in
practice is component integration testing on `release/1.0.0`.

**The stub compiles against `game-wire` too**, so it fakes what the server
decides and keeps the contract.

**The stub is a served process speaking the real transport** (design
authority, 2026-12-13): HTTP and the WebSocket, with the DTOs `game-wire`
converts, so the browser reaches it as it reaches the server and the client's
link, conversions and socket loop are the real ones. That is what *the wiring
is real* means for WP B's Playwright cases. How it is scripted is a
[test design specification](../../../../../../docs/1.9-testing-standards.md#how-a-test-design-specification-is-built),
written by WP B's building thread.

**Each new Playwright case against the stub is shown failing once**
([1.9](../../../../../../docs/1.9-testing-standards.md#a-new-check-is-shown-to-fail-before-it-ships)),
as a stub scripted to say what the client expects passes vacuously. It fails by
either:

- a stub answer the client must reject;
- breaking the client.

## One test file per work package

This file is the overall approach; each package has a test file written to the
same headings, so the set reads as one plan.[^d71]

| package | test file |
| --- | --- |
| WP A, #268 Core Game Lifecycle | [`71-test-wp-a.md`](71-test-wp-a.md) |
| WP B, #269 Core Client UI | [`71-test-wp-b.md`](71-test-wp-b.md) |
| WP C, #270 Additional Game Lifecycle | [`71-test-wp-c.md`](71-test-wp-c.md) |
| WP D, #271 Additional Client UI | [`71-test-wp-d.md`](71-test-wp-d.md) |
| WP E, #272 Undo and Redo | [`71-test-wp-e.md`](71-test-wp-e.md) |
| WP F, #290 dioxus 0.7 | [`71-test-wp-f.md`](71-test-wp-f.md) |

Each has four headings: **what it proves**, **which layers it uses** (from the
table below), **the journeys and rules it covers** (from
[`71-functional.md`](71-functional.md)), and **its acceptance**.

## Three layers, and what only each one can answer

Owner, 2026-08-28: *"testing the server can be done by scripting the test
clients. The playwright to test client and server together."*

| layer | answers | cannot answer |
| --- | --- | --- |
| **pure function tests** — a state and an incoming update, an expected answer | did the client do the right thing with what it got | whether it would ever get it |
| **scripted test clients**, WP A's drivers — client A acts, client B observes | did the server say the right thing, to the right people, in the right order | whether any of it reaches a screen |
| **Playwright** — a real browser against WP B's stub server, then against the real server on `release/1.0.0` | does it render; against the real server, do the two work together | anything about ordering or timing, cheaply |

**A server test is a script**: *client A joins, client B joins, A moves, B must
receive the move; B disconnects, A moves twice, B reconnects and must end up
level.* That is #142 in one sentence, with no browser — and it is expressible
because the client initiates everything.

**The client's decisions are pure functions**, so Core Client UI (#269) is
testable without a server, a browser or timing. The client is not a reducer
([*Stop clearing; start matching*](71-07-client.md#stop-clearing-start-matching)):
it has one writer of the server cache and matches everything else on read. What
that leaves to test is three functions of plain values — `should_apply_update`
(does this update replace what I hold: the selected game's first state, or a
newer version of it), `current_key` (which composition belongs to this
selection) and `live_composition` (is the staged word still placeable) — and
each is a table of inputs and expected answers. *Reconnected and missed three
updates* becomes a row.

**So Playwright shrinks to what it is good at.** With the layers below carrying
ordering, delivery and state, the browser suite needs only enough to show the
wiring is real — not a case per fault. Browser tests are the slowest and
flakiest thing this project owns, and a fault like *"the phone did not see the
laptop's move"* begs to be written there, where it would be slow, intermittent,
and silent about which side was wrong.

## What already exists

`e2e/tests/ui-state.spec.ts`, on `main`: eight cases written against the
**intended** behaviour rather than the current one, six passing and two failing
on purpose. It was mutation-tested — deleting `game.set(None)` from
`on_remove_game` turns a passing case red — so it holds something up rather than
passing vacuously.

The three layers do not replace it. They keep it small.

**The two failing cases are #269's acceptance.** They are the `test.fixme` cases
for a staged tile surviving Remove and Abort. The Remove case turns on when the
composition key lands in Core Client UI.[^d57] The Abort case turns on with
`live_composition`'s status condition
([*The composition is keyed by game and seat*](71-07-client.md#the-composition-is-keyed-by-game-and-seat)).

## Tests the code review found missing

The whole-repository code review of 2026-10-02 (#460) found these untested
where this project changes the code, so they are written here rather than
there:

- an engine search that errors, panics or runs past `ENGINE_TURN_TIMEOUT`
  leaves its seat on turn and the game playable;
- a refused message — an illegal exchange, a placement out of turn — leaves the
  game exactly as it was, racks and bag included;
- a player holding two seats (GAME-4) sees both racks and is told which seat is
  on turn;
- a bot comes on turn after a timeout or a force-resign, not only after a move;
- no seat message is accepted once a game has left `Waiting`, and aborting
  leaves no invitation pending.

[^d71]: Decision #472 (D71): one file per stage, and a test file per package
    fitted to this one.
[^d56]: Decision #442 (D56): six work packages, deliveries decided per package.
[^d57]: Decision #443 (D57): the staged-tile fault is fixed in #269 by the
    composition key; the Abort case's status condition is the design
    authority's (2026-12-13).
