# 71 Tests: WP B, #269 Core Client UI

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP B uses of them. The scope is
in [`71-02-overview.md`](71-02-overview.md), *Work packages*.

## What it proves

The client half: one writer of the server cache, a composition that survives
what it should and nothing else, and one panel that sets up a game; with, on the
server, GAME-3's check at creation, calling off a game and changing its terms
before the start. The conditions and scenarios are in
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
start a game*, *Arrange the seats*, *Change the terms* and *Call off a game*,
with the server changes they need (GAME-1, GAME-3, GAME-12, GAME-19, DEL-5); and the requirements #313 *The brand in the topbar is text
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
- [ ] **Claude** — a new game's panel, before anybody is invited: it lists the creator's own seat and any bots, and sends nothing; opening another game or starting another new one leaves it in the games list, marked as not saved and as it was, and so does reloading the page; it goes on *Remove Game*, on logging out and on closing the tab, and no other browser or separately opened tab shows it; the first invitation sends one create with the seats in the order shown and the edition and time limit chosen, and later ones each add a seat; a refused first invitation creates nothing and keeps what was typed; a first invitation whose answer is lost is never sent again by itself, and the page does not say that nobody was invited
- [x] **Claude** — a new game's panel, from the first invitation: it stays in the same place with the same rows, and each row says whether its seat is invited, held, declined or withdrawn; a creator who has removed their own seat can invite one person, and Start then waits for a second held seat; a game nobody was invited to is created and started by one press of Start and one request, and where that is refused or the server is busy nothing is saved and the new game stays in the page as it was; the creator can still add, remove and reorder seats, their own included
- [x] **Claude** — the version under test: a server started with `TILE_LITE_ELITE_TEST_VERSION` set gives it in `/health`, and one started with it unset, empty or only spaces gives no such field; where `/health` carries it, the page's top line starts with it and names the client's and the server's app and api versions, on a release build and on a development one, and on a phone none of it is cut off; where it does not, each build's top line is what it is today
- [ ] **Claude** — calling off, the server's half (GAME-1, DEL-5): on a game not started its creator's call-off, in one change with one log row, ends it `Aborted` with every seat as it stood, cancels its pending invitations and takes it off the creator's list, whether they hold no seat, one or two; a player who had joined still has it listed, a player who had not answered does not, and an answer by message or link is refused `GAME_ABORTED`; nobody else may call it off (403); a game in play answers `GAME_NOT_WAITING` and one that is over `GAME_ALREADY_ENDED`, and neither changes; and where the save fails nothing has changed
- [ ] **Claude** — aborting, the server's half (GAME-1, GAME-11): the creator's abort of a game not started is refused `GAME_NOT_ACTIVE` and changes nothing, and of a game in play is as before; an administrator's force-end works on both, and before the start leaves the game on its creator's list. This replaces *an abort from `Waiting`* in WP A's boxes, whose cases now use the call-off
- [ ] **Claude** — changing the terms, the server's half (GAME-19): until the start the creator, seated or not, changes the edition and the time limit, each refused at the same bounds and with the same reasons as at creation, and nobody else may (403); a game changed to an edition is the one that creating it with that edition and seed gives, in its board, bag, racks at the start and the edition it is rated in; a game changed to a time limit, once started, times a seat out at the new limit and not the old; seats, invitations and the other term stay as they were; the value the game has moves no version and adds nothing; a game started, finished or aborted answers `GAME_NOT_WAITING`; each change sets `last_activity_at` (RET-3)
- [ ] **Claude** — changes that cross: of a change and a start sent together, either the game starts under the new terms or the change is refused, and never a third thing; an accept that crosses a change leaves the player seated and its answer shows the terms the game then has
- [ ] **Claude** — the chat entry (GAME-12, GAME-19): each change adds one entry holding the new value and no player, read by every member and by nobody else; it counts as a message received for every member but the creator; a player's message is as it was; an entry stored with no kind, as B-2 wrote it, loads as a player's message; an entry of a kind the client does not know is not shown, and the game still reads
- [ ] **Claude** — the terms in the client: before the game is saved a change sends nothing; afterwards *Change* appears beside a value that differs from the game's and sends one message, *Start Game* waits meanwhile and says why, and putting the value back or leaving the game sends nothing; every member sees the edition and the time limit of a game not started, and a change arriving shows at once in the terms, in the chat in words and as unread
- [ ] **Claude** — the buttons: *Start Game* and *Remove Game* before the start, whether or not anybody was invited; *Abort Game* in play; *Remove Game* once over. Removing a saved game asks first, and answering no sends nothing; one not saved goes unasked. With the answer lost the page finds out by reading the list, and where the game has started meanwhile it says so and the game is still in play. A game that never started is shown as *Called off* and one aborted in play as *Aborted*, to every player who still has it; an invitee who had not answered loses the game from their page and list at once. A player who is not the creator is never shown *Start Game* or *Abort Game*, nor *Remove Game* before the start
- [ ] **Claude** — the seat rows: a name, an address, anyone, a bot and yourself each have a row and a button; what is typed in one stays while another is used, a refusal shows on its own row, and Enter uses the row it is typed in; on a phone every row is on one line and the page does not scroll sideways; and *New Game* and *Bot Showdown!* are the only buttons that begin a game
- [ ] **Claude** — (WSL) on the release candidate on Rehearsal: create a game, change its edition and time limit while it waits and send a chat message; restart the server, and the game and its chat read the same; start it, play a move and restart again, and they still do. A copy of production cannot supply the game, since migration 0009 deletes every game
- [ ] **Claude** — (WSL) on Preview, deployed with `TILE_LITE_ELITE_TEST_VERSION="#71 WP B-3"` on the command line: `/health` gives that `test_version` and the top line starts with it; and `docker-compose.yml`, which Rehearsal and Production use, does not name the variable
- [ ] **owner** — on Preview, deployed from `release/1.0.0` with WP A's server, a move made in one tab shows in another without a refresh, and the panes agree
