# 71 Documents this changes

This file holds the documents the change edits, and the two diagrams that move
into 1.2 as it lands. It follows
[`71-09-open-questions.md`](71-09-open-questions.md), and is the last file of
the technical design; the test approach,
[`71-test-approach.md`](71-test-approach.md), follows.

Each of these is edited on this branch, in the commit that makes it true, so
no commit describes a system that does not exist. The two diagrams in this
file are the exception the change-note convention allows: they are the agreed
design before there is code, and they move into 1.2 as it lands.

## 1.2 — the move sequence

Today's diagram has the engine's turn happening *inside* the human's request,
which is the arrangement this change exists to undo. The bot's move is no
longer part of anybody else's request:

```mermaid
sequenceDiagram
  participant P as Player Client
  participant S as Server API
  participant G as Game Service
  participant RS as Rules (server's own copy)
  participant E as Event Stream
  participant L as In-process Glue
  participant B as Bot
  participant RB as Rules (bot's own copy)

  P->>S: submit move
  S->>G: forward request
  G->>RS: revalidate and score
  RS-->>G: legal / score
  G->>G: apply, bump to version N
  G->>E: publish version N
  G-->>S: updated state
  S-->>P: confirmed at version N

  Note over S,B: the request is over — the bot's turn is not part of it

  E--)L: publish version N, the full state, to the game's channel
  Note over E,L: updates_for redacts per recipient, to the glue and to each socket
  L--)B: on event
  B->>RB: search, holding no lock
  B->>L: submit move
  L->>G: call as the bot's account — revalidate, the game may have moved
  G->>G: apply, bump to version N+1
  G->>E: publish version N+1
  E--)P: publish version N+1
```

The confirmation to `P` matters as much as the published state: a client that
has submitted a move waits for its own answer before submitting another, which
is what makes concurrent submissions from one client a non-question.

## 1.2 — the component diagram

