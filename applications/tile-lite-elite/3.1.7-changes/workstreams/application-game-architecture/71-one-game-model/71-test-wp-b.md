# 71 Tests: WP B, #269 Core Client UI

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP B uses of them. The scope is
in [`71-02-overview.md`](71-02-overview.md), *Work packages*.

## What it proves

The client half: one writer of the server cache, a composition that survives
what it should and nothing else, and one panel that sets up a game; with
GAME-3's check at creation on the server. The conditions and scenarios are in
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
[`71-functional.md`](71-functional.md); GAME-4's client half; *Create and
start a game* and *Arrange the seats*, with GAME-3's check at creation, which
is a server change; and the requirements #313 *The brand in the topbar is text
only, so the icon does not appear where the product is named* and #88
*out-of-turn staging and rearranging tiles*.

## Its acceptance

- [x] **Claude** — once #290 *#71 WP F: Dioxus upgrade* has merged into the 1.0.0 line, and before WP B's changes go on top, the passing cases of `e2e/tests/ui-state.spec.ts` still pass under Dioxus 0.7
- [x] **Claude** — the two `test.fixme` cases in `e2e/tests/ui-state.spec.ts` are turned on and pass (D57, #443): the Remove case by the composition key, the Abort case by `live_composition`'s status condition
- [x] **Claude** — the pure function tables pass: `should_apply_update`, for the same game, applies an update only when its version is higher than the one held; a state of a game that is not selected is never applied, and the first state of the one just selected always is; and after a reconnect that missed three updates applies the state it is sent (#142 *A reconnected WebSocket never re-fetches state, so anything missed while it was down stays missing*, client side); `current_key` names the selected game and the viewer's seat; `live_composition` is live only while its game is selected and `Active`, a tile played into a staged cell ends it while a tile played anywhere else does not, and a tile it uses leaving the rack ends it, for good
- [x] **Claude** — a word staged while waiting survives an opponent's pass and chat, and is discarded when a tile lands in its cells (#88)
- [x] **Claude** — out of turn, a player can rearrange their rack, and the new order holds through an opponent's move (#88)
- [x] **Claude** — the brand mark renders in the topbar, the 96 px PNG from `scripts/develop/mkfavicon.py` (#313)
- [x] **Claude** — GAME-4, the client half: a player holding two seats sees both racks, and the page says which of their seats is on turn
- [x] **Claude** — each new Playwright case against the stub server is shown failing once, by a stub answer the client must reject or by breaking the client
- [x] **Claude** — INV-2's page: following an unanswered link opens the invitation with no sign-in first and names the inviter and the invited address; signed out, Accept shows the sign-in dialog, and signing in or registering there takes the seat; signed in, Accept takes the seat for the account it names, and Accept as another account takes it for the one signed in to next; Decline spends the seat with no session; Decide later, and abandoning the sign-in, send nothing, and the link still works; an accept whose answer is lost or refused as busy leaves the visitor able to accept again, and the game then opens
- [x] **Claude** — INV-8's page: following a spent link shows who sent the invitation and that it is no longer available, never the address or who answered it, and offers a signed-out visitor sign-in; followed by the account that accepted it and still has the seat, signed in, it opens the game (on WP A's answer); a link to a game that has started or was aborted says so at once, to anybody but that account
- [x] **Claude** — GAME-10's page: a signed-in player sees the games with an open seat, can take one, and a game whose seat is taken or withdrawn, or which has started, is no longer listed (on WP A's list)
- [x] **Claude** — GAME-3 at creation, the server's half: a create with no seat is refused as `TOO_FEW_SEATS` and creates nothing; a create with one seat, whether the creator's own, a bot's or an invited one, succeeds and sends the invitation it asks for; and that game cannot start until two seats are held, however it came to have one
- [x] **Claude** — a create that also starts, the server's half: with two occupied seats and no invitation it saves one game, already started, whose bots play when their turn comes; with a seat to be answered, with fewer than two occupied, or where the save fails, it saves no game and sends no invitation
- [x] **Claude** — a new game's panel, before anybody is invited: it lists the creator's own seat and any bots, and sends nothing; opening another game or starting another new one leaves it in the games list, marked as not saved and as it was, and so does reloading the page; it goes on Cancel, on logging out and on closing the tab, and no other browser or separately opened tab shows it; the first invitation sends one create with the seats in the order shown and the edition and time limit chosen, and later ones each add a seat; a refused first invitation creates nothing and keeps what was typed; a first invitation whose answer is lost is never sent again by itself, and the page does not say that nobody was invited
- [x] **Claude** — a new game's panel, from the first invitation: it stays in the same place with the same rows, its edition and time limit no longer change, and each row says whether its seat is invited, held, declined or withdrawn; a creator who has removed their own seat can invite one person, and Start then waits for a second held seat; a game nobody was invited to is created and started by one press of Start and one request, and where that is refused or the server is busy nothing is saved and the new game stays in the page as it was; the creator can still add, remove and reorder seats, their own included
- [x] **Claude** — the version under test: a server started with `TILE_LITE_ELITE_TEST_VERSION` set gives it in `/health`, and one started with it unset, empty or only spaces gives no such field; where `/health` carries it, the page's top line starts with it and names the client's and the server's app and api versions, on a release build and on a development one, and on a phone none of it is cut off; where it does not, each build's top line is what it is today
- [ ] **Claude** — (WSL) on Preview, deployed with `TILE_LITE_ELITE_TEST_VERSION="WP B-2"` on the command line: `/health` gives that `test_version` and the top line starts with it; and `docker-compose.yml`, which Rehearsal and Production use, does not name the variable
- [ ] **owner** — on Preview, deployed from `release/1.0.0` with WP A's server, a move made in one tab shows in another without a refresh, and the panes agree
