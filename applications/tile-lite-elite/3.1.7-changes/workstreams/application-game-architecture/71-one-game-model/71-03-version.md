# 71 Version

This file holds how one version is moved in one place: what is worth keeping
from today and what to move away from, the model, the technologies it rests on
(Rust enums with exhaustive `match`, Tokio's lock and `Arc`, `watch` channels
and module privacy), then the session, the counters, the three categories of
change, the message and the one handler. It follows
[`71-02-overview.md`](71-02-overview.md) and is followed by
[`71-04-seats.md`](71-04-seats.md).

## As-is

### Worth keeping

- **The version is already a counter that never decreases.**
  `GameSession.version` is an `i64` that `mark_changed` increments, called from
  each mutator in `game_state.rs`, among them start, abort, seat, chat and hide.
  Over-bumping is harmless; only monotonicity matters.
- **The client already drops what it holds.** `should_apply_update` compares
  versions ([the client's as-is](71-07-client.md#worth-keeping)).
- **`touch()` bumps the version for a change the session cannot see.** An
  invitation's status lives in `game_invitations`, not on `GameSession`.
- **A change is saved under the write lock before it is sent.**
  `announce_invitation_change` (`app/invitations.rs`) bumps, saves, then sends
  the state on `AppState.events`.

### To move away from

- **Nothing makes a writer announce its change.** Handlers in `app/games.rs`,
  `app/roster.rs`, `app/invitations.rs` and `app/sweeps_game.rs` each call a
  mutator, then save and send for themselves.
- **The stopgap is a convention.** The comment on `announce_invitation_change`
  says every write to `game_invitations` must end there. Accepting, withdrawing
  and removing a seat do not call it, and are right only because each also
  changes the session and so bumps the version; sending and declining a seat's
  invitation changed no session.
- **A save can fail after the change is applied.** `submit_action`
  (`app/games.rs`) applies a move in one write-lock section, runs any engine
  turns, and saves in a later one, so a failed save leaves memory ahead of the
  database.
- **Hiding a game moves the version.** `remove_for_player`
  (`game_state.rs`) calls `mark_changed`, though no other client is shown
  anything.
- **One lock guards every game.** `AppState.games` is an
  `Arc<RwLock<HashMap<String, GameSession>>>` (`app.rs`), so work on one game
  blocks all.

## The model

A game has one *version*, a counter that moves for every change a client can
see and never decreases. Every change is a *message*, an enum value, and one
*handler*, `GameSession::apply`, is the only code that writes to a game: it
applies the message, advances the version, records the event and publishes.
A game also has a *turn*, which is game state and walks back under undo. The
*category* of an event (board, the game or periphery) tells a client what to
redraw. A change has happened only when it is saved, under the game's own lock,
with an *unsaved flag* for the case where saving fails.

## Rust enums with exhaustive `match`

### The enum technology

A Rust `enum` is a type whose value is exactly one of a fixed set of
*variants*, and each variant may carry data of its own shape
([the Rust Book](https://doc.rust-lang.org/book/ch06-00-enums.html)). It is
the *sum type* of functional languages, a tagged union whose tag the compiler
keeps honest:

- A variant carries nothing (`Abort`), named fields
  (`Place { seat: u8, candidate: MoveCandidate }`) or an unnamed tuple
  (`Some(x)`). A value holds the data of the variant it is and none of the
  others: a field a variant does not have cannot be read, and code that tries
  does not compile.
- `Option<T>` is itself such an enum, `None` or `Some(T)`. Rust has no null: a
  value that may be absent says so in its type, and the compiler refuses code
  that uses it without handling `None`.
- A `match` reads a value by its variant and binds that variant's fields. **It
  must cover every variant**, or the program does not compile, so adding a
  variant makes the compiler name every `match` that must now decide what it
  means. A catch-all `_` arm opts out of that check and is used sparingly.
  `matches!(value, Pattern)` asks only whether a value is a variant.

The design practice is *making invalid states unrepresentable*: shape the type
so that the combinations that must never happen cannot be written down, rather
than checking for them. A struct of flat fields and flags allows every
combination of them and relies on each caller to avoid the wrong ones; an enum
allows only its variants, each with only its own fields.

### How the message uses enums

`GameCommand` and its two enums have between them one variant for every way a
game can change, and `apply` matches on them with no catch-all arm. A new kind of change cannot be added
without the compiler naming each place that has to handle it, which is the
property the freshness problem lacks today. `ApplyError`, the other enum in
[*The message*](#the-message), names each way a message is refused in the same
way.

## Tokio

### The Tokio technology

Tokio is the Rust async runtime the server runs on (`#[tokio::main]`,
`main.rs`;
[docs.rs](https://docs.rs/tokio/latest/tokio/runtime/index.html)):

- An `async fn` does not run when called: it returns a *future*, a value that
  stands for work not yet done. `.await` is the point where that work may
  pause and let other work run. Rust's standard library has no way to run
  futures, so a *runtime* does, and Tokio is the one this server uses.
- A *task* is a unit of async work, such as one request or one WebSocket (a
  long-lived two-way connection from a browser, which
  [axum](71-05-wire.md#the-axum-technology) explains). The multi-thread runtime
  runs many tasks on a few *worker threads*, one for each CPU by default.
- A task gives up its worker only at an `.await`. Code that computes without
  awaiting, as a move search does, keeps its worker until it returns.
- `Send` marks a type that may move between threads, which a task's future
  must be. A guard from `std::sync` held across an `.await` can deadlock and
  makes the future not `Send`.
- `tokio::sync::RwLock<T>`
  ([docs.rs](https://docs.rs/tokio/latest/tokio/sync/struct.RwLock.html)) is a
  lock taken with `.await`: `read().await` admits any number of readers,
  `write().await` admits one writer and no reader, and a guard releases the lock
  when it drops. The queue is first come first served, so a reader that arrives
  after a waiting writer waits behind it. Unlike `std::sync`'s, its guard may
  be held across an `.await`, and then every other task that wants the lock
  waits for the whole `.await`.
- `Arc<T>`, from `std::sync`, is a pointer that shares one value among owners
  and counts them. `Arc::clone` adds an owner without copying the value, and the
  value is dropped with the last owner. `Arc<RwLock<T>>` is how tasks share a
  value that some of them change.

### How the version uses Tokio

**Locking is per game.** `AppState.games` becomes `HashMap<String,
Arc<RwLock<GameSession>>>`, so the map's lock guards insertion and removal and
each game has its own. A handler takes the map's read lock only long enough to
clone the game's `Arc`, then locks the game. One game's work stops blocking
every other game, which is what makes an engine search off the request path
affordable.

The game's lock is taken to read the game, to build a view of it or to submit
a message to it, and is held across no await on anything slow, such as an engine
search or the database write of another game. Its write lock is held across the
save of that game, which is the point of the rule in
[*One version, moved in one place*](#one-version-moved-in-one-place) that a
change has happened only once it is in the database.

This project owns the map's shape; #408 designs its deadline index, loading and
eviction on top of it [^d70]. A handler holding a cloned `Arc` could save
after a sweep or an admin delete has removed the game from the map, which would
insert its row again. So the session carries a `deleted` flag: the deleter
takes the game's lock, sets it and removes the game from the map, and the one
handler refuses a message to a deleted game and saves nothing
([*Open questions about the shapes*](71-09-open-questions.md#open-questions-about-the-shapes)).

## Watch channels

### The watch technology

`tokio::sync::watch` is a channel that keeps only the last value sent
([docs.rs](https://docs.rs/tokio/latest/tokio/sync/watch/index.html)):

- `watch::channel(initial)` makes a `Sender` and a `Receiver`. The channel
  always holds a value, and `Sender::subscribe` makes another receiver at any
  time.
- `Sender::send` replaces the value and fails if no receiver is left;
  `Sender::send_replace` replaces it regardless.
- A receiver reads the latest value with `borrow()`, which holds a read lock
  until the guard drops, so it is not held across an `.await`.
  `changed().await` waits until the value is newer than the one this receiver
  last marked seen, by `changed` or by `borrow_and_update`; `borrow` does not
  mark it.
- A receiver that falls behind neither errors nor queues. Sends between two of
  its reads overwrite one another, so it sees the latest value and does not
  know how many it missed.
- When every sender is dropped, `changed()` returns an error once the receiver
  has seen the current value, which is its signal that the channel has closed.

`tokio::sync::broadcast`, which the server uses today for `AppState.events`,
differs in each of these: it queues every message up to its capacity, and a
receiver too slow to keep up gets a `Lagged` error and loses the oldest.

### How the version uses watch

Each game has its own `watch` channel holding its latest state, which carries
its version. A receiver that keeps up sees every version; one that falls behind
reads only the latest and sees the version jump, which is why the version, and
not a count of messages, is what tells a client whether it is stale. How the
channels are made, held and subscribed to is in
[How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch).

## Module privacy

### The module privacy technology

A Rust field with no `pub` is visible only inside the module that defines its
struct, and in that module's children
([the Rust Book](https://doc.rust-lang.org/book/ch07-02-defining-modules-to-control-scope-and-privacy.html)).
Code elsewhere can read it only through a method the module offers, and cannot
assign to it. This is checked at compile time.

### How the handler uses module privacy

The fields of `GameSession` that `apply` changes are private to the module
holding `apply`, so a second writer does not compile
([*The one handler*](#the-one-handler)).

## One version, moved in one place

Every change to a game goes through a single handler taking one enum, which
wraps the messages a player may send and those only the server issues:

```rust
pub enum GameCommand {
    Player {
        sender: PlayerId,
        message: GameMessage,         // from a client, through the Transport API
        resolved: Option<Resolved>,   // names and accounts looked up before the lock, for chat, adding a seat and accepting
    },
    System(SystemMessage),   // issued by the server itself, never by a client
}

/// What the Game service looked up before `apply`, because a game holds no
/// accounts. Defined in `apply.rs`; the message route fills it in (`resolve`,
/// `messages.rs`).
pub struct Resolved {
    pub player: Option<PlayerId>,    // the account a name resolves to, or a bot's
    pub display_name: String,        // what the seat is called
    pub engine_id: Option<String>,   // the engine a bot's seat runs
}

/// In `game-wire`, so every client can build one.
pub enum GameMessage {
    Place { seat: u8, candidate: MoveCandidate },
    Pass { seat: u8 },
    Exchange { seat: u8, tiles: Vec<Tile> },
    Resign { seat: u8 },
    ForceResign { seat: u8 },             // the creator's only (GAME-6)
    Abort,                                // a game in play only (GAME-1)
    CallOff,                              // a game that has not started (GAME-1)
    EditionChanged { variant: String },   // before the start (GAME-19)
    MoveTimeLimitChanged { move_time_limit_seconds: u64 },  // before the start (GAME-19)
    SeatAdded { seat: NewSeat },          // own, bot, by name, by email or open; an invited seat's invitation is sent with it
    InvitationAccepted { seat: SeatId },  // also takes an open seat (GAME-10)
    InvitationDeclined { seat: SeatId },
    SeatWithdrawn { seat: SeatId },
    KeepRequested,
    Start,
    SeatsSwapped { a: SeatId, b: SeatId },
    ChatPosted { body: String },          // no sender: the caller's account sends it
    Hide { seat: Option<SeatId> },        // when allowed: the *Who may send it* table in *The message*; None: the creator's hide without a seat; a seated creator may also hide with their seat
}

/// In `server-game` only, so no client can build one.
pub enum SystemMessage {
    TimeOut { seat: u8 },
    AdminForceEnd,
    ReminderSent { seat: u8 },
    LinkAccepted { seat: SeatId, by: PlayerId },  // an emailed link's accept
    LinkDeclined { seat: SeatId },                // an emailed link's decline, by nobody named
    AccountDeleted { player: PlayerId },          // a sweep after DEL-2
    UpdateUserDetails { player: PlayerId },       // on a rename
}
```

**`AccountDeleted` is a defensive sweep.** DEL-2 refuses to delete an account
any game names. The sweep releases any seat that still names the account, and
the creator field if it names the account, logging one `PlayerReleased` for
each game it changes; in a game that names the account nowhere it applies
nothing. The administrator's account deletion (`admin.rs`) sends it to every
loaded game with `submit_if_handle`.

**The `GameLink` supplies a message's sender.** It knows who sends it: a
signed-in session, or a listed bot's identity in-process. So a sender cannot be
forged by filling in a field, and the message route's `authorise`
([*The message*](#the-message)) reads the caller. The sender is always a
`PlayerId`: every engine seat has a bot account
([*Bots are users*](71-04-seats.md#bots-are-users)), so every `Player` command
has an account to name, and `apply` records it where it must (a chat entry's
author). Accept and decline name the seat
([*What a viewer sees of an invited seat*](71-04-seats.md#what-a-viewer-sees-of-an-invited-seat)).

**The compiler keeps the server's messages from clients** (owner, 2026-11-15).
A message the server alone issues is a `SystemMessage`, so a client cannot
express a time-out or pass an invitation, and the Transport API has nothing to
refuse.
There is still one handler: it matches `Player` or `System`, then the message.

**Creating a game is not a message**, because there is no game yet to send it
to. The Game service builds it with `GameSession::new`, at version 1, and
`create` saves it and logs `Created` as its first row, as for any `Applied`; no
game channel exists yet to publish to.

`Start` deals the racks and drops the spent seats in one step. Undo and redo
join the enum with #272. Anything that changes what a client of the game could
be shown is a variant, and a variant is the only way in.

`apply` applies the change and advances the version, and it is the only writer
of a game's state. The Game service has submit functions (`submit`,
`submit_with`, `submit_if` and `submit_if_handle`) that share one sequence: a
submit function saves the game and logs the event, and the Event stream
publishes it, in the numbered steps of
[*One version, moved in one place*](#one-version-moved-in-one-place), under the
lead *A change has happened only once it is in the database*.

**Version rises by exactly 1 per command that changes what a client is shown.**
A command that changes nothing moves no version, writes no log row and publishes
nothing.

**Two messages save without advancing the version.** `Hide` changes only who
sees the game in their list, and `ReminderSent` records that a reminder went so
it is not sent twice. Neither is anything another client is shown, so each is
saved under the same lock and nothing is published, and neither counts as
activity for RET-3. Each still logs its event (`SeatHidden`, `ReminderSent`),
with a row keyed by the log's own sequence and not by version (G5 in
[the life histories](71-life-histories.md#gaps-the-matrix-found)).

**A spent seat hides the game from its player at once** (#105 *withdrawing
should immediately hide the game*; owner, 2026-11-16, 2026-12-17 and
2026-12-20). A game is listed to its members (4.1.0 GAME-15, drawn in
[71-functional](71-functional.md#the-game-and-its-seats)). An
`InvitationDeclined`, and a `SeatWithdrawn` sent by the seat's player or by
the creator, spends the seat and sets its hide in the same change, so the game
leaves that player's list at once and they never need a `Hide`, unless they
are still a member another way. The creator is an active participant whatever
their seat, so withdrawing their own seat keeps the game on their list.

**A creator's game leaves their list only by a hide once it is over, or when the
game is deleted.** That hide marks the game, and the seat where it names one.
Before the end, a creator's hide of a seat they have left sets only that seat's
hide and leaves the game on their list; a creator still playing, or with no
seat, is refused a hide before the end (`GameNotOver`).

**A keep after the start, and a second `Start`, succeed and change nothing**
(owner, 2026-11-16, for the keep; design authority, 2026-12-13, for a second
start): the Game service answers each with the game's state (200 over HTTP) and
the informing reason `GameAlreadyStarted`, an `InfoReason`
([*The answer to a message*](71-05b-wire-types.md#the-answer-to-a-message))
carried in `Applied.info`. The message route's `authorise` still runs first, so
one from anyone but the creator is refused before it.

**A seat message, a keep or a start on a game that is not `Waiting` is answered
according to the game's state**, an answer by a link included (owner,
2026-11-16, for accept and decline; design authority, 2026-12-13 and
2026-12-14, for the rest but a keep after the start, attributed under *A keep
after the start, and a second `Start`*):

| Message | Game state | Answer |
| --- | --- | --- |
| keep, start, accept or decline | `Aborted` | 400 `GameAborted` |
| call off | `Active` | 400 `GameNotWaiting` |
| call off | `Finished` or `Aborted` | 400 `GameAlreadyEnded` |
| change the edition or the time limit | `Active`, `Finished` or `Aborted` | 400 `GameNotWaiting` |
| add, withdraw or swap | `Active`, `Finished` or `Aborted` | 400 `GameNotWaiting` (`SeatChangeAfterStart`) |
| accept or decline | `Active` or `Finished` | 400 `GameNotWaiting` (`SeatChangeAfterStart`) |
| keep or start | `Active` or `Finished` | 200 with `GameAlreadyStarted` |

An abort needs a game in play, and a waiting game refuses it with 400
`GameNotActive` ([*Calling off a game*](#calling-off-a-game)).

`SeatChangeAfterStart` keeps the wire code `GameNotWaiting`; the built
`ApplyError::GameNotWaiting`, which answered a start on an aborted game, goes.

**A rejected message changes nothing.** The handler validates against the game
as it stands and applies only a message that will succeed, so a refused
exchange or placement leaves the racks and the bag as they were.

**A change has happened only once it is in the database** [^d69]. The Game
service's submit functions take the game's own lock, which covers steps 1 to 4,
and publishing follows its release. Each follows this order:

1. A submit function sets the game's *unsaved* flag (`GameSession.unsaved:
   bool`).
2. `apply` applies the change in memory and advances the version.
3. A submit function's `save` writes it, with its log row.
4. `save` clears the flag.
5. The lock is released, and `events::publish_to_watchers` publishes.

The lock keeps every other reader out until the flag clears. A save that fails
leads to one of these cases:

- A transient error, as `ApiProblem::from_sqlx` classes it, is retried in place
  while the player waits, within #402's bounds.
- A failure that remains means the change did not happen. The player is told to
  try again with 503 and `Retry-After`, the game is replaced by
  `GameSession::from_snapshot` of the stored row, which clears the flag, and
  nothing is published.
- A reader that finds `unsaved` set does the same reload before it reads.
- A failed reload leaves the flag set, and the game answers 503 to every
  message until a reload succeeds.

Nothing is retried after the player has been answered, because a save that
succeeded later would make a move happen after the player was told it had not.
How many retries, how far apart and what a failing database raises beyond this
game are #402's. The database is the source of truth for #408. The rules stay in
Rust; the database records the outcome and does not apply it.

The handler is the only writer, so nothing has to be remembered: a change
cannot skip the version.

**The version is a counter.** A game can return to a state it already held, as
when two seats are swapped and swapped back, so anything derived from state
repeats and a client comparing with `>` silently ignores the update. A
timestamp is the same counter with worse properties. This also constrains undo:
undo cannot set the version back, it produces a *new, higher* version whose
content is an earlier state.

**Ordering needs nothing more than that**, because for almost every message
there is no order to preserve.

An in-turn move cannot be made until the previous one has been applied and
published, because that is how a client learns it is its turn, so in-turn
moves arrive in an order the game itself created. Everything else is
independent action by separate clients, and which reaches the server first is
luck. **Any order the handler sees is a valid one**, because no other order
was ever the true one.

That is a weaker claim than commutativity and an easier one to keep: the
server owes nobody a reconstruction of what "really" happened first, since
nothing did.

The one place a real order exists is a single client sending two messages back
to back, such as a move and then resigning out of turn. Those were genuinely
ordered by the person, and two requests in flight together can be processed
either way round.

It costs little. Applied as sent, the move lands and then the seat goes.
Reversed, the seat goes first and the move is refused, because taking a turn
requires it to be your turn and that seat no longer has one. Either way the
player resigns and is ranked identically, because a resigner's place depends on
when they left, not on what they scored. What differs is the board: one order
plays the tiles, the other returns them to the bag, and the other players draw
from a different bag as a result.

**Closed by the client waiting, and the server makes waiting worth doing.**
Every message is answered with the resulting state and its version, so a
client knows the change landed rather than merely that it was accepted
([*The routes*](71-05-wire.md#the-routes)). A
client that waits for that before sending its next message never has two in
flight, and that window does not exist for it.

The same version then earns a second keep. The client sees each change twice,
once in the response to its own message and once in the update that goes to
everybody, and the second is discarded as already held, because it carries a
version no higher than the one just applied. Without that the client would
apply its own move twice, or need to recognise its own echo some other way.

**Every update goes to every client of its game.** Choosing recipients within a
game by who a change affects would be fragile and buys nothing: no change to a
game is invisible to everybody, and the cost of not choosing is a refetch nobody
needed. An update reaches no other game's clients, because each game has its own
channel ([*How the version uses watch*](#how-the-version-uses-watch)).
Per-viewer concerns stay where they are: redaction decides what each connection
may see, and hiding a game is a flag on a seat.

## The session

```rust
pub struct GameSession {
    pub id: GameId,
    pub status: GameStatus,
    // …variant, language, board_layout, rules, state, bag, moves, messages,
    //   move_time_limit_seconds, turn_started_at are unchanged…
    pub seats: Vec<Seat>,                 // was `participants: Vec<ParticipantState>`
    pub current_seat: u8,
    pub turn: i64,                        // was `turn_number`; game state, walks back under undo
    pub version: i64,                     // every change, of any kind. Never decreases
    pub last_scoring_turn: i64,           // replaces `consecutive_scoreless_turns`
    removed_by_creator: bool,             // a creator's hide of the ended game, with a seat or none (U5.2); a seat's player hides on the seat
    unsaved: bool,                        // set and cleared under the lock (The one handler)
    deleted: bool,                        // set by the deleter under the lock
}
```

**Two counters, and only one of them is monotonic.**

| Counter | What it counts | Monotonic? |
| --- | --- | --- |
| `version` | every change a client can see, including chat and a rename | **yes, always** |
| `turn` | turns taken since the game started — **game state** | **no**: undo takes it back, redo returns it |

`turn` is game state: it is what undo walks, what the scoreless rule reads
(derived, in
[*Deriving beats accumulating*](71-07-client.md#deriving-beats-accumulating-and-the-scoreless-rule-is-the-case))
and what a player is shown (owner, 2026-08-29). Because it can return to a value
it already held, it keys nothing, for the same reason `version` is a counter and
not a description.

## Which changes move which counter

| Change | `version` | `turn` |
| --- | --- | --- |
| a word placed | ✓ | ✓ |
| a pass | ✓ | ✓ |
| an exchange | ✓ | ✓ |
| a chat message | ✓ | — |
| an invitation accepted or declined | ✓ | — |
| a keep asked for before the start | ✓ | — |
| a rename (`UpdateUserDetails`) | ✓ | — |
| a deleted account's seats released (`AccountDeleted`, logging `PlayerReleased`) | ✓ | — |
| a resignation, force-resign, timeout | ✓ | — |
| a start, a call-off, an abort, an administrator's force-end | ✓ | — |
| the edition or the time limit changed before the start | ✓ | — |
| an undo, a redo | ✓ | ✓ back or forward by the placements, passes and exchanges it moves; — for a departure |
| a pause, a restart, a turn reset | ✓ | — |
| a seat added, withdrawn or swapped | ✓ | — |
| a seat hidden, a reminder sent | — | — |

**`turn` is 0 when the game starts, and the move that ends the game moves it
as any other does** (design authority, 2026-12-14). Every other ending
leaves it alone, because the seat on turn is state of its own.

## Three categories of change

| Category | What is in it | Changed by |
| --- | --- | --- |
| **board** | the tiles played on the board, and nothing else | a placement; undo or redo of one |
| **the game** | the board, plus racks, scores, the turn, the seats and their invitations, resignations and timeouts, the edition and the time limit | everything not in the other two rows: pass, exchange, resign, force-resign, timeout, start, call-off, abort, a finish, a seat or invitation change, a change of edition or time limit, a keep, a rename |
| **periphery** | chat messages | posting a message; a change of edition or time limit adds one too, and is a game event |

**A category says what to redraw; `version` alone says what is stale.**
`version` moves for all three and answers *is what I hold stale*. What a
category decides is what to do, and that is a property of the **event**: the
envelope carries it as `State { game, because: Option<GameEventDto> }`, where
`GameEventDto` is a data transfer object, defined in
[*The model*](71-05-wire.md#the-model) of the wire. A client classifies the
event rather than comparing numbers:

| The client is told | It does |
| --- | --- |
| a **board** event | what a game event does, and redraw the board, because a placement also moves its score and the turn; a staged word whose cells are now taken is discarded by [the occupancy check](71-07-client.md#the-composition-is-keyed-by-game-and-seat) |
| a **game** event | redraw the panes — racks, scores, whose turn. Notify if it is now this player's turn |
| a **periphery** event | a chat badge. Nothing else moves |
| **nothing** — a refetch or a reconnect | rebuild everything, because there is no event to classify |

**Exchange is the case that shows why.** It changes the game and not the board:
a staged word survives it, but the exchanging seat's rack does not, which is why
the rack is checked on its own
([*The composition is keyed by game and seat*](71-07-client.md#the-composition-is-keyed-by-game-and-seat)).

## The message

`GameMessage` is in the design and is defined in `game-wire`
([the interface layer](71-05-wire.md#the-interface-layer)). What it needs
alongside it is the result:

```rust
pub struct Applied {
    pub version: i64,          // the version this change produced; unchanged when nothing changed or when the change is not one a client is shown (`Hide`, `ReminderSent`)
    pub event: Option<GameEvent>,  // what happened, structured — for the log and the client; None when nothing changed
    pub finished: Option<Finish>,  // the caller settles stats and ratings on the edge
    pub info: Option<InfoReason>,  // GameAlreadyStarted, for a keep or a second start after the start (nothing changed; not on an Aborted game, which is refused)
}

pub enum Finish {
    Played,                    // GAME-2's end: ranked and rated, as RATE-2 and RATE-3 say
}
```

**An administrator's force-end aborts the game, before the start as after**
(GAME-11; owner, 2026-12-21). Its record is the `Aborted` event's log row with
the administrator in `actor_id`, which tells it apart from the creator's own
abort, whose row names the creator. An aborted game records no result and
moves no rating (RATE-1), so `finished` stays `None`. Any abort or call-off
cancels the pending invitations
([*The game and its seats*](71-functional.md#the-game-and-its-seats)).

### Calling off a game

`CallOff` is the creator's *Remove Game* before the start (owner, 2026-12-29). In
one change it makes the game `Aborted` with its seats frozen, cancels the pending
invitations and takes the game off its creator's list, as their hide of a game
that is over does. So it cannot half succeed: an abort followed by a hide would
leave the game listed where the second failed.

- **Its event is `Aborted`**, logged once with the creator as actor. There is no
  new status and no field for it: a game whose seats include none `Playing` or
  `Departed` never started, which is how a client tells *Called off* from
  *Aborted*.
- **`Abort` is refused before the start and `CallOff` after it.** A creator's page
  that has not yet heard of the start still shows *Remove Game*, and pressing it
  must not end a game in play.
- **An administrator's force-end works before the start and after it** (GAME-11).
  Before the start it leaves the game on its creator's list, shown as *Called off*,
  since they did not ask for it to go; they remove it as any game that is over.

### Changing the terms

`EditionChanged` and `MoveTimeLimitChanged` change the terms of a game that has
not started (GAME-19; owner, 2026-12-29). They are two messages because each has
its own refusal and its own entry in the chat.

- **Each is checked as creation checks it**, with the same limits and the same
  refusals: `UnknownVariant`, and `MoveTimeLimitOutOfRange` with its violation.
- **The value the game already has changes nothing**, and like any command that
  changes nothing it moves no version and adds no chat entry. An answer that was
  lost can therefore be followed by the same message.
- **A new edition leaves the game as if it had been created with it**: its rules,
  board, language and full bag are built again from the game's own random seed. No
  rack exists before the start, so nothing is lost. The seats, the invitations,
  the chat and the time limit are untouched.
- **Players who have joined stay joined.** An accept that crosses with a change
  stands, under whichever terms the lock puts last, and its answer carries them. A
  change that crosses with the start either comes first, and the game starts under
  it, or is refused as `GameNotWaiting`.
- **Each adds one entry to the chat, from the game and not from a player**, whose
  content is the new value and not a sentence
  ([*The chat's entries*](71-05b-wire-types.md#the-chats-entries)). Whoever may read
  the chat sees it. It counts as a message received by every member but the
  creator, who made the change. The entry's version is the change's own.
- **Each counts as activity for RET-3**, since a creator setting the terms is still
  setting the game up (design authority, 2026-12-29).

The chat entry is part of the game's stored state. An entry stored with no kind
is a player's message, so every game stored before this reads as it did, and
`schema_version` stays 1, which has not been released. `game_messages` holds the
players' messages alone, so no migration is needed.

```rust
pub enum ApplyError {
    NotYourTurn { seat: u8 },
    SeatNotPlaying { seat: u8 },
    GameNotActive,
    GameNotWaiting,            // a call-off, or a change of edition or time limit, once the game has started; the change also once it is over
    GameOver,                  // a call-off, abort or force-end of a game already Finished or Aborted (GAME-1, GAME-11); wire code `GameAlreadyEnded`
    SeatChangeAfterStart(SeatChange),  // a seat message once the game has left `Waiting`; `SeatChange`, an enum in `apply.rs`, names its kind: Add, Withdraw, Reorder (a swap) or Invitation (accept or decline, by message or by link); wire code `GameNotWaiting`
    GameAborted,               // an accept, decline, keep or start on an aborted game: the player is told why
    InvitationNotAvailable,    // a link answered after its seat was answered or found another addressee (INV-3)
    IllegalMove(rules_shared::MoveError),
    Unknown(String),
}
```

**The enum lists the kinds of refusal; the sketch shows the main ones**, and
the built enum adds others, such as `UnknownSeatId`, `GameNotOver` and
`NotYourInvitation` (`apply.rs`). A refusal that needs a variant of its own
adds one, and each keeps its
[4.4.3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.3-api-schema.md)
sentence and reason.

**A player's message is checked before `apply`, for all but three messages.**
`apply` is a function of the game and the command, and a `GameMessage` names no
sender: the command's `sender` is the caller the interface link supplies
([the interface layer](71-05-wire.md#the-interface-layer)). Each caller is
checked where it is known:

- the message route runs `authorise` (`messages.rs`) against the following
  table, under the game's lock, inside the closure it passes to a submit
  function of the Game service, and refuses with a 403 (`NotGameCreator`,
  `NotYourSeat`);
- an in-process bot sends only for its own seats, which its glue checks
  (`require_own_engine_seat`, `bots.rs`);
- every other caller, such as a link's answer, the scheduler's sweeps, the
  admin force-end, the admin's account deletion and a rename, reaches `apply`
  through the same submit functions and sends a `SystemMessage`, which only
  `server-game` can build, so it has no sender to check against the table;
- three rows, `InvitationAccepted`, `InvitationDeclined` and `ChatPosted`, are
  decided in `apply` instead, because only the game's state tells whether the
  caller is the seat's addressee (so one caller wins a race for a seat) or
  holds a seat that may chat;
- `Hide`'s sender is checked by `authorise` and its timing by `apply`, which
  refuses a hide before the seat has left or the game is over with a 400
  (`GameNotOver`).

| Message | Who may send it |
| --- | --- |
| `Place`, `Pass`, `Exchange`, `Resign` | the seat's player |
| `Hide` | the seat's player; with no seat, the creator (owner, 2026-11-16; U5.2, DEL-5). `apply` refuses it until the seat is `Withdrawn`, `Declined` or `Departed`, or the game is `Finished` or `Aborted` (with no seat, until the game is over): `GameNotOver` |
| `ForceResign`, `Abort`, `CallOff`, `EditionChanged`, `MoveTimeLimitChanged`, `SeatAdded`, `SeatsSwapped`, `Start`, `KeepRequested` | the creator (GAME-1, GAME-6, GAME-19, RET-3) |
| `SeatWithdrawn` | the creator, or the seat's player (GAME-9) |
| `InvitationAccepted` | the seat's addressee; on an `Open` seat, any signed-in player (GAME-10) |
| `InvitationDeclined` | the seat's addressee only |
| `ChatPosted` | the creator, or the player of a seat `Invited` (its addressee, until the game is aborted), `Claimed`, `Playing` or `Departed`; not of a seat `Declined` or `Withdrawn` unless they hold another seat that qualifies (GAME-12; owner, 2026-11-16) |

For those three rows `apply` refuses:

- an accept of a seat that has an addressee, by anyone else, and an accept of
  an emailed seat with no addressee, which only its link answers
  (`ApplyError::NotYourInvitation`); an `Open` seat accepts any signed-in
  player;
- a decline by anyone but the seat's addressee, so a seat with no addressee
  cannot be declined (`ApplyError::NotYourInvitation`);
- a chat message from a caller who holds no seat that may chat
  (`ApplyError::NotSeated`).

An emailed link is answered through `LinkAccepted` and `LinkDeclined`, the
server's own messages, because the link and not the caller is the authority
([*Who may accept*](71-04-seats.md#who-may-accept); INV-2). They log
`InvitationAccepted` and `InvitationDeclined`, as the players' messages do, and
each is a `POST` ([*The routes*](71-05-wire.md#the-routes)).

`apply` also uses the sender to decide a withdrawal's and a creator hide's
effect. The command's `sender` is the log row's `actor_id`; a `SystemMessage`
has none, and its `actor_id` is set as [71-08](71-08-storage.md#database) says.
A message to a game that has been deleted is answered as one to a game that does
not exist.

**A bot's turn is noticed from the game's channel, not from `Applied`.** Every
change publishes the new state, which names the seat on turn, so a bot comes on
turn after a timeout, a force-resign or a seat leaving just as it does after a
move; `apply` hands it nothing, and the Game service starts its task
([the engine is a client](71-06-engine.md#the-engine-is-a-client)).

## The one handler

```rust
impl GameSession {
    /// The only method that mutates a game. Validates, applies, advances the
    /// version and returns the event, which a submit function's `save`
    /// records.
    pub fn apply(&mut self, command: GameCommand, now: i64)
        -> Result<Applied, ApplyError>;
}
```

Everything else on `GameSession` becomes a reader. The methods that mutate today
— `maybe_run_engine_turn`, the action handlers, the invitation writers —
either disappear into `apply` or become callers of it.

**Enforced by visibility.** `seats`, `state`, `bag`, `version` and `turn`
become private to the module holding `apply`, with readers for what the outside
needs. A second writer then does not compile, which is the difference between
this and `announce_invitation_change`.

Two other ways in are named so that they are not mistaken for writers.
`GameSession::from_snapshot` builds a game from its stored row, which is how
persistence loads one; it validates the snapshot and changes nothing. Tests
build games through `GameSession::new` and `apply`, the public path, so a test
cannot reach a state the handler could not produce.

[^d69]: Decision #469 (D69): the database holds what has happened. A failed
    save is retried by its error's class, then fails into a reload, under the
    game's lock, with an unsaved flag for any reader the failure leaves behind
    (owner, 2026-10-14). Database failure in general is #402's.

[^d70]: Decision #470 (D70): #71 Core owns the games map; #408 builds on it.
