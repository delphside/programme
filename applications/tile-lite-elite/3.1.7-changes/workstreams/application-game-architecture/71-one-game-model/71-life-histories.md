# 71 Entity life histories: WP A

**What every event does to every entity WP A adds or changes**, so a case
nobody walked through shows as a marked cell rather than a review finding. It
is the first use of
[#542](https://github.com/delphside/tile-lite-elite/issues/542), SSADM's
entity/event matrix and entity life history, tried here before the rule is
written into docs/1.2.

The entities and events come from [`71-02-overview.md`](71-02-overview.md),
[`71-03-version.md`](71-03-version.md), [`71-04-seats.md`](71-04-seats.md),
[`71-05-wire.md`](71-05-wire.md), [`71-08-storage.md`](71-08-storage.md) and
[`71-06-engine.md`](71-06-engine.md), [`71-06b-engine-bots.md`](71-06b-engine-bots.md), and the journeys and lifecycles in
[`71-functional.md`](71-functional.md). This file adds no design of its own
except where the design gave no answer: each of those is a numbered gap under
[*Gaps the matrix found*](#gaps-the-matrix-found), with its proposed answer, and
the design documents change once it is agreed.

Issue numbers are Tile Lite Elite's unless written otherwise. WP A's one-off
migration, which deletes every game and rekeys the ratings, is not an event in
the life of any entity here and is left out.

## The entities

| Entity | Kind | One per | Where it is defined |
| --- | --- | --- | --- |
| Game | stored | game | `GameSession`, [`71-03-version.md`](71-03-version.md#the-session) |
| Seat | stored | seat of a game | `Seat`, [`71-04-seats.md`](71-04-seats.md#the-seat) |
| Invitation | stored | invited seat | `Invitation`; `game_invitations`, [`71-08-storage.md`](71-08-storage.md#database) |
| Log row | stored | applied change | `game_events`, [*Open questions*](71-09-open-questions.md#open-questions) (D61) |
| Rating | stored | account and edition | D58; `rating_history`, [`71-08-storage.md`](71-08-storage.md#database) |
| Game entry | runtime | game in memory | the games map, its per-game lock and the `unsaved` flag, [*One version, moved in one place*](71-03-version.md#one-version-moved-in-one-place) and [*The one handler*](71-03-version.md#the-one-handler) (D69, D70) |
| Game watch | runtime | game in the server's map | Event stream registry, [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| Seat-list watch | runtime | account | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| Subscription | runtime | call of `updates_for` | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| WebSocket task | runtime | open socket | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| Bot task | runtime | bot seat of a game under way | [The model](71-06-engine.md#the-model) |
| Bot object | runtime | bot task | `Bot<InProcessLink>`, with its `EnginePlayer`, [The model](71-06-engine.md#the-model) |
| Search permit | runtime | search or hint running | `engine_limit`, [How the engine uses the blocking pool](71-06-engine.md#how-the-engine-uses-the-blocking-pool) (D62) |

## The events

| ID | Event | From |
| --- | --- | --- |
| E1 | the server starts | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| E2 | the server stops | — |
| E3 | a game is created, with its seats | U2.1 |
| E4 | a seat is added: a bot's `Claimed`, any other `Invited` | U2.2 |
| E5 | an invitation is passed to the account that verifies its address (#439 *Player interactions*) | INV-2, INV-4 |
| E6 | an invitation is accepted, in the application or by its link, or an open seat taken | U3.1, U3.2 |
| E7 | an invitation is declined, in the application or by its link | U3.1 |
| E8 | a seat is withdrawn | U2.2, U3.3 |
| E9 | two seats are swapped | U2.2 |
| E10 | the game starts: spent seats dropped, the rest renumbered, racks dealt | U2.1 |
| E11 | a word placed, a pass or an exchange | U4.1 |
| E12 | a suggestion is asked for | U4.2 |
| E13 | a chat message is posted | U4.3 |
| E14 | a player's details change, sent once per game they are in | U1.2 |
| E15 | a seat resigns, is force-resigned or times out, and the game goes on | U4.4 |
| E16 | the game finishes | U4.1, U4.4 |
| E17 | the creator calls off or aborts, or an administrator force-ends | U2.4, U4.5, U6.1 |
| E18 | a keep is asked for | RET-3 |
| E19 | a player hides the game from their list | U5.2 |
| E20 | a reminder is sent | U4.6 |
| E21 | the game is deleted: RET-1, RET-3 or `admin_delete_game` | U6.3, U6.4 |
| E22 | a game message is refused | [The one handler](71-03-version.md#the-one-handler) |
| E23 | a save fails and the game is reloaded | D69 |
| E24 | a WebSocket opens on a game | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| E25 | a WebSocket closes | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| E26 | a receiver falls behind | [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| E27 | a bot's search ends: a move, a failure or the search time limit | [How the engine uses the blocking pool](71-06-engine.md#how-the-engine-uses-the-blocking-pool) |
| E28 | an account is deleted | U6.2 |
| E29 | the edition or the time limit changes before the start | U2.3 |

## The matrix

C creates, U updates, D deletes, R reads, and — leaves the entity alone. A
code in brackets, (G1) to (G7), names the gap whose answer fills the cell, and
(#10) marks a column, a cell or the part of a cell after it that comes with #10
*Bot client harness*.

### Stored entities

| | Game | Seat | Invitation | Log row | Rating |
| --- | --- | --- | --- | --- | --- |
| E1 | R, as each is first used (#408 *#291 WP D Del 5 of 6: Game storage in memory and database*) | — | — | — | — |
| E2 | — | — | — | — | — |
| E3 | C, version 1 | C, each | C, each invited seat | C | — |
| E4 | U | C | C, an invited seat | C | — |
| E5 | U | U `Invited` addressee | U addressee | C | — |
| E6 | U | U `Invited → Claimed` | U answered | C | — |
| E7 | U | U `Invited → Declined` | U answered | C | — |
| E8 | U | U `→ Withdrawn` | U closed, link dead | C | — |
| E9 | U | U `number`, both | — | C | — |
| E10 | U `Active` | D spent; U renumbered; U `Claimed → Playing` | — (the record stays for DEL-2) | C | — |
| E11 | U | U rack, score | — | C | — |
| E12 | — (not in WP A, G7) | — | — | — (not in WP A, G7) | — |
| E13 | U | — | — | C | — |
| E14 | U, version only | — | — | C | — |
| E15 | U | U `Playing → Departed` | — | C | — |
| E16 | U `Finished` | — (frozen) | — | C | U, settled; a bot playing only against itself nets zero |
| E17 | U `Aborted`, by the creator or an administrator's force-end, and `removed_by_creator` too where the creator calls it off; no result, no rating change | — (frozen) | U, pending ones cancelled | C | — |
| E18 | U, version and `last_activity_at` | — | — | C | — |
| E19 | U, saved, version unchanged; `removed_by_creator` for the creator's hide once the game is over, seated or not; before the end, a creator's hide of a seat they have left sets only that seat's hide | U `hidden_by_player`, for a seat's player | — | C, keyed by `seq` (G5) | — |
| E20 | U, saved, version unchanged | U `reminder_sent_turn` | — | C, keyed by `seq` (G5) | — |
| E21 | D | D | D | D | U, `game_id` set null; the history stays |
| E22 | — | — | — | — | — |
| E23 | U, from the stored row | U, from the stored row | — | — | — |
| E24 | R | R | — | — | — |
| E25 | — | — | — | — | — |
| E26 | — | — | — | — | — |
| E27 | as E11, E22 or E23 | as E11, E22 or E23 | — | as E11, E22 or E23 | — |
| E28 | R, refused if any game names it; U, by the `AccountDeleted` sweep, which releases a creator field still naming it | U, released by the sweep if it still names the account | D, sent and received | C, `PlayerReleased`, for each game the sweep changes | D, with its history |
| E29 | U, terms, board and bag, a chat entry and `last_activity_at` | — | — | C | — |

### Runtime entities

| | Game entry | Game watch | Seat-list watch (#10) | Subscription | WebSocket task | Bot task | Bot object | Search permit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | C, as each game is first used (#408 *#291 WP D Del 5 of 6: Game storage in memory and database*) | C, as each game is loaded (`open_feed`) | — | C, per bot seat of a game under way: that game's view | — | C, per bot seat of a game under way (`resume`); a bad list stops start-up (G4) | C, per bot task; none for a game already over (G2) | — |
| E2 | D | D | D | D | D | D | D | D, the search lost; E1 replays the turn |
| E3 | C | C, as the game is inserted (`open_feed`) | U, each subscribed account whose seats it adds, addressees included (G3) | U, joins the game for each subscribed account it seats (#10) | — | — | — | — |
| E4 | U | U | U, the seat's player's or addressee's, if it has one and is subscribed (G3) | U, joins the game if it is new to the account (#10) | U, sends a frame | — | — | — |
| E5 | U | U | U, the addressee's, if subscribed: a pass names one where there was none (G3) | U | U | — | — | — |
| E6 | U | U | U, the accepting account's for an open seat or a link; — on accepting as its addressee (G3) | U | U | — | — | — |
| E7 | U | U | — (the seat stays until E10) | U | U | — | — | — |
| E8 | U | U | — (the seat stays until E10) | U | U | — | — | — |
| E9 | U | U | — (a swap alters no `SeatRef`, G1) | U | U | — | — | — |
| E10 | U | U | U, the accounts of dropped seats (G3) | C, per bot seat (`ensure_bot`); (#10) U, leaves the game for each subscribed account whose last seat in it the start drops | U | C, per bot seat (`ensure_bot`) | C, per bot seat, after the renumbering (G1) | — |
| E11 | U | U | — | U | U | — | U; acts if on turn | — |
| E12 | — | — | — | — | — | — | — | — (not in WP A, G7; a hint, once built, takes a permit) |
| E13 | U | U | — | U | U | — | — | — |
| E14 | U | U | — | U | U | — | — | — |
| E15 | U | U | — | U | U | — | — (never on turn again; ends with the game, G2) | — |
| E16 | U | U | — (finishing keeps the seats) | U | U | D, with its object | D, on the first view that shows it over (G2) | — |
| E17 | U | U | — | U | U | D, with its object | D, on the first view that shows it over (G2) | — |
| E18 | U | U | — | U | U | — | — | — |
| E19 | U | — (nothing published) | — | — | — | — | — | — |
| E20 | U | — (nothing published) | — | — | — | — | — | — |
| E21 | D | D, its receivers closed | U, each account its seats name, players and addressees alike | U, yields `GameRemoved`, leaves | U, sends `GameRemoved`, then D | D, with its object | D | — |
| E22 | — | — | — | — | — | — | — (re-validated on arrival, [the engine](71-06-engine.md#what-follows-from-the-engine-being-a-client)) | — |
| E23 | U, `unsaved` cleared by the reload | — (nothing published) | — | — | — | — | U, when the bot sent it: it submits once more after `Retry-After` (G6) | — |
| E24 | R | — (exists) | — | C, one game: its view, then each change | C | — | — | — |
| E25 | — | U, back to idle if it was the last | — | D | D | — | — | — |
| E26 | — | — | — | U, skips to the newest state, `because` dropped | U, sends the newest | — | U, from its subscription | — |
| E27 | — | — | — | — | — | — | U, submits or stays on turn | C before the search, D when the engine returns |
| E28 | — | — | — (DEL-2: no game names it, so its list is empty; the watch goes with its last subscriber) | — | — | — (refused while the account is listed, G4) | — | — |
| E29 | U | U | — | U | U | — | — | — |

The Seat-list watch column follows G3's answer, which is in
[the Event stream](71-06-engine.md#how-the-event-stream-uses-watch). The watch
arrives with the socket that carries it (#10 *Bot client harness*), not in
WP A, so each cell in that column is the design's end state. So is each
Subscription cell, or part of one, marked (#10): it describes a subscription
over every seated game.

Every change that moves the version also sets and clears the Game entry's
`unsaved` flag under its lock; that is the Game entry's U in E4 to E18, E12
excepted, and part of its C in E3. E19
and E20 save under the same lock without moving the version.

## State tables

The stored Game and Seat have state machines in
[`71-functional.md`](71-functional.md#the-game-and-its-seats), and the
Invitation's email states are in
[`71-functional.md`](71-functional.md#an-email-and-its-invitations). The
runtime entities had none, so they are here. In each table a dash leaves the
state as it is, and *impossible* is a pair the design rules out.

### Bot object

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Waiting: made by its bot task (E1, E10)
    Waiting --> Searching: a view with this seat on turn, game Active
    Searching --> Submitted: the engine returns a move
    Searching --> Waiting: failure or search time limit, seat left on turn
    Submitted --> Submitted: not saved, sent once more (G6)
    Submitted --> Waiting: applied, refused, or not saved twice (G6)
    Waiting --> [*]: game over (G2), or GameRemoved
    Searching --> [*]: game over (G2), or GameRemoved
    Submitted --> [*]: game over (G2), or GameRemoved
```

| State | On turn, Active | Not on turn | Engine returns a move | Failure or search time limit | Applied or refused | Not saved (503) | Game over | `GameRemoved` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Waiting | → Searching | — | impossible | impossible | impossible | impossible | → ended (G2) | → ended |
| Searching | — (the search goes on) | — (the search goes on) | → Submitted | → Waiting | impossible | impossible | → ended, the search abandoned (G2) | → ended, the search abandoned |
| Submitted | — | — | impossible | impossible | → Waiting | the first: sent once more after `Retry-After`, still Submitted; the second: → Waiting (G6) | → ended (G2) | → ended |

A move from a search the game has overtaken is refused on arrival
([the engine](71-06-engine.md#what-follows-from-the-engine-being-a-client)), so a newer view does not stop a search.

### Subscription

A subscription is **Starting** until its first yields are done, and **Live**
after. The two scopes differ only in what they start with and whether the
account's seat list can bring games in.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Starting: updates_for called
    Starting --> Live: first yields done
    Live --> Live: a change, a skipped state, a game joined or left
    Starting --> [*]: the subscriber goes, or one game's GameRemoved
    Live --> [*]: the subscriber goes, or one game's GameRemoved
```

| Scope and state | First yields | A change | Falls behind | The account gains a game | Loses its last seat in a game | `GameRemoved` | The subscriber goes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| one game, Starting | the game's view → Live | impossible: the channel is joined before the game is read | impossible | not in scope | not in scope | → ended | → ended |
| one game, Live | impossible | — | — (skips) | not in scope | not in scope | → ended | → ended |
| every seated game, Starting | `Seats`, then each game's view → Live | impossible, as above | impossible | impossible: the first `Seats` comes first | impossible | — (that game left) | → ended |
| every seated game, Live | impossible | — | — (skips) | — (joins, reads, yields) | — (leaves) | — (that game left) | → ended |

### Game watch

A game's channel lasts as long as the game is in the server's map;
[How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch)
says how.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Idle: game loaded or inserted
    Idle --> Published: a change is published
    Published --> Published: publish replaces the value
    Published --> Idle: last subscriber leaves
    Idle --> [*]: game deleted
    Published --> [*]: game deleted
```

| State | Game loaded or inserted | Publish | Last subscriber leaves | Game deleted |
| --- | --- | --- | --- | --- |
| absent | → idle | — (nothing to write) | impossible | — |
| idle | — | → published; the Game service publishes only while anybody is subscribed (`game_is_watched`) | — (nothing held) | → absent, receivers closed |
| published | — | — (the value replaced, if newer) | → idle | → absent, receivers closed |

### Seat-list watch

One per account with a subscriber over every seated game (G3).

| State | First subscriber | A change alters the account's `SeatRef`s | A change alters none | Last subscriber leaves |
| --- | --- | --- | --- | --- |
| absent | → open, built from the stored seats | — (nothing to write) | — | impossible |
| open | — | — (the list rewritten) | — | → absent |

### Game entry

The `unsaved` flag and a failed reload, from
[*The one handler*](71-03-version.md#the-one-handler) (D69).

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Clean: first used, loaded from its row (#408)
    Clean --> Unsaved: apply sets the flag
    Unsaved --> Clean: saved, then published
    Unsaved --> Clean: save failed, reloaded from its row (503)
    Unsaved --> Stuck: save failed, and the reload failed
    Stuck --> Clean: a later reload succeeds
    Clean --> Deleted: the deleter takes the lock, sets deleted
    Stuck --> Deleted: the deleter takes the lock, sets deleted
    Deleted --> [*]: the last clone dropped
```

| State | A message | The save succeeds | The save fails | A reader arrives | The game deleted |
| --- | --- | --- | --- | --- | --- |
| Clean | → Unsaved, applied under the lock | impossible | impossible | reads | → Deleted |
| Unsaved | impossible: the lock is held | → Clean, published | reload: → Clean, or → Stuck if it fails; 503 either way | impossible: the lock is held | impossible: the lock is held |
| Stuck | reload first: → Clean and applied, or 503 | impossible | impossible | reload first: → Clean, or 503 | → Deleted |
| Deleted (still held through a cloned `Arc`) | refused, nothing saved | impossible | impossible | — | impossible |

## Gaps the matrix found

Seven questions had no answer in the design. G1, G4 and G7 are the owner's,
as cards in the #71 thread; the rest are technical and Claude's as the design
authority, recorded here for review.

| | Gap | Cells | Whose |
| --- | --- | --- | --- |
| G1 | A seat is named by its number, and the start renumbers | E9, E10 × Bot object | owner |
| G2 | A bot object outlives its game's end | E15 to E17 × Bot object; Bot object *game over* | Claude |
| G3 | Which seats are in an account's list, and which changes write it | E3 to E6, E9, E10 × Seat-list watch | Claude |
| G4 | A listed bot with no account, or an unknown engine | E1, E28 × Bot task | owner |
| G5 | Log rows are keyed by a version two messages leave alone | E19, E20 × Log row | Claude |
| G6 | A bot whose move is not saved is never woken again | E23 × Bot object | Claude |
| G7 | A suggestion changes the game with no `GameCommand` | E12 × Log row | owner, as scope |

**G1.** `SeatRef` is a game and a seat number. A swap (E9) happens only before
the start, when no object acts, so there the drop and remake does no harm. The
start (E10) renumbers and makes the game active at once, and nothing orders the
game's view against the seat list. An object can then read a view in which its
old number belongs to another player who is on turn. The Game service refuses
that move, but the bot's real seat waits for the next `Seats`. Options:

1. **A stable seat id**, assigned when the seat is added and never reused in
   its game; `SeatRef` carries it, and the object finds its number in each
   view. It adds a field to `Seat`, `SeatRef` and `SeatRefDto`, and removes the
   drop and remake. Recommended.
2. **Keep numbers**, and `take_turn` acts only when the seat in the view
   belongs to the link's account. No new field; the object is still dropped
   and remade at the start, and the bot's seat still misses its turn
   until the new `Seats` arrives.

Answered (owner, 2026-11-15): option 1, a stable seat id beside the number,
which stays the turn order ([*The seat*](71-04-seats.md#the-seat)).

**G2.** Finishing keeps a seat in the list, so its object and its engine player
live until the game is deleted, up to seven days later (RET-1). Proposed: the
glue drops a seat's object when a view shows its game `Finished` or `Aborted`,
and makes none for such a game's seats in `Seats`.

Answered (Claude, 2026-11-16, as the design authority): the object ends on the
first view that shows its game over, and its task ends with it; at start-up
`resume` makes a task only for the bot seats of a game under way
([the model](71-06-engine.md#the-model)); one task per bot seat and `resume`:
design authority, 2026-12-14.

**G3.** [The Event stream](71-06-engine.md#how-the-event-stream-uses-watch)
gives every account a seat-list watch, written by `publish_to_watchers` and by
deleting a game, and drops a seat when it is removed or its game deleted. It
does not say whether an `Invited` seat is in its addressee's list, nor which
accounts a change writes. Proposed: a seat is in an account's list while that
account is its player, or for an `Invited` seat its addressee, in any state, so
E5 adds the seat to the addressee's list; `publish_to_watchers` writes the list
of each account whose set of `SeatRef`s the change altered. This also changes
[the Event stream](71-06-engine.md#how-the-event-stream-uses-watch) on one
point: a watch exists while it has a subscriber and is built from the stored
seats when the first subscribes, rather than for every account.

Answered (Claude, 2026-11-16, as the design authority): as proposed, with G1's
seat id, so a swap and the start's renumbering write no list
([the Event stream](71-06-engine.md#how-the-event-stream-uses-watch)). The
watch itself arrives with #10 *Bot client harness*.

**G4.** Two questions:

1. **The bot list names an account that does not exist, or an engine not
   compiled in.** Answered (owner, 2026-11-15), with a level outside 1 to the
   engine's `max_level` added by Claude on 2026-11-16: the server refuses to start,
   naming the setting, as for any invalid setting
   ([*The bots the server runs*](71-06b-engine-bots.md#the-bots-the-server-runs)).
2. **An administrator deletes a listed bot's account while the server runs.**
   Answered (owner, 2026-11-15): refused while the account is on the bot list,
   as DEL-2 refuses one a game names, which adds a DEL rule
   ([*The bots the server runs*](71-06b-engine-bots.md#the-bots-the-server-runs)).

**G5.** The design logs every applied message, chat and hide included, but
`Hide` and `ReminderSent` save without moving the version, so rows keyed by
version would repeat a key.
([*Which changes move which counter*](71-03-version.md#which-changes-move-which-counter)
shows a hidden seat and a reminder moving neither counter.) Answered,
2026-11-11: `game_events` is keyed by `(game_id, seq)`, a per-game sequence the
log owns, and carries `version` as a column, so those two log a row without
moving the version, and undo still finds a version
([*Database*](71-08-storage.md#database)).

**G6.** A bot hears it is on turn only from a publish. A refused move is either
overtaken, and that move's publish follows, or illegal, and the design already
leaves the seat on turn for the move time limit (TIME-3). A failed save answers
503 with `Retry-After` and publishes nothing (D69), so the seat waits for the
move time limit although nothing was wrong with the move. Proposed: on a 503 the
object retries once after `Retry-After`, then waits.

Answered (Claude, 2026-11-16, as the design authority): as proposed; a second
503 leaves the seat to the move time limit, as a silent human's would be
([the model](71-06-engine.md#the-model)).

**G7.** U4.2 makes the game unrated and moves the version, which the design
says only a `GameCommand` may do, but no variant exists for it. Proposed:
`SuggestionTaken { seat }`, applied before the hint is returned, logged like
any other change.

The design leaves `suggest_move` as it is until hints are built
([#585](https://github.com/delphside/tile-lite-elite/issues/585)), but WP A's
per-game lock and one handler replace what it is built on, and today it plays
the move, against RATE-4. So G7 was a scope question for the owner.

Answered (owner, 2026-11-16): WP A removes `suggest_move` and its route, and
hints wait for #585 *Hints, which make a game unrated*, which adds the
command a hint applies and sets
[`unrated`, the flag undo shares](71-13-undo.md#where-the-steps-are-kept).
E12 is then no event of WP A's
([the hint](71-09-open-questions.md#open-questions-about-the-shapes)).

One answer is worth reading once: **E2 then E1** loses a search in progress,
and nothing else. The game is stored, and E1 starts one task for each engine
seat of a game under way, so a game on its turn is played.

## What follows from it

Once G1 to G7 are answered, the answers go into
[`71-03-version.md`](71-03-version.md), [`71-05-wire.md`](71-05-wire.md) and
[`71-06-engine.md`](71-06-engine.md),
[`71-09-open-questions.md`](71-09-open-questions.md)'s *Open questions*, and
acceptance boxes in [`71-test-wp-a.md`](71-test-wp-a.md), one per gap. #542's
rule then takes this file's shape as its template.
