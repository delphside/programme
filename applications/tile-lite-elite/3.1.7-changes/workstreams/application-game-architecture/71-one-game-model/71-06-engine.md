# 71 The engine

This is the first of two files on the engine, and it is read first. It holds
what is worth keeping from how an engine turn runs today and what to move away
from, the model the design replaces it with, and the technologies it rests on:
Tokio and `watch` channels, both explained in
[`71-03-version.md`](71-03-version.md), the blocking pool with a semaphore, and
a generic type over a trait, explained in [`71-05-wire.md`](71-05-wire.md).
Then it gives the argument for the engine being a client.
[`71-06b-engine-bots.md`](71-06b-engine-bots.md) holds what only the engine
needs on top of that: levels, the bots the server runs, what makes lifting the
engine out possible and where it runs. This file follows
[`71-05b-wire-types.md`](71-05b-wire-types.md); the second is followed by
[`71-07-client.md`](71-07-client.md).

## As-is

### Worth keeping

- **The engine contract is small.** `crates/engine-core/src/lib.rs` has
  `GameEngine::choose_action(EngineRequest) -> EngineResponse`. `EngineRequest`
  borrows `&GameState`, `&Rack` and `&VariantRules` and carries `seat_number`
  and `time_budget_ms`. `EngineAction` is `Place`, `Pass`, `Exchange` or
  `Resign`.
- **An engine's action goes through the methods a person's does.**
  `maybe_run_engine_turn` (`game_state.rs`) applies it with `apply_*`, so the
  server stays the authority over engine moves.
- **The search is CPU-bound work off the async workers.**
  `maybe_run_engine_turn` runs `choose_action` through
  `tokio::task::spawn_blocking`, inside `tokio::time::timeout`.
  `ENGINE_TURN_TIMEOUT` is 5 seconds and is also passed to the engine as
  `time_budget_ms` (`games.rs`).
- **A permit already bounds password hashing.** `hash_limit` is a `Semaphore`
  that `with_hash_permit` acquires (`app/auth.rs`); `engine_limit`, sized from
  `TILE_LITE_ELITE_ENGINE_CONCURRENCY` (default 2, `app.rs`), is its twin.