`Engine Proxy` goes. An engine reaches the game as a client does. In the
harness or on somebody's laptop it comes through the API. In the server it
comes through the [glue](71-06-engine.md#the-model), which joins under
the Transport API at
[two calls](71-06b-engine-bots.md#what-changes-who-calls-it),
`updates_for` to hear and the Game service's submit function to act, so it
sits below the rate limiter:

```mermaid
flowchart LR
  subgraph Clients
    Web[Web Client]
    Desktop[Desktop Client]
    Cli[CLI Client]
    Mobile[Mobile Client]
    Bot[Bot Client<br/>— alone or in the harness]
  end

  subgraph Server
    Api[Transport API]
    Events[Event Stream<br/>— a channel per game]
    Glue[In-process Glue<br/>— joins under the Transport API<br/>at two calls]
    Updates[updates_for<br/>— redacts per viewer]
    Game[Game Service]
    Rules[Authoritative Rules Engine]
    InProc[In-process Bot<br/>— a client without the socket]
    Registry[Engine Registry]
    Store[Game Store]
  end

  subgraph Shared Logic
    SharedRulesClient[Shared Rules Library<br/>— compiled into each client]
    SharedRulesServer[Shared Rules Library<br/>— compiled into the server]
  end

  Web --> Api
  Desktop --> Api
  Cli --> Api
  Mobile --> Api
  Bot --> Api
  InProc --> Glue

  Api --> Game
  Api --> Updates
  Updates --> Events
  Game -->|publish| Events
  Glue --> Game
  Glue --> Updates
  Game --> Store
  Game --> Rules
  InProc --> Registry
  Rules --> SharedRulesServer
  InProc --> SharedRulesServer
  Web --> SharedRulesClient
  Desktop --> SharedRulesClient
  Cli --> SharedRulesClient
  Mobile --> SharedRulesClient
  Bot --> SharedRulesClient
```

The registry stays, resolving which engine an account runs, but it is reached
from the in-process bot rather than sitting between the game and the engines.
The Game service publishes each change to the Event stream.

## The reference documents

| Document | What changes |
| --- | --- |
| [4.4.1 Configuration](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.1-configuration.md) | `TILE_LITE_ELITE_BOTS` (proposed), the list of bots the server runs in-process; `TILE_LITE_ELITE_TEST_VERSION`, the name of the version under test, and how a Preview deploy is given it |
| [4.4.2 Database Schema](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.2-database-schema.md) | `game_invitations` reduced to the record of who was asked; `player_ratings.subject_kind` removed; `game_moves`; `game_events`, with `actor_id` holding a `players.id`, the literal `administrator` or null; the additive migrations after the rebuild ([71-08](71-08-storage.md#database)); foreign keys and the delete behaviour they enforce, with `rating_history.game_id` set null when its game goes |
| [4.4.3 API Schema](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.3-api-schema.md) | the seat and rack DTOs, `ViewerAccess`, structured events, the `call_off`, `edition_changed` and `move_time_limit_changed` messages with the refusals of each and of `abort`, the kinds of chat entry, `RatingPointDto.game_id` optional, `edition` on `RatingPointDto` and `PlayerStatsDto`, `rating_before` on `RatingPointDto`, the `GameInPlay` reason, `test_version` on `HealthDto`, `start` on `CreateGameRequest`, the api major version |
| [4.4.4 snapshot_json](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.4-snapshot-json-schema.md) | the schema version field, seat shape, the kind of a chat entry, the event log |
| [4.4.5 Data Dictionary](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.5-data-dictionary.md) | every game field that moves between snapshot, DB and DTO |

Each carries a freshness stamp, so each needs re-verifying against the code
rather than editing from this design — the design says what was agreed, and the
stamp claims what was checked.

Four documents describe the current arrangement and will contradict this one
until they are revised:
[4.1.1 Architecture](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.1-architecture.md)'s
*Engines*, which says engines run only on the server, in-process;
[4.2.3 Engine Interface](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.3-engine-interface.md),
which already points to this change for taking the engine out of the server;
[4.2.4
Persistence](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.4-persistence.md)
on how game state is written, and foreign keys and the snapshot's schema
version; and
[4.2.7 Seats And Invitations](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.7-authentication-and-invitations.md)
on invitations as their own lifecycle.

And
[4.1.0 Rules](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md)
gains what this settles:

- user details — name, email, rating — are always a lookup, never copied into
  game data, and changing them bumps and republishes every game that names
  that player ([*Open questions*](71-09-open-questions.md#open-questions))
- a seat invited by name must name a registered account, checked when the seat
  is added, which is also when its invitation is sent
- declining and withdrawing are final for that seat, and starting the game
  clears them
- GAME-3 becomes (owner, 2026-12-28): *A game needs at least two occupied seats
  to start (`MINIMUM_SEATS`). Before that it may have any number, including none.
  A game is saved, meaning it is still in its creator's games list after they
  log out or close the page and come back, once it starts, or once anyone other
  than its creator or a bot has been invited. Until then it stays in the list only
  while they are logged in on that tab.* The row for `MINIMUM_SEATS` in 4.4.1 takes
  over why it is never below two: GAME-2 would end a one-seat game on its first
  turn, with that seat the winner. `POST /games` in 4.4.3 says that a create with
  no seat is refused ([*Setting up a game*](71-07-client.md#setting-up-a-game))
- GAME-9 widens: a seat has one invitation, fixed when it is added, and never
  a second; inviting again takes a new seat, and a reminder of an unanswered
  invitation, were one built, is the same invitation on the same seat (owner,
  2026-11-16)
- bots hold accounts, and an external client authenticates as a person before
  assuming a bot
- how many tiles each opponent holds is public
- who a game belongs to (new GAME-15), as nested lists: an invitee (an
  Invited seat's player while the invitation is pending), an active
  participant (the creator, or a Claimed, Playing, Winner or Defeated seat's
  player), an inactive participant (a Departed seat's player, not active
  another way), a participant (active or inactive) and a member (participant
  or invitee); a finished game's Playing seats become Winner, ranked first or
  joint first, or Defeated, ranked by score; DEL-2, DEL-5 and GAME-12 use the
  terms, and nothing they allow changes (owner, 2026-12-18, 2026-12-20 and
  2026-12-21); the `game_participants` table keeps its name and holds every
  seat
- an administrator's force-end aborts a game not yet over, as the creator may
  (GAME-11), and an aborted game, whoever aborted it, records no result and
  changes nobody's rating (RATE-1; owner, 2026-12-21)
- membership is a player's: a player is an active participant when any of
  their ways makes them one, so one holding a Departed and a Playing seat
  (GAME-4) is active and may not hide the game before it is over
- who a game is listed to (DEL-5): its members; a member may hide it once it
  is over, and an inactive participant sooner, so the creator hides it only
  once it is over (owner, 2026-11-16, 2026-12-17 and 2026-12-20)
- a game cannot start while any seat's invitation is unanswered (GAME-9;
  owner, 2026-12-17)
- aborting, by the creator or by an administrator's force-end, cancels every
  pending invitation, and nothing about a seat can be invited, accepted or
  claimed once the game has started
- a seat by name that names a listed bot's account becomes that bot's seat, as
  naming yourself does (#106), and one naming an unlisted bot is refused
  (owner, 2026-12-17)
- GAME-1 becomes (owner, 2026-11-16 and 2026-12-29): *The creator may call off a
  game that has not started, and abort one that is in play. Either ends the game
  at once, with every seat frozen as it stands (GAME-15), and cancels every
  invitation still pending on its seats. A game already over can be neither called
  off nor aborted, and the ratings it settled stand.*
- DEL-5 gains (owner, 2026-12-29): *Calling off a game (GAME-1) also takes it off
  its creator's list. A player who had joined keeps it, shown as called off, until
  they hide it.*
- GAME-5 and GAME-15 name a game called off with one aborted, and GAME-11 says
  that the administrator's abort applies before the start as after it
- GAME-12: a game's members may chat (owner, 2026-11-16 and 2026-12-20), and the
  game itself adds an entry when its terms change (GAME-19); undo's rules add
  the pause and the turn reset
- GAME-19, new (owner, 2026-12-29): *Until the game starts its creator may change
  its edition and its move time limit, within TIME-2. Players who have joined keep
  their seats and may withdraw, and the chat says what each was changed to.*
  GAME-16 to GAME-18, GAME-20 and GAME-21 are [undo's](71-13-undo.md#the-rules-proposed)
- RET-3 counts a change of edition or time limit as activity (design authority,
  2026-12-29)
- a display name that ends in `(bot)` or looks like one, by the test in
  [*A bot account's `players` row*](71-09-open-questions.md#open-questions-about-the-shapes),
  is a bot's: registration and a rename refuse one (owner, 2026-11-16;
  look-alikes, owner, 2026-12-17)
- RET-3's keep matters only before the start; after it, a keep does nothing
  and the creator is told the game has already started, not given an error
  (owner, 2026-11-16)
- inviting yourself by name gives your own seat, claimed (#106); your own
  address is invited like any other (owner, 2026-11-16)
- a player whose seat is declined or withdrawn, by themselves or by the
  creator, loses the game from their list at once (#105 *withdrawing should
  immediately hide the game*; owner, 2026-11-16 and 2026-12-17); a creator
  withdrawing from their own seat keeps it (the creator exception, owner,
  2026-12-17)

Undo's rules land with WP E, from
[`71-13-undo.md`](71-13-undo.md#the-rules-proposed).

## What WP C changes

| Document | What changes |
| --- | --- |
| [4.1.0 Rules](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md) | RET-3 loses its *not built* note and names its settings; what the owner agrees of the rules [71-11](71-11-additional-lifecycle.md#rules-the-owner-is-asked-to-agree) and [71-12](71-12-notifications.md#rules-the-owner-is-asked-to-agree) propose |
| [4.2.4 Persistence](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.4-persistence.md) | the waiting game's row in its retention table is built |
| [4.2.5 Authentication](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.5-authentication.md) | the difference rows for NOTE-1's phone notifications and TIME-4 go; ending sessions ends subscriptions |
| [4.3.4 Production Environment](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.4-production-environment.md) | `users delete --force` |
| [4.4.1 Configuration](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.1-configuration.md) | the VAPID variables, the countdown's and notifications' settings, NOTE-1's table in code |
| [4.4.2 Database Schema](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.2-database-schema.md) | `push_subscriptions` and `notification_preferences` gain their readers |
| [4.4.3 API Schema](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.3-api-schema.md) | the new routes, fields and reason, the client's `looking` frame, a minor api version |
| [4.4.4 snapshot_json](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.4-snapshot-json-schema.md) | the next `schema_version` |
| [4.4.5 Data Dictionary](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.5-data-dictionary.md) | the new fields |
