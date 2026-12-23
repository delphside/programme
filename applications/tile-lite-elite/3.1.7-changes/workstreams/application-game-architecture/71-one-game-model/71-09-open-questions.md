# 71 Open questions

This file holds the questions the design leaves open or records as settled. It
follows [`71-08-storage.md`](71-08-storage.md) and is followed by
[`71-10-documents-changed.md`](71-10-documents-changed.md).

## Open questions

**Core writes the log.**[^d61] Every `Applied` that carries
an event appends one row to `game_events`
([its columns](71-08-storage.md#database)), written by a submit function's
`save` and never rewritten, and `game_moves` becomes what is read from it. The
row holds the same serialised event that goes over the wire, so there is one
serialisation rather than a second format to keep in step, except
`PlayerReleased`, which has no wire form ([71-08](71-08-storage.md#database)).
Current state stays authoritative and behaviour never reads the log. Undo (WP E)
does not either: a row is the wire's event, which may hold no hidden tile, so it
cannot restore a rack or the bag. What undo needs is in the snapshot: each turn
records there what it changed, server-side only, and undo and redo swap that
with the current values (design authority, 2026-12-23). Because nothing is rewritten, `created_at` is when a change
happened. That alone does not give RET-3 a true last activity, because a chat
and a hide are logged too, and #460 *Code review fixes* found they should not
count. So `games` carries `last_activity_at`, set by the one handler for the
events that count and left alone by the rest; which events count is RET-3's. A
keep (`KeepRequested`) sets it, as RET-3's "keep" requires.

**The freshness counter is `version`**, on `GameSession`, moved by any change —
a resignation, an abort and a timeout each take one, and none is a move. Records
carry the version they happened at. `move_number` stays what it is, the sequence
number of a move record, and `turn` is game state alongside them (see
[*What the composition is keyed on*](71-07-client.md#what-the-composition-is-keyed-on)).

**State fields and message fields are different things**, which resolves the
ratings. `rating_before` and `rating_after` describe what *this game did* to a
seat's rating, and are populated only once it is settled: they are facts about
an event, so they belong on the message, not in the state and not in the
identity. `current_rating` is neither — it is the player's standing now, read
from another table and joined in for display. That is a projection, and a game
object should not carry it at all.

**And a display name is the same kind of thing**, which makes it a rule rather
than two observations:

> **User details — name, email, rating — are always a lookup, never copied into
> game data.** A game holds a `player_id` and nothing else about the person.

`ParticipantState` holds a `String` today, copied in when the seat is claimed
and written into `snapshot_json`. Renaming yourself changes one row and leaves
a stale copy in every game you are in, which a freshly started client shows too
— the copy is what the server sends. That is how the rule was found: in
production, by somebody renaming herself and nobody else seeing it.

Three things go, and the third is the work:

- `ParticipantState.display_name`
- `ChatMessageRecord.display_name`, whose `player_id` is already there
- **prose descriptions.** `format!("{display_name} was retired for exceeding the
  move time limit")` cannot be re-resolved by anybody, because by then it is a
  sentence. Descriptions become structured — a kind, and the ids it refers to —
  and are rendered where they are displayed.

That last one earns its cost twice. It is the same principle as the rest of
this design (a client should be handed facts, not the server's rendering of
them), and it is the only way a description is ever readable in a language
other than the one the server was written in — which matters for a service
already shipping Spanish dictionaries.

**A change to user details is a `SystemMessage` like any other**, sent once per
game that names the player. It bumps the version, records the event
(`user_details_updated`, its actor as
[*Database*](71-08-storage.md#database) says) and publishes, through the same
handler as a move (design authority, 2026-12-14). Which games it goes to, and
how:

- a game names the player when its stored state names the account as a seat's
  player, an invited seat's addressee, the creator or a chat entry's author, in
  every state, `Finished` and `Aborted` included, because the stored state
  is what a client renders;
- `GameSession::mentioned_players` gives that set, which is narrower than
  DEL-2's check: DEL-2 also reads an invitation whose seat has gone and the
  log's actors;
- the fan-out visits every game the server holds, which is every game, as the
  server loads every stored game when it starts, adds each new one when it is
  created and drops one only when it is deleted; it sends through
  `submit_if_handle`
  ([*One version, moved in one place*](71-03-version.md#one-version-moved-in-one-place));
- `submit_if_handle`'s closure, run under the game's lock, sends only to a game
  whose `mentioned_players` holds the account, because `UpdateUserDetails`
  itself has nothing to check;
- once delphside/tile-lite-elite#408 *#291 WP D Del 5 of 6: Game storage in
  memory and database* lets the server drop a game that still exists, it
  makes the fan-out reach such a game too;
- a rename to the same name sends nothing.

**It carries nothing to apply**, and that is the point rather than a wrinkle.
The game never stored the name, so there is nothing in the game to update — the
message exists only to say *the rendering of this game is out of date*. The
fresh name arrives because building the DTO resolves it, which is what the
lookup rule bought.

So the fan-out lives in `update_player_details`: visit every game, and send one
message to each that names the player. Nothing new in the handler, no "reload"
signal, and nothing for a client to learn — it receives the same update it
receives when somebody passes.

It also leaves the log honest. A version bump with no event behind it would be
unexplained the next time anybody reads the history; `UpdateUserDetails` says
why the number moved without saying what changed, which is all anybody needs.
And it does not disturb undo, which walks back the last *move* rather than the
last event.

An earlier draft of this design said the opposite — a bare reload, and the
version must *not* move because the game had not changed. That contradicts the
first thing this design argues. The complaint at the top is precisely that *the
version does not move for everything a client can see*, and a name is
something a client can see. Once names resolve at the point the DTO is built,
a rename genuinely changes the state a client should be showing, and saying so
is what the version is for.

It is also required rather than tidy. `should_apply_update` takes an incoming
state only when its version is higher, so an update carrying the same version
is an update every client correctly ignores. Sending the data without moving
the version would be sending nothing.

**And it scales the right way, which is the reverse of what I assumed.** A
bare reload is work proportional to *everyone connected*, arriving as a
request storm from clients that mostly did not care. Bumping the affected
games is work proportional to *the games that name one player* — a handful,
touched at the rate people rename themselves, which is rarely. The targeted
version is the cheap one at any population worth worrying about, and it is
also the one that needs no round trip: the client is handed the answer rather
than told to go and ask.

**The harness runs the bots — there is no proxy.** An earlier draft of this
design put a "bot proxy" between the server and the bots. That was a mistake in
its own terms: if the DTOs are invisible and the environment is the same
wherever an engine runs, then nothing mediates, and naming a layer implies one
this design specifically removes. The harness is a process that runs one or
more bot clients, each a client in its own right.

Running several in one process is an operational convenience — one thing to
start, one place for logs — and not a tier in the architecture. A bot run
singly from somebody's laptop is the same bot.

It answers the reloaded-game question, though: a game whose bot is on turn is
picked up rather than left for whoever happens to touch the game next, which is
what covers it today by accident. For the in-process bot the first yields of
`updates_for` do it, and the bot plays a game already on its turn at start-up
([How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch)).

An external harness (#10's) learns of a turn the way any client does — from the
message carrying the previous move, or the game starting, on a socket it already
holds for that game. A game left waiting while the harness was down is picked up
by the first yield of its socket for that game. A socket that subscribes to
every seated game also learns of a new seat from the account's seat list
([How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch));
the shape of the socket is #10's.

**A bot plays as a bot account, wherever the engine runs.** The harness
authenticates as the bot, not as the person running it — so a bot's moves
move a bot's rating, and nothing has to declare after the fact which moves
were whose. A server-run bot's seat carries the same kind of account id; the
in-process glue passes it to the Game service, which checks it as it checks
any caller. The server's settings list the bots it runs
([The bots the server runs](71-06b-engine-bots.md#the-bots-the-server-runs)).

That keeps where the engine runs out of the schema entirely, which is the whole
purpose of [the goal](71-02-overview.md#the-goal). A bot playing from a client
and a bot playing in the server are the same game.

**An external client authenticates as a person before it can assume a bot.**
Everything but `/health`, registering and logging in requires a session, and a
bot session is taken on top of a human one. The in-process bot holds no session:
its link is built with the identity the settings list
([The bots the server runs](71-06b-engine-bots.md#the-bots-the-server-runs)).
For an external bot, rating follows the bot and accountability follows the
person, so one behaving badly has an owner to disable.

It is worth being plain that this is revocation and not prevention:
registration is open, so anybody can create a throwaway account and a bot
beneath it. What it buys is a name against every bot session and something to
switch off — which is the point, because that is how bad behaviour is dealt
with. Shutting out an account is its own piece of work and this feeds it: an
external bot has an owner, and the owner is who you stop.

Rate limiting is a separate concern and answers a different question. It
protects the service from load, not from anybody in particular. It exists
(`app/throttle.rs`, 4.1), and a harness meets it like any client: its retry
policy against 429 and `Retry-After` is #10's. It counts only callers outside
the server, and the [in-process bot](71-06-engine.md#the-model)
joins below it.

**Anybody may register a bot** and run it through the harness or their own
client. An external bot's account is an ordinary account with an owner and an
engine, so "my own bot with its own rating" needs no new concept — and the
owner is who you revoke.

**A bot's session follows ACC-1 like anybody's.** A session lasts ten days at
most and ends after forty-eight hours unused, so a long-running harness logs in
again as routine: it answers a 401 by logging in and retrying once, and holds
the credentials to do so.[^d66]

**The harness is #10's, and follows Core** [^d63]. #268 builds `game-wire` and
the test client, which make any client possible; #10 then attaches
`engine-core`, signs in as a bot account and submits moves.

**WP A's test client has a test-only engine mode** (owner, 2026-11-16): it
attaches `engine-core`, signs in as a bot account and plays, so the engine is
shown to be a client in WP A, on rehearsal, before #10 *Bot client harness*
builds the harness people run.

**The gaps WP A's life histories found are answered there.** G1 to G6, from
the seat id to resending a move that was not saved, are in
[*Gaps the matrix found*](71-life-histories.md#gaps-the-matrix-found), each
with the design file it is written in, and G7, which removes `suggest_move`
in WP A, is the owner's (2026-11-16).

**May an invitation name a bot's account?** Answered (owner, 2026-12-17): a
seat by name that names a listed bot becomes that bot's seat, as #106 *inviting
yourself should automatically accept* does for naming yourself, and one naming
an unlisted bot is refused, as
[*How a seat is filled*](71-04-seats.md#how-a-seat-is-filled) says.

**May a display name hold invisible characters?** The owner's decision, to be
asked before #268 *#71 WP A: Core Game Lifecycle* ships, together with the bot
rules 4.1.0 gains
([*The reference documents*](71-10-documents-changed.md#the-reference-documents));
nothing is built until he answers. Recommended: registration and a rename
refuse:

- every character of Unicode general category Cc;
- every character of category Cf, except U+200D ZERO WIDTH JOINER and the tag
  characters U+E0020 to U+E007F, which emoji sequences need.

The bot-name test
([*A bot account's `players` row*](#open-questions-about-the-shapes)) misses two
kinds of control this refuses:

- a control the test keeps, which, placed inside or after `(bot)`, stops the
  match while the name still looks like a bot's:
  - a Cc other than the whitespace ones (U+0009 to U+000D and U+0085, which
    the test removes);
  - an invisible Cf that is not default-ignorable, such as U+FFF9 to U+FFFB;
- a bidirectional control, which the test drops but which reorders what is
  shown, so reversed text behind an override passes the test and displays as
  `(bot)`.

The two exceptions are safe because the test drops them and they reorder
nothing. If he agrees, the pre-deploy read, `server --list-bot-names`, also
lists existing names holding a refused character.

**May a player whose seat was declined or withdrawn open the game?** Answered
(owner, 2026-12-17): no. The game leaves their list at once (*A spent seat
hides the game from its player at once* in [71-03](71-03-version.md)), and
`GET /games/{game_id}` keeps the 403 it gives a player with no qualifying
seat.

## Open questions about the shapes

**Does `apply` persist, or does its caller?** Answered (Claude, 2026-11-16, as
the design authority): the caller, as
[*One version, moved in one place*](71-03-version.md#one-version-moved-in-one-place)
has it: `apply` mutates in memory and returns `Applied`; a submit function's
`save` persists it and `events::publish_to_watchers` publishes it. That keeps
`GameSession` free of the database, and makes `apply` a pure function of state
and message — which is what makes it testable without a pool. The cost is that
a caller can forget to save or publish. Enforceable by making `Applied`
`#[must_use]`, which is weaker than the type-level guarantee the server side
otherwise gets.

**Can a handler save a game that has been deleted?** A handler holds a clone of
the game's `Arc`
([How the version uses Tokio](71-03-version.md#how-the-version-uses-tokio)),
so it can save after a sweep or an admin delete has removed the game from the
map, which inserts the row again. The live case is `Hide` on a finished game.
Options: (a) the session carries a deleted flag that every save checks under
the game's lock; (b) the deleter takes the game's lock, so a save in progress
finishes first and a later one finds the flag. Answered (Claude, 2026-11-16,
as the design authority): (b), which holds (a)'s flag too. The deleter takes the
game's lock, sets `deleted`, and removes the game from the map, so a save
already under the lock finishes first and a message that comes later finds the
flag, is refused as one to a game that does not exist, and saves nothing. #408 keeps the map's loading and eviction.

**Does a staged word survive onto a game that is over?** Answered (Claude, as
the design authority, 2026-12-13): no, by a status condition in
`live_composition`, which holds only while the game is `Active`
([*The composition is keyed by game and seat*](71-07-client.md#the-composition-is-keyed-by-game-and-seat)).
D57 (#443 *Whether the staged-tile fix (#157) belongs to #71*) settles it for
Abort; a clear on a status change would bring back the push model the design
retires.

**A bot account's `players` row.** Answered (owner, 2026-11-16, for the first
two; Claude, as the design authority, for the third; look-alikes: owner,
2026-12-17; the test's final form: design authority, 2026-12-14). The
migration creates one
account per engine with rating rows ([*Migration*](71-08-storage.md#migration)):

- **`email` and `password_hash` become nullable.** The rule is Rust's, not a
  database check: an account is a human, with an address and a hash, or a
  bot, with neither, so a bot with an address cannot be represented. Reading a
  row that breaks it is an error, and a password sign-in to a bot account
  always fails.
- **A bot's `display_name` is one no player can register**: one function `g`
  reduces the name and the literal `(bot)` alike, in this order, by:
  1. NFKC normalisation;
  2. reducing it to its confusable skeleton, as defined by
     [UTS #39](https://www.unicode.org/reports/tr39/);
  3. lower-casing;
  4. removing all whitespace, including any the skeleton produced.

  A name is refused when `g(lower(name))` or `g(upper(name))` ends with
  `g("(bot)")`. The upper variant catches capital look-alikes, the lower variant
  lower-case ones, and the digit 0 maps to O either way (design authority,
  2026-12-14).

  `g` applies only to registration, rename and the pre-deploy read, so an
  existing person's name never makes their row unreadable; the migration's SQL
  check is the one exception, run once at the rebuild.

  So a look-alike (a Greek omicron, full-width brackets, a no-break space, no
  space) is refused, no engine's name can clash with a player's, now or for a
  bot added later, and players can see who is a bot. `is_bot_display_name`
  computes `g` and makes the test wherever Rust checks the rule; folding for
  uniqueness is separate and stays as it is. The checks are:
  - registration and rename refuse a name the function matches;
  - the migration's SQL check tests for a name ending in `(bot)` after
    lower-casing, with a space before it and trailing spaces ignored, because
    SQL cannot compute a skeleton, and a player whose name that test matches
    stops the migration before it commits, naming the account;
  - before the 1.0.0 deploy, `server --list-bot-names` (read-only) lists every
    person the rule matches, as the release runbook of
    [#268 *#71 WP A: Core Game Lifecycle*](https://github.com/delphside/tile-lite-elite/issues/268)
    says, and each is renamed on the owner's say before the deploy goes ahead.
- **The listed bot finds the migrated account by its name.** The migration
  names each engine's account `<engine> (bot)`, and `TILE_LITE_ELITE_BOTS`
  names accounts by display name, so the first start finds the account and its
  migrated ratings rather than making a second one.

`created_at` and `updated_at` take the migration's time. It sits beside G4,
deleting a listed bot's account
([71-life-histories](71-life-histories.md#gaps-the-matrix-found)).

**What is the hint?** Answered (owner, 2026-11-11): nothing uses `suggest_move`
today. No client calls `POST /games/{game_id}/suggest`. A hint may be offered
later, using it makes the game unrated, and it may come from a different engine
from the one playing. It is a server feature, so that the server knows to make
the game unrated; that is
[delphside/tile-lite-elite#585](https://github.com/delphside/tile-lite-elite/issues/585),
outside #71. **WP A removes `suggest_move` and its route** (owner,
2026-11-16, G7): it plays the move, against RATE-4, and WP A's per-game lock
and one handler replace what it is built on. The `rated` flag and the command
a hint applies arrive with #585, and a hint, once built, takes an
`engine_limit` permit like any other search in the server.

**What paces the engine's moves?** Answered (owner, 2026-11-15): the client,
as a playback queue that shows each move for a set interval, while the game
runs at full speed. See
[*Every move is shown*](71-07-client.md#every-move-is-shown).

**How does the server act as the bot accounts it runs in-process, and do they
need an owner?** Settled by owner, 2026-10-20: see
[The bots the server runs](71-06b-engine-bots.md#the-bots-the-server-runs).

**How does an external harness learn of a game it is newly seated in?** Settled
by owner, 2026-10-20: see
[How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch).

**Third-party bots in-process?** Settled by owner, 2026-10-20: no; see
[The bots the server runs](71-06b-engine-bots.md#the-bots-the-server-runs).

**Does `turn` need to be persisted separately from `moves.len()`?** Settled by
undo, 2026-08-29: yes. `moves` also holds records that are not turns, the
[rack adjustments](71-05b-wire-types.md#every-score-change-is-a-move-record), so
`moves.len()` was only ever a coincidence. An undone move leaves `moves` and
returns on a redo, so a seat's score stays the sum of its records; the log keeps
both the move and its undoing, each an event (design authority, 2026-12-23).

[^d61]: Decision #461 (D61): Core lays down the append-only log and writes it.

[^d66]: Decision #466 (D66): bot sessions are not exempt from ACC-1.

[^d63]: Decision #463 (D63): #10 stays its own project and waits on #268 only.
