# 71 Tests: WP B, #269 Core Client UI

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP B uses of them. The scope is
in [`71-02-overview.md`](71-02-overview.md), *Work packages*.

## What it proves

The client half: one writer of the server cache, and a composition that
survives what it should and nothing else. The conditions and scenarios are in
[`test-design-wp-b.md`](test-design-wp-b.md).

## Which layers it uses

Its component testing runs before it meets WP A's server, against a stub server
behind the client's link (owner, 2026-12-13); component integration testing
with WP A's server comes on `release/1.0.0`.

- **Pure function tests** for `should_apply_update`, `current_key` and
  `live_composition`, each a table of inputs and expected answers.
- **Playwright**, kept small: `e2e/tests/ui-state.spec.ts` and the wiring
  between the panes, against the stub server in component testing and against
  WP A's server in component integration testing. The stub is a served process
  speaking the real transport
  ([*A stub server, for WP B*](71-test-approach.md#a-stub-server-for-wp-b)).

## The journeys and rules it covers

*Take a turn*, the composing step, and *Abort a game*, from
[`71-functional.md`](71-functional.md); GAME-4's client half; and the
requirements #313 *The brand in the topbar is text only, so the icon does not
appear where the product is named* and #88 *out-of-turn staging and rearranging
tiles*.

## Its acceptance

- [ ] **Claude** — once #290 *#71 WP F: Dioxus upgrade* has merged into the 1.0.0 line, and before WP B's changes go on top, the passing cases of `e2e/tests/ui-state.spec.ts` still pass under Dioxus 0.7
- [ ] **Claude** — the two `test.fixme` cases in `e2e/tests/ui-state.spec.ts` are turned on and pass (D57, #443): the Remove case by the composition key, the Abort case by `live_composition`'s status condition
- [ ] **Claude** — the pure function tables pass: `should_apply_update`, for the same game, applies an update only when its version is higher than the one held; a state of a game that is not selected is never applied, and the first state of the one just selected always is; and after a reconnect that missed three updates applies the state it is sent (#142 *A reconnected WebSocket never re-fetches state, so anything missed while it was down stays missing*, client side); `current_key` names the selected game and the viewer's seat; `live_composition` is live only while its game is selected and `Active`, a tile played into a staged cell ends it while a tile played anywhere else does not, and a tile it uses leaving the rack ends it, for good
- [ ] **Claude** — a word staged while waiting survives an opponent's pass and chat, and is discarded when a tile lands in its cells (#88)
- [ ] **Claude** — out of turn, a player can rearrange their rack, and the new order holds through an opponent's move (#88)
- [ ] **Claude** — the brand mark renders in the topbar, the 96 px PNG from `scripts/develop/mkfavicon.py` (#313)
- [ ] **Claude** — GAME-4, the client half: a player holding two seats sees both racks, and the page says which of their seats is on turn
- [ ] **Claude** — each new Playwright case against the stub server is shown failing once, by a stub answer the client must reject or by breaking the client
- [ ] **Claude** — INV-5's page: following an unclaimed link signed in, Accept takes the seat, Decline spends it, Decide later leaves the invitation in the player's list, and leaving the page leaves the link unclaimed
- [ ] **Claude** — INV-8's page: following a spent link shows who sent the invitation and that it is no longer available, never who took it; followed by the account it passed to, signed in, it opens the invitation (on WP A's answer)
- [ ] **Claude** — GAME-10's page: a signed-in player sees the games with an open seat, can take one, and a game whose seat is taken or withdrawn, or which has started, is no longer listed (on WP A's list)
- [ ] **owner** — on Preview, deployed from `release/1.0.0` with WP A's server, a move made in one tab shows in another without a refresh, and the panes agree