- **Each turn is announced as it happens, paced.** After a turn,
  `run_engine_turns` sends the state on `AppState.events` and sleeps
  `ENGINE_TURN_BROADCAST_DELAY` (120 ms) so that a watching client sees each
  move
  ([what paces it after](71-07-client.md#every-move-is-shown)).

### To move away from

- **The engine runs in the request that triggered it.** `start_game`,
  `submit_action` and `suggest_move` (`games.rs`) end by calling
  `run_engine_turns`, and the request does not return until the loop ends, so a
  person waits for every bot turn that follows their move.
- **A search holds the one games lock.** `maybe_run_engine_turn` holds the
  write lock across the `spawn_blocking` wait
  ([the lock](71-03-version.md#to-move-away-from)), so every other request
  needing it waits for each search. Searches run one at a time by that
  accident.
- **Nothing bounds how many searches run.** `engine_limit` is never acquired.
- **A search past 5 seconds makes the seat pass**, with a warning logged. Every
  other failure, such as a panic in the engine, an action `apply_*` refuses or
  an unknown engine, is answered with 400 to the person whose request
  triggered it (`game_state.rs`).
- **`suggest_move` does not use the engine crate.** It enumerates and validates
  every legal move inline in the async handler, under the write lock, with no
  `spawn_blocking`, plays the best one, against RATE-4, then calls
  `run_engine_turns` (`games.rs`). No client calls it, and WP A removes it
  ([the hint](71-09-open-questions.md#open-questions-about-the-shapes)).
- **The contract has no level and no stop signal.**
- **A slow receiver ends its socket.** `AppState.events` is a
  `broadcast::Sender<GameEventDto>` of capacity 64, and `stream_events`
  (`app/events.rs`) leaves its loop on the first `Lagged` error.
- **The 400-turn ceiling is a safety stop and not a game rule.**
  `MAX_ENGINE_TURNS_PER_TRIGGER` ends the loop, and a game can pass it, at about
  590 turns, because any placement resets the scoreless count and the first move
  uses at least two tiles. An all-engine game that reaches it stalls, because no
  request follows to run the loop again.

## The model

A bot seat is told it is its turn and returns a move when ready, driven by
its game's channel. The engine is a client of the Game service, a component of
the
[design map](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.0-design-map.md),
as a person's browser is: it hears of each change from its game's channel,
decides and submits a move for the server to accept or refuse. **Every bot is a
client, and none runs inside a request** (owner, 2026-10-14). External bots run
outside the server, in #10's harness or their own client. The server's own bots
are in-process, reached through the glue that joins layers 3 and 4 of the four.

A bot behaves like the existing client, in four layers, top-down. The layering
is that of [the interface layer](71-05-wire.md#the-interface-layer).

1. **Bot**: `Bot<L: GameLink>`, the engine and `take_turn`, which asks the
   seat's engine for a move. The same wherever it runs.
2. **Client core**: `GameLink`, from `game-wire`
   ([the interface layer](71-05-wire.md#the-interface-layer)). It yields a
   `GameUpdate` and submits a `GameMessage`, the two enums `game-wire` defines.
3. **Transport**, an adapter behind `GameLink` that moves those enums, one for
   each build:
   - `ExternalLink` turns them into JSON and back over HTTPS and the WebSocket.
   - `InProcessLink` hands them over as Rust values, through `updates_for` and
     the Game service's submit function.
4. **Server**: the Transport API, the Game service, `apply` and the Event
   stream. `publish_to_watchers` sends each change to its game's channel, and
   `updates_for` subscribes to the channels in its scope and redacts for one
   viewer, under both transports.

*The glue* is the in-process code that joins layer 3 to layer 4: one task for
each bot seat (a seat of a game under way, `Active`, held by a *listed bot*, a
bot the server's settings list), started by `ensure_bot` (`bots.rs`); the task
holds one `Bot<InProcessLink>` for that seat (a *bot object*). Every
subscriber, a WebSocket or a bot seat, is its own task. The two loops are:

```text
Bot object, on each update from its link:   // the link holds the identity,
                                            // the object none
    GameUpdate::Game { view, .. }:
        if view.status is Finished or Aborted:
            the object ends                   // its seat is never on turn again
        let number = view.number_of(seat_id)  // the object holds its seat's id
        if view.status == Active
           && view.current_seat == number:
            if let Some(msg) = take_turn(player, &view, number, budget) {
                match link.submit(view.game_id, msg):
                    NotSaved { retry_after }:  // 503: the game was reloaded
                        after retry_after, submit msg once more
                    anything else: wait for the next update
            }
    GameUpdate::GameRemoved(_):
        the link ends, and so does the object

Bot task (the glue), one per bot seat, made by ensure_bot:
    find the listed bot that holds the seat, and its engine
    open an InProcessLink, which runs updates_for over the seat's own game
    make the Bot object for the seat, and run it
    the task ends when its object ends, when the link cannot be opened, when no
    listed bot or engine plays the seat's variant, or when the engine refuses
    the bot's level
```

**A bot object ends with its game.** A finished or aborted game keeps its seats
until it is deleted, up to seven days later
([RET-1](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#retention)),
so the object, and the engine player it holds, ends on the first view that shows
the game over, rather than with the seat. At start-up `resume` makes a task only
for the bot seats of a game under way.

**A move that was not saved is sent once more.** A failed save answers 503 with
`Retry-After`, reloads the game and publishes nothing
([the one handler](71-03-version.md#the-one-handler)), so no update would wake
the object. It submits the same move once more after `Retry-After`, and then
waits; a game whose reload also fails leaves the seat to the
[move time limit](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#move-time-limits),
as a silent human's would be. Any other refusal is final, because the move it
answers has been overtaken or was illegal.

A person's move reaches both kinds of task and the bot replies (the arrows are
those of
[the move sequence](71-10-documents-changed.md#12--the-move-sequence): `->>` a
call, `-->>` a return, `--)` an asynchronous delivery):

```mermaid
sequenceDiagram
  title One move from a person, and the bot's reply
  participant C as Person's client
  participant R as Route handler
  participant GS as Game service
  participant A as apply
  participant P as publish_to_watchers
  participant GW as Game watch
  participant WT as WebSocket task (one per socket)
  participant BT as Bot task (one per bot seat)
  participant B as Bot#lt;InProcessLink#gt;, one per seat

  C->>R: submit the move over HTTPS
  R->>GS: call the Game service
  GS->>A: apply the message
  A-->>GS: Applied
  GS->>GS: a submit function saves and logs it
  GS->>P: publish
  P->>GW: write the state with its cause
  P-->>GS: published
  GS-->>R: confirmed
  R-->>C: confirmation
  GW--)WT: the state with its cause
  Note over WT: runs updates_for, redacting for the person
  WT--)C: frame over the WebSocket
  GW--)BT: the state with its cause
  Note over BT: runs updates_for, redacting for the bot's account
  BT--)B: the state, for that seat
  B->>B: take_turn, the engine decides
  B->>GS: submit through the link
  GS->>A: apply the bot's message
  A-->>GS: Applied
  GS->>GS: a submit function saves and logs it
  GS->>P: publish
  P->>GW: write the state with its cause, and the delivery repeats
```

## Tokio

Tokio is explained in
[`71-03-version.md`](71-03-version.md#the-tokio-technology), the first file to
rely on it.

### How the engine uses Tokio

Each WebSocket and each bot seat's glue is its own task. A search leaves the
worker through [the blocking pool](#the-blocking-pool-and-the-semaphore), and
holds no per-game lock while it runs.

## Watch channels

`watch` is explained in
[`71-03-version.md`](71-03-version.md#the-watch-technology), the first file to
rely on it.

### How the Event stream uses watch

**`on_event` hears through `updates_for(scope, &ViewerAccess)`**, the one
function that redacts for a recipient, under both transports. The Event stream
is a registry from game ID to that game's `watch` channel (`app/events.rs`),
which holds only the latest state. A game's channel exists while the game is in
the server's map: `open_feed` makes it when the game is loaded or inserted, and
`close_feed` ends it when the game is deleted. The last subscriber leaving sets
the channel's value back to `Idle` (`Drop for GameUpdates`). The Game service
publishes only while anybody is subscribed (`game_is_watched`), and
`publish_to_watchers` writes the full, unredacted state to its game's channel
only, so an event reaches the sockets of its game and no others, and the cost of
a change grows with that game's receivers only. **An account subscribed to every
seated game also has a `watch` of its list of seats**, a `Vec<SeatRef>`
([the interface layer](71-05-wire.md#the-interface-layer)). In WP A no seat-list
watch is built and `updates_for` has only the one-game scope below; the watch,
and the scope covering every game an account sits in, arrive with the socket
that carries them (#10 *Bot client harness*), and what follows is that watch as
the design has it. A seat is in an account's list while the account is its
player, or, for an `Invited` seat, its addressee, whatever the seat's state,
until the start drops it or its game is deleted. The watch exists while it has a
subscriber: the first builds it from the stored seats, and it is dropped with
the last. The Event stream writes the list of each account whose set of
`SeatRef`s the change altered, once #10 adds it: a game created, a seat added,
an invitation passed to its addressee (it had none before), an open seat taken,
or seats dropped at the start. A withdrawn or declined seat stays in the list
until the start drops it. A swap or the start's renumbering alters no `SeatRef`,
because a `SeatRef` names the seat's `id`
([*The seat*](71-04-seats.md#the-seat)). Deleting a game writes the list of each
account its seats name, players and addressees alike. The scope decides what a
subscriber receives:

| Scope | Who subscribes | Receives |
| --- | --- | --- |
| one game | the WebSocket handler, as today; the glue, once for each bot seat | that game's channel |
| every seated game | an external harness, once a socket carries the list ([71-05b](71-05b-wire-types.md#the-envelope)) | the channel of each game it holds a seat in, and the account's seat list |

**A subscription starts with the current state.** The first yields cover
start-up and, for a WebSocket, reconnection, so a game already on the bot's turn
is played:

- A scope of one game yields that game's current `GameView`.
- A scope of every seated game yields the account's current `Seats`, then the
  current view of each game in it.
- These first views carry no `because`. Each change after them follows, built
  with `view_for` for this recipient.
- `updates_for` joins a game's channel before it reads the game, so no change
  falls between, and it joins the channel of a game when the list gains its
  first seat, so a seat added later brings that game into scope.
- The socket converts each `GameView` to a frame with `game_to_dto`; the glue's
  link gives each view, as it is, to the bot object of its seat.

**The state supersedes; the `because` of a skipped state is dropped by design.**
A `watch` value is the state with its `because`
([the envelope](71-05b-wire-types.md#the-envelope)). A receiver that keeps up
sees every value and always reads the latest state, so it never lags. A slow one
skips states: it sees the version jump by more than one and treats `because` as
absent, which rebuilds everything
([the *nothing* case](71-03-version.md#three-categories-of-change)). The move
list is part of the state, so nothing is lost. Push notifications come from
Notifications, which the Game service reports each event to, so a skipped watch
value loses none. A slow receiver skips states and carries on, and the client
ignores a version it has passed (`should_apply_update`,
[the client's as-is](71-07-client.md#worth-keeping)).[^watch]

**What leaves the seat list, and a game's channel:**

- A seat removed from a game that stays shrinks the list, and `updates_for`
  leaves that game's channel only when the list holds no seat in it.
- A game deleted, in the capacity sweep or in `admin_delete_game`, takes its
  seats from every list, and its channel closes (the diagram).
- A game finished or aborted keeps its seats until it is deleted, but its bot
  objects end on the first view that shows it over (the model, above).

Deleting a game goes through the Event stream:

```mermaid
sequenceDiagram
  title Deleting a game
  participant D as Capacity sweep or admin_delete_game
  participant DG as delete_game (app.rs)
  participant ES as Event stream
  participant GW as Game watch
  participant SW as Seat-list watches
  participant U as updates_for, one per subscriber
  participant BT as Bot task (the glue)
  participant B as Bot object

  D->>DG: delete the game
  Note over DG: deletes its rows, takes the game's lock, sets deleted,<br/>removes it from the map
  DG->>ES: close_feed
  ES->>GW: drop the sender
  ES->>SW: write the new seat list of each account its seats name
  GW--)U: the channel closes
  U--)BT: GameRemoved
  BT--)B: GameRemoved, and the link ends
  Note over B,BT: the bot task ends with its object
```

**`publish_to_watchers` writes once, and each subscriber is its own task.** It
writes the new state to the game's `watch`. Every subscriber is its own task
compiled for one concrete type, so the server treats a WebSocket and a bot
alike: a WebSocket task converts the state to a frame and writes its socket, and
a bot seat's task gives the state to its object, which gives it to its engine.
Each WebSocket task runs `updates_for` for its socket. The glue runs one task
for each bot seat (`ensure_bot`, `bots.rs`), each running `updates_for` over its
own game.[^watch]

## The blocking pool and the semaphore

### The blocking pool technology

Three tools turn a computation that never awaits into bounded work
([docs.rs](https://docs.rs/tokio/latest/tokio/task/fn.spawn_blocking.html)):

- `tokio::task::spawn_blocking(f)` runs a synchronous closure on a separate
  blocking pool, capped at 512 threads by default, and returns a `JoinHandle`
  to await. A panic in the closure comes back as a `JoinError`. **The closure
  cannot be cancelled once it has started**: aborting the handle, or dropping
  it when `tokio::time::timeout` elapses, stops the waiting and leaves the
  thread running to the end.
- `tokio::sync::Semaphore` holds a number of permits. `acquire_owned` on an
  `Arc<Semaphore>` waits its turn, first come first served, and returns an
  `OwnedSemaphorePermit`, which owns its share of the semaphore, so it can be
  moved into a `'static` closure, and which returns the permit when dropped.
- A `std::sync::atomic::AtomicBool` is a flag a running thread can check
  cheaply. Rust has no way to kill a thread, so asking it to stop is
  cooperative: the code that runs checks the flag.

### How the engine uses the blocking pool

The search is CPU-bound, so it runs through `spawn_blocking`, as today; the
change is what bounds it, and what happens when it fails.

- **How many searches run at once is bounded.** Once a search holds no lock, N
  bot games on turn are N parallel searches, so every search takes an
  `engine_limit` permit before it starts. A hint, which WP A removes until
  #585 builds one, takes one too once it is built
  ([the hint](71-09-open-questions.md#open-questions-about-the-shapes)).
  `engine_limit` is `TILE_LITE_ELITE_ENGINE_CONCURRENCY`, default 2, the VM's
  core count, and it replaces the lock's accident [^d62]. This is the pattern
  `with_hash_permit` in `app/auth.rs` already follows for password hashing.
- **The permit lives as long as the thread does.** It moves into the blocking
  thread and is released only when the engine returns, not when the time runs
  out, so a search that overran its time and cannot be cancelled still counts.
  `ENGINE_TURN_TIMEOUT` starts once the permit is held, so a queued bot loses
  none of its time; the queue itself is bounded by the move time limit.
- **An engine is asked to stop, and a broken one keeps its permit.**
  `EngineRequest` gains a `stop: &AtomicBool`, set when the time runs out, and
  an engine checks it as it searches. One that ignores it, or has hung, holds
  its permit until it returns: the bound stays true at the cost of capacity, and
  a permit held well past its time is logged as an alert. Only a restart frees
  it. Forcing a stop needs a separate process or a sandbox such as a WebAssembly
  runtime with deadline interruption, which is the reason to adopt either, for
  an engine not trusted to honour the signal.
- **A search that fails stays the bot's problem.** An engine error, a panic
  (the `JoinError`) or a search past its budget leaves the seat on turn, as a
  silent human's would, until the move time limit retires it. The failure is
  logged, and never returned to the human whose move set it off.

```mermaid
sequenceDiagram
  title The life of a search permit
  participant B as Bot object
  participant S as engine_limit
  participant T as Blocking thread

  B->>S: acquire_owned, waiting its turn
  S-->>B: the permit
  Note over B: ENGINE_TURN_TIMEOUT starts
  B->>T: spawn_blocking, the permit moves in
  T->>T: the engine searches, checking the stop flag
  Note over B,T: time runs out: the timeout ends the wait and sets the<br>stop flag, and the permit stays with the thread
  B->>B: log it, leave the seat on turn
  T-->>T: the engine returns
  T->>S: the permit drops
```

## A generic type over a trait

A trait and a generic type over one are explained in
[`71-05-wire.md`](71-05-wire.md#the-generic-type-technology), the first file to
rely on them.

### How the engine uses a generic type

`Bot` is generic over its link for the reason in
[the interface layer](71-05-wire.md#how-the-interface-layer-uses-a-generic-type).
The engine itself is chosen at run time, so it stays dynamic: `start` returns a
`Box<dyn EnginePlayer>`, a trait the design adds. Today's dynamic dispatch is
`Arc<dyn GameEngine>` in `EngineRegistry` (`game_state.rs`).

## The engine is a client

The engine is a client because of the goal that engine code cannot tell whether
it is running in the server or in a client
([the goal](71-02-overview.md#the-goal)). While the loop
stays in place, the in-process engine and an external one are two ways to play,
and they drift apart, which is the real cost of leaving it. As a client the two
differ only by transport, which makes the external harness (#10) a plug-in. The
lock stops being held through a search and the request returns as soon as the
person's move is applied. The lock gave one search at a time, by accident, which
a permit now gives on purpose. The timeout and the turn ceiling kept a request
from hanging on a bot, which
[the move time limit](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#move-time-limits)
now does for a bot that never answers.

### What follows from the engine being a client

- The request that triggers a bot's turn returns as soon as the human's move
  is applied. `MAX_ENGINE_TURNS_PER_TRIGGER` stops being needed: it bounds a
  loop that no longer exists, and a bot that never answers is already handled
  by the move time limit, exactly as a silent human is.
- The search runs holding no lock
  ([the per-game lock](71-03-version.md#how-the-version-uses-tokio) is not held
  across one).
- **Every change can put a bot on turn**, not only a move: a timeout, a
  force-resign or a seat leaving each hand the turn on, and each is published,
  so the bot hears of it from its game's channel whichever it was. The Game
  service starts a seat's bot task (`ensure_bot`, `bots.rs`, called from
  `game_service.rs`) after it saves a change to a game under way.
- **The submitted move is re-validated on arrival**, because the game may have
  moved while the engine was thinking: aborted, or its seat retired. A human
  gets that check today; a bot searching off the lock needs the same one. That
  is what makes it a client and not a special case: it proposes a move and may
  be told no. A rejection is a normal answer.

[^watch]: Owner, 2026-10-20: the per-game channel is a `watch`, the account's
    seats are a `watch`, and one task per subscriber.

[^d62]: Decision #462 (D62): `engine_limit` bounds parallel searches and hints;
    the default stays 2, the VM's core count. The search's time starts once
    the permit is held, and the engine is sent a stop signal (owner,
    2026-10-14).
