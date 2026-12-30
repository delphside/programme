# 71 Tests: WP A, #268 Core Game Lifecycle

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP A uses of them. The scope is
in [`71-02-overview.md`](71-02-overview.md), *Work packages*.

## What it proves

The server half of #71: every change goes through one handler and moves the
version, a refused message changes nothing, the seat lifecycle holds, the wire
is an identity over what a viewer may see, and an engine is a client.

## Which layers it uses

- **Pure function tests** for `apply`, one arm at a time, and the round-trip
  property `game_from_dto(game_to_dto(v)) == v` over generated `GameView`s
  (in `game-wire`), and `view_for` against a viewer holding two seats.
- **Scripted test clients**, two or more, on `game-wire`: one acts, the others
  must see it. They are the drivers of WP A's component testing, the layer WP A
  is built against before it meets WP B's client; testing with WP B's client
  is component integration testing, on `release/1.0.0`.
- **An engine run both ways** — through the
  [in-process glue](71-06-engine.md#the-model) and through the external
  transport — on the same position, producing the same move.

A run against `localhost:3000` covers the external transport only: it
exercises HTTP, WebSocket, JSON and the rate limiter. The glue is covered by
the acceptance boxes about the in-process bot and about the same engine
playing the same move both ways.

## The journeys and rules it covers

[U1.2 Change my details](71-journeys-u1-u3.md#u12-change-my-details) as far as a rename reaches games, [U2.1 Create and start a game](71-journeys-u1-u3.md#u21-create-and-start-a-game), [U2.2 Arrange the seats](71-journeys-u1-u3.md#u22-arrange-the-seats), [U3.1 Accept or decline an invitation](71-journeys-u1-u3.md#u31-accept-or-decline-an-invitation), [U3.2 Take an open seat](71-journeys-u1-u3.md#u32-take-an-open-seat), [U3.3 Withdraw from my seat](71-journeys-u1-u3.md#u33-withdraw-from-my-seat), [U4.1 Take a turn](71-journeys-u4-u6.md#u41-take-a-turn), [U4.4 Leave a game in play](71-journeys-u4-u6.md#u44-leave-a-game-in-play) and
[U4.5 Abort a game](71-journeys-u4-u6.md#u45-abort-a-game), and the server's side of [U4.3](71-journeys-u4-u6.md#u43-chat-in-a-game), [U4.6](71-journeys-u4-u6.md#u46-remind-the-player-on-turn), [U5.2](71-journeys-u4-u6.md#u52-remove-a-game-from-my-list) and [U6.1](71-journeys-u4-u6.md#u61-force-end-a-game) to [U6.4](71-journeys-u4-u6.md#u64-delete-a-game), from [`71-functional.md`](71-functional.md): GAME-1 to GAME-12, RATE-1 to
RATE-3, TIME-3, RET-3, DEL-2, DEL-3, DEL-5, INV-2, INV-3, INV-5 to INV-8,
ADM-2 ([U6.4](71-journeys-u4-u6.md#u64-delete-a-game)), and the tests the
code review found missing (`71-test-approach.md`). INV-1 waits on #439's
verified addresses, and INV-4 is #439's.

## Its acceptance

[The test that proves each box](https://github.com/delphside/tile-lite-elite/issues/268#issuecomment-8228334674) is listed on #268.

- [x] **Claude** — every `GameCommand` arm, `Player` and `System`, has a test that it moves `version` (except `Hide` and `ReminderSent`, which save without moving it, and a `KeepRequested` (RET-3) or a second `Start`, either on a game Active or Finished, each answered with `GameAlreadyStarted` and saving nothing), and a refused one that it changes nothing
- [x] **Claude** — the round-trip property passes over generated `GameView`s, and `view_for` gives a viewer holding two seats both racks
- [x] **Claude** — each in-process bot task is handed only its seat's game, redacted for the bot's account, and is never answered 429; its one-game subscription joins the game's channel before it reads the game
- [x] **Claude** — a bot seated in a new game while the server runs plays it: the game's start makes a bot task and a bot object for each bot seat (`ensure_bot`), and the bot plays when its seat comes on turn
- [x] **Claude** — a game already on an in-process bot's turn at the server's start-up is played
- [x] **Claude** — a bot holding two seats in one game plays each seat through its own bot task
- [x] **Claude** — an event for one game reaches no socket of another game
- [x] **Claude** — a deleted game (the sweep or `admin_delete_game`) ends the bot tasks and bot objects of its seats
- [x] **Claude** — a slow receiver reads the newest state and skips the stale ones, and is given neither an error nor a disconnect
- [x] **Claude** — a game in which one listed bot holds every seat (a bot showdown) settles with a net rating change of zero for that bot
- [x] **Claude** — two seats of one listed bot share one account and one rating per edition
- [x] **Claude** — a scripted second client sees every change the first makes, invitations included, within one update
- [x] **Claude** — the same engine plays the same move through the glue and through the external transport
- [x] **Claude** — a bot's account has no `email` and no `password_hash`; reading a `players` row that is a bot with either, or a human without both, is an error; and a password sign-in to a bot account always fails
- [x] **Claude** — registering, or renaming to, a display name ending in `(bot)` or in a look-alike of it is refused, by the test in [*A bot account's `players` row*](71-09-open-questions.md#open-questions-about-the-shapes): `Alice (Bot)`; `ALICE (BOT)`; `Alice (bot)` with trailing spaces; `Alice(bot)`; `Alice (bοt)` with a Greek omicron; `Alice（bot）` with full-width brackets; and `Alice\u{00A0}(bot)` with a no-break space. A display name that the test does not match is not refused as a bot's: `Zed bot` and `Robot` succeed, and `Zed (bots)` is refused only for its brackets ([4.2.5](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.5-authentication.md#display-names))
- [x] **Claude** — `server --list-bot-names` lists every existing player the same test matches and changes nothing
- [x] **Claude** — a listed bot named `<engine> (bot)` finds the account the migration made, with its ratings; and a player whose name, lower-cased with trailing spaces ignored, ends in a space and `(bot)` stops the migration before it commits, naming the account
- [x] **Claude** — an engine's `start` refuses a level of 0 or above its maximum, a bot list giving one stops the server at start-up, an engine starts at its default when the bot list gives none, and one with a maximum of 1 plays at level 1
- [x] **Claude** — G1: a bot seat the start renumbers is given its bot object after the renumbering and plays on its new number
- [x] **Claude** — G2: a bot object ends on the first view that shows its game finished or aborted, and none is made at start-up for a game already over
- [x] **Claude** — G4: a bot list naming an account that does not exist, an engine not compiled in, or a level outside that engine's range, stops the server at start-up naming the setting, and deleting a listed bot's account is refused
- [x] **Claude** — G5: hiding a game and sending a reminder each log a row with the next `seq` and the version unchanged
- [x] **Claude** — G6: a bot's move whose save fails is submitted once more after `Retry-After` and applied if that save succeeds; a second failure leaves the seat on turn
- [x] **Claude** — the start drops spent seats, renumbers the rest and checks GAME-3 again after the drop, refusing a game left with fewer than two seats
- [x] **Claude** — every score change is a move record: a finishing turn's `GameEnd` carries one rack adjustment per seat it changes, and each seat's score equals the sum of its records' `score_delta`
- [x] **Claude** — ratings settle once, on `Finish::Played`; an abort, by the creator or a force-end, records no result and changes no rating
- [x] **Claude** — an abort cancels the game's pending invitations
- [x] **Claude** — a person's move whose save fails answers 503 with `Retry-After`, reloads the game and publishes nothing; a reader that finds `unsaved` reloads first; a failed reload answers 503 to every message until one succeeds
- [x] **Claude** — every applied change, and a game's creation, appends one `game_events` row with its version, and a duplicate (`game_id`, `seq`) is refused
- [x] **Claude** — a pre-start event in the log, a chat included, names the seat by its id, and still names the right seat after a swap and after the start
- [x] **Claude** — deleting a game deletes its seats, invitations and log rows, sets `rating_history.game_id` to null, and a rating point with no game reads as no game (#66)
- [x] **Claude** — a message to a game after its deletion is answered as for a game that does not exist and saves nothing: the deleter takes the game's lock and sets `deleted`
- [x] **Claude** — the Game service refuses every message from a caller its table does not allow, and changes nothing, all under the game's lock: before `apply`, a force-resign, abort, seat change, start or keep from anyone but the creator (GAME-6, RET-3), a withdrawal by anyone but the creator or the seat's player (GAME-9), and a hide of another player's seat, or of no seat by anyone but the creator; inside `apply` ([71-03](71-03-version.md#the-message)), a hide by a player still claimed or playing in a game not over, a seatless creator's hide before the game is over, an accept or decline by anyone *Who may accept* excludes, a decline of an open seat by a stranger, an accept or decline of an `Invited` seat with no addressee, and chat by anyone 71-03's table excludes (the player of a `Declined` or `Withdrawn` seat holding no other seat that qualifies, or anyone holding no seat who is not the creator; GAME-12); the addressee's accept and decline, a stranger taking an open seat, the creator's withdrawal, a hide by a player who has withdrawn or resigned from a game still running, and a seatless creator's hide of a finished game succeed; and the log row of an applied message records its sender in `actor_id`
- [x] **Claude** — DEL-2, DEL-3 and DEL-5: deleting an account is refused where it created a game, holds a seat or was invited, with the game Waiting, Active, Finished and Aborted, with its seat withdrawn, resigned or timed out, with an invitation it declined (also after the start has dropped that seat), and with the game hidden from its list; the deletion succeeds once those games are deleted
- [x] **Claude** — the migration keeps every rating row under its new (`player_id`, `edition`) key, except a `player` rating or history row whose account is gone, which it leaves out (DEL-7), and fails on any other foreign-key violation; and the first save after it writes `schema_version` 1 (#253, #302)
- [x] **Claude** — a rename reaches every game whose stored state names the player (#80 *Changing your display name does not reach other clients*): as a seat's player (a `Declined` or `Withdrawn` seat included), as an `Invited` seat's addressee, as the creator and as a chat entry's author, in a game Waiting, Active, Finished and Aborted; each such game's version moves once and its log gains a `user_details_updated` row with the player in `actor_id`; a game that does not name the player when the message would reach it, whether it never did or has stopped, is sent nothing, and its version, log and subscribers are unchanged; and a rename to the same name sends nothing ([71-09](71-09-open-questions.md), *A change to user details is a `SystemMessage` like any other*)
- [x] **Claude** — a keep on a `Waiting` game sets `last_activity_at`; a chat, a hide and a rename do not (RET-3)
- [x] **Claude** — `engine_limit` bounds parallel searches, and a search's time starts once its permit is held (#429, D62)
- [x] **Claude** — each `ApplyError` variant and each sender-check refusal maps to the `Reason` that [4.4.3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.3-api-schema.md) gives it, which several may share ([71-05b](71-05b-wire-types.md#the-error-body-shared-by-every-endpoint)), in #402's body; a failed save is `ServiceBusy` with `Retry-After`, and a deleted game `GameNotFound`
- [x] **Claude** — a reconnect yields the game's current view, with no `because` (#142)
- [x] **Claude** — G7: `POST /games/{game_id}/suggest` is gone, answering 404, and nothing in the server calls the code it ran
- [x] **Claude** — `turn` moves on a place, a pass and an exchange, and on no other change; each published state's `because` is board for a placement, periphery for a chat and game for the rest, and a reconnect carries none
- [x] **Claude** — an illegal exchange and a placement out of turn are each refused with racks, bag, `version`, `turn` and the log unchanged and nothing published, and the same seat's legal move then applies
- [x] **Claude** — a timeout, a force-end and a sweep's deletion publish through the same path as a request: subscribers to the game get the new state, or `GameRemoved` and a closed socket
- [x] **Claude** — GAME-3 at creation: a create with one seat, or none, is refused and creates nothing, and with two it succeeds; WP B then changes the rule and this test ([its box](71-test-wp-b.md#its-acceptance))
- [x] **Claude** — GAME-9: a create or an added seat naming an account that does not exist is refused and leaves no game or seat behind, and naming an existing account succeeds
- [x] **Claude** — GAME-9: a spent seat stays spent: accept, decline and withdraw on a `Declined` or `Withdrawn` seat are refused, and inviting the same player again adds a new `Invited` seat
- [x] **Claude** — GAME-9, one invitation per seat: for an `Invited` seat of each kind (by name, by email, open), no message changes its `Invitation` or its invitation ID, or gives it a second invitation: the seat keeps one `game_invitations` row and no more than one invitation is delivered for it (one email in the mail sink for a seat by email, one notification for a seat by name), while an accept or a decline by its link changes only the seat's state and player (INV-2); `POST /games/{game_id}/invite` answers 404, and nothing in the server calls the code it ran; and a new seat for the same player or address, after a decline or alongside a seat still `Invited`, is added with a new invitation ID and a second invitation sent, while the first seat keeps its own
- [x] **Claude** — the start is refused while any seat is `Invited` and succeeds once it is answered or withdrawn; a second start on a game Active or Finished is answered with the game's state (200 over HTTP) and the informing reason `GameAlreadyStarted`, moves no `version`, writes no log row and publishes nothing, and a start on an Aborted game is refused (400 over HTTP) with `GameAborted` and changes nothing; after the drop the turn order is the swapped order
- [x] **Claude** — once a game has left `Waiting` (Active, Finished, Aborted), adding, accepting, declining, withdrawing and swapping a seat, and answering a link, are each refused with `GameNotWaiting` (an accept or decline, by message or by link, on an Aborted game with `GameAborted`), and each succeeds on a `Waiting` game
- [x] **Claude** — GAME-8: a creator holding no seat adds, withdraws, swaps, starts, force-resigns, keeps, chats and aborts, and the view shows the creator to the players (GAME-12)
- [x] **Claude** — GAME-10 and INV-3: two players taking one open seat, or accepting one link, at once, exactly one is seated and the other is told it is no longer available with nothing changed; a player already seated in the game may take an open seat; every signed-in player finds the game in the server's list of games with an open seat while the seat is open, and it leaves that list once the seat is taken or withdrawn, or the game leaves `Waiting`
- [x] **Claude** — GAME-4: a player holding two seats is told which seat is on turn, and an invitation to each of them is answered separately
- [x] **Claude** — INV-2 and INV-3, a link's accept: signed in, it moves the seat from `Invited` to `Claimed` for that account in one version and one `InvitationAccepted` log row naming the account, and answers with the game and the seat; without a session it is refused with 401; sent again by the same account it answers 200 and changes nothing, and by another it is refused with `InvitationNotAvailable`; the message route still refuses an accept or a decline of an unanswered emailed seat; the preview answers with no session, and following the link any number of times leaves the seat, the version and the log unchanged
- [x] **Claude** — INV-2 and INV-3, a link's decline: with no session, with one and with an expired one it answers 204, spends the seat, names no account in the seat, the log row or the invitation's record, and leaves the game in nobody's list but its members'; a second decline, an accept after it and a decline after an accept are each refused with `InvitationNotAvailable`; an accept and a decline at once leave one winner; neither answer works for the ID of a named or an open seat's invitation
- [x] **Claude** — a frame whose event has a `kind` this build does not know is read, with the event as `Unknown` and the game's state intact
- [x] **Claude** — INV-6: the creator's view shows the typed address, on a declined emailed seat too, the preview shows it to a holder of a link still unanswered and in no other answer, and no log line holds it, except the one `debugOnly` event that [4.4.7](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.7-log-events.md) declares, which production doesn't log; another player's view shows an invited seat with no address, and a declined emailed seat with none, no view but the addressee's own shows the addressee of an emailed seat before acceptance; no game's view shows the invitation ID; and inviting answers the same for an unknown address, the creator's own and a seated player's
- [x] **Claude** — GAME-2: a resignation, a force-resign or a timeout leaving one seat `Playing` finishes the game as `Played`, and one leaving two lets it go on; the scoreless limit and an empty bag with an empty rack also finish it as `Played`
- [x] **Claude** — GAME-7 and TIME-3: a seat past its move time limit becomes `Departed`, timed out, and a seat within it does not, nor one at exactly the limit (TIME-3's *exceeds*); a timeout, a resignation and a force-resign each return the seat's tiles to the bag
- [x] **Claude** — RATE-2: in a three-seat game, a seat that resigned is ranked below and rated against every seat that finished; in a four-seat game where two resign and the earlier resigner holds the higher score, the later resigner ranks above the earlier, and both rank below both seats that finished (today's order, in `stats.rs`'s `settle_ratings`, kept)
- [x] **Claude** — RATE-3: a seat that timed out or was force-resigned has no rating change, is not ranked, and the others' changes equal those of the same game played without it
- [x] **Claude** — a bot comes on turn and plays after a timeout and after a force-resign hands it the turn, not only after a move
- [x] **Claude** — an engine search that returns an error, panics or runs past `ENGINE_TURN_TIMEOUT` leaves its seat on turn and the game playable, nothing is returned to the human whose move started it, and a later legal move applies (supersedes #582 *#71 WP G: Test for the engine move timeout*)
- [x] **Claude** — a bot move whose game was aborted, or whose seat was retired, during its search is refused on arrival and changes nothing
- [x] **Claude** — GAME-1: an abort from `Waiting` freezes `Invited` and `Claimed` seats, and one from Active freezes `Playing` and `Departed` seats; afterwards every play and seat message is refused and a chat is still accepted; an abort of a Finished or an Aborted game is refused with `GameOver` and leaves its ratings as they were
- [x] **Claude** — an invitation to an aborted game: after an abort from `Waiting`, the addressee's accept and decline and the link's accept and decline are each refused with `GameAborted`, change nothing, and the invitation's page says so to anybody but the seat's holder; `GameAborted` also answers a seat declined, a seat withdrawn, and a link accepted by another account, before the abort; the same on a `Waiting` game succeeds
- [x] **Claude** — GAME-11: a force-end of a game not started or in play aborts it with the seats as they stand, cancels its pending invitations and leaves the `Aborted` event's log row with the administrator in `actor_id`, where a creator's own abort names the creator; and one of a game already over is refused
- [x] **Claude** — GAME-12: an `Invited` seat's addressee can post in a game `Waiting`, and is refused once it is aborted; the creator and the player of a `Claimed` seat can each post in a game `Waiting` or aborted from `Waiting`, and the player of a `Playing` or `Departed` seat in a game Active, Finished or Aborted; the player of a `Declined` or `Withdrawn` seat, and anyone holding no seat, is refused, and the same player once given a new `Invited` seat in that game can post; 1,000 characters are accepted, and 1,001 characters or a blank message are refused
- [x] **Claude** — RET-3: adding, withdrawing, swapping, accepting and declining a seat, by message and by link, each set `last_activity_at`, and a reminder sent does not; a keep on a game Active or Finished is answered with the game's state (200 over HTTP) and the informing reason `GameAlreadyStarted`, moves neither `version` nor `last_activity_at`, writes no log row and publishes nothing; a keep on an Aborted game is refused (400 over HTTP) with `GameAborted` and changes nothing
- [x] **Claude** — ADM-2: `admin_delete_game` refuses a game in play and changes nothing, and deletes a game not started and a game over
- [x] **Claude** — no state or event sent to a client says which account did something beyond the seat's own player, except a chat's author (a chat entry in the state, and `ChatPosted`) and the renamed player (`UserDetailsUpdated`): the state's `players` names, as a lookup only, every player that the game mentions (seats' players, addressees, the creator, chat authors and event subjects) and this viewer may know of: an emailed seat's addressee only to themself, and chat authors only to those who may read the chat; an event about a seat names the seat, so a creator's force-resign (`ForceResigned`) names no creator; a force-end's `Aborted` names no administrator; and the log row's `actor_id` records who acted ([71-05b](71-05b-wire-types.md#the-game-on-the-wire))
- [x] **Claude** — `view_for` gives a viewer's own racks as `Visible` and every other as `Hidden` with its tile count, gives a seatless viewer no rack, and tells a hidden rack from an empty one
- [x] **Claude** — the migration deletes every game and its moves, messages, seats and invitations, keeps every `players` and `sessions` row and every `rating_history` row whose account exists, moves each engine's rating rows to its new bot account, which the listed bot finds at start-up, and makes each player's existing rating English (International)'s, with other editions starting at 1500
- [x] **Claude** — the mixed roster: one game with an own seat, a bot, a named, an emailed and an open seat goes through creation, a resignation, a timeout, an abort and deletion in the lifecycle suite
- [x] **Claude** — #106: inviting yourself by name gives a `Claimed` seat, as the creator's own seat is ([71-04](71-04-seats.md#how-a-seat-is-filled))
- [x] **Claude** — a seat by name that names a listed bot's account becomes that bot's seat, `Claimed`, and the bot plays it, with no invitation sent; one naming a bot's account absent from the bot list is refused with 400 `BotNotInvitable`, on `POST /games` and on `SeatAdded`, and changes nothing ([71-04](71-04-seats.md#how-a-seat-is-filled))
- [x] **Claude** — DEL-5 and #105: before the start a game is in the list of its creator, of each seated player and of each unanswered invitee, and in no one else's; a player who declines, or whose seat is withdrawn by themselves or by the creator, finds the game gone from their list in the same change, with that seat's hide set, and, unless they are the creator or hold another seat, opening the game then answers 403 ([71-09](71-09-open-questions.md), *May a player whose seat was declined or withdrawn open the game?*); a creator withdrawing from their own seat keeps the game on their list; and everyone seated at the start keeps the game on their list, after a resignation or a timeout too, until they hide it ([71-03](71-03-version.md#one-version-moved-in-one-place))
- [x] **Claude** — INV-8: for a spent link the server answers with who sent the invitation and that it is no longer available, and never names the account that took it; the account that accepted it, signed in, is given its game instead, with the game Waiting, Active, Finished or Aborted, and its seat departed after the start too, while anybody else is told that the game has started or was aborted; once that seat is withdrawn, by its player or by the creator, that account is answered as anybody else is: no longer available while the game is Waiting, started once it has started, and aborted once it is aborted

## Tests left to the bot client harness

The seat-list watch and the subscription over every seated game
arrive with #10 *Bot client harness*
([71-06](71-06-engine.md#how-the-event-stream-uses-watch)), and their tests are
in [#10's test approach](https://github.com/delphside/tile-lite-elite/issues/10),
under *Component tests — the seat-list watch*.
