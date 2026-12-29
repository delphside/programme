# 71 The client

This file holds the client: what is worth keeping from today and what to move
away from, the model, the technologies it is built on (Dioxus, and WebAssembly
as the client uses it), then the design: stop clearing and start matching,
where the state lives, how updates are centralised, how the composition is
keyed, the three tile states and deriving against accumulating. It follows
[`71-06b-engine-bots.md`](71-06b-engine-bots.md) and is followed by
[`71-08-storage.md`](71-08-storage.md). Tokio and `watch`, which the server
side of this design uses, are explained in
[`71-03-version.md`](71-03-version.md#the-tokio-technology); WebAssembly in
[`71-05-wire.md`](71-05-wire.md#the-webassembly-technology); Dioxus is
explained here, once.

## As-is

The client is `crates/ui`: Dioxus, compiled to WebAssembly for the browser, and
natively for a desktop build. Its state is in `RootApp` (`app.rs`, 5,522 lines).

### Worth keeping

- **`should_apply_update`** (`app.rs`) is one pure, unit-tested rule: a
  different game ID always applies; for the same game only a strictly greater
  `version` wins. HTTP responses and WebSocket frames have no ordering between
  them, and this keeps a late one from replacing a newer state.
- **The socket loops** (`subscribe_to_game_events_impl`, native and WebAssembly
  versions) stop when `websocket_game_id` no longer names their game, so a
  connection left over from a game the player has left cannot write to the
  selected one.
- **`clear_session_state`** deselects and resets together, which is the right
  shape for signing out.
- **`rack_order`** is the one value already matched rather than cleared: the
  render body rebuilds it when its length differs from the rack's
  (`app.rs`, near `unordered_rack_tiles`).
- **Three tile states are already drawn.** A staged tile is
  `tile-face tile-face-staged` (`board_view.rs`); a tile of the last move has
  `board-cell-last-move` on its cell, from `last_move_board_indices`
  (`views/home.rs`, unit-tested on `positions`); other tiles are `tile-face`.
- **Nearly everything is derived on render**: 80 `use_signal`, 3 `use_effect`
  and no `use_memo` across the crate.
- **`e2e/tests/ui-state.spec.ts`** states the rule from outside the client:
  after any event that changes which game is selected, every dependent pane
  matches the new selection, including when the new selection is nothing. It
  has eight cases, written against the intended behaviour, and six pass. The
  Remove case was mutation-tested: deleting `game.set(None)` from
  `on_remove_game` turns *Remove clears the board and rack* red with seven rack
  tiles still on screen, so the passing tests hold something up and do not pass
  vacuously.

### To move away from

- **No selection state.** `selected_id` is read back out of the loaded DTO (a
  data transfer object, defined in [*The model*](71-05-wire.md#the-model) of the
  wire) (`game().as_ref().map(|current| current.id.clone())`, `app.rs`), so
  `game: Signal<Option<GameStateDto>>` holds both *what is selected* and *what
  has been loaded*. "Selected, not loaded yet" cannot be said, and "nothing
  selected" means discarding the DTO, so deselecting and clearing the panes are
  the same action and one can happen without the other.
- **A placeholder game keeps the board mounted.** With nothing selected the
  view uses `empty_live_game()` and carries `is_live: game().is_some()`
  separately (`app.rs`), so nothing forces a dependent pane to recompute when
  the selection changes; only a remembered call does.
- **The same reset is written five ways.**
  - `reset_composer_state` clears 7 signals and is called from 10 sites, one of
    them `clear_session_state`.
  - `clear_session_state` clears those 7, plus session, game, summaries and
    socket, and has 3 callers.
  - `on_clear_staged` is inline and clears 5 of the 7, omitting `exchange_mode`
    and `exchange_selected`.
  - `on_remove_game` does `game.set(None)` when the removed game is the
    selected one, and nothing else.
  - The `rack_order` reset is a bare `if` in the render body.
- **Nothing on the update path resets anything.** `apply_game_update` compares
  versions and swaps the DTO, and its 21 call sites in `app.rs`, with the two
  socket loops, never touch the composer. A server-pushed change, including one
  that ends the game, leaves a half-composed move in place. Two cases of the
  e2e file fail for this and are `test.fixme`: *aborting a game clears the move
  being composed*, where the staged tile survives onto a game that is over, and
  *Remove after composing a move leaves nothing behind*, where the staged tile
  is left drawing on an empty board with no game selected.
- **The scoreless rule is an accumulator.** `consecutive_scoreless_turns: u8`
  (`game_state.rs`, server) is reset by any placement and incremented by a pass
  and by an exchange, against `SCORELESS_TURN_LIMIT` (6).

## The model

The client holds four groups of state, by what makes each invalid:

- The *selection*, `selected_game: Option<GameId>`: intent, and nothing else.
- The *server cache*, `game` and `game_summaries`: replaced, never edited, and
  valid only for the current selection.
- The *composition*: the move a player is building from staged tiles, a cursor
  and an exchange choice. It is six of the seven composer signals
  (`staged_placements`, `selected_cell`, `direction_override`,
  `selected_blank_letter`, `exchange_mode` and `exchange_selected`), and is
  valid only against one game and seat, while its cells are free and its tiles
  still in the seat's rack. The client keeps one for each game and seat.
- The **session**, the **transport** (`IS_ONLINE`, `websocket_game_id`) and the
  **presentation** (`rack_order`, chat visibility and `dragging_tile_id`, the
  seventh composer signal), which are orthogonal to all of it. A tile being
  dragged is a gesture in progress and ends with the gesture; what it drops
  becomes a placement in the composition.

The composition is the only group that goes stale, and it has a *composition
key*, the game and the seat. The rule is **stop clearing, start matching**: the
composition is stored with its key and filtered on read, so a *live
composition* is one whose key matches the current selection and whose cells and
tiles are still as it left them. No handler clears it, so a writer that forgets
cannot cause the failure.

The server cache has one writer, `on_server_state`, which applies a state of the
selected game when `should_apply_update` says so. The rest follows from what
Dioxus does and does not do for the client.

## Dioxus

### The Dioxus technology

Dioxus is a Rust framework for user interfaces built from components, functions
that describe what to show for the current state. This file describes version
0.6.3, the one in `Cargo.lock` (`dioxus`, `dioxus-core`, `dioxus-signals`,
`dioxus-web`); #290 (WP F) moves the client to 0.7, and its tests are what show
that what is used here still holds.

- A *component* is a function, marked `#[component]`, that returns an `Element`
  built with the `rsx!` macro. Its arguments are its *props*, which must be
  `Clone` and `PartialEq` so that Dioxus can tell whether a child needs to run
  again.
- The Document Object Model (DOM) is the browser's tree of the elements of the
  page. A *virtual DOM* is a tree of the same kind that Dioxus holds in
  memory: running a component builds a new one, Dioxus compares it with the
  previous and changes only the difference in the real page, through
  `dioxus-web` in a browser. A `key` attribute on repeated elements says which
  is which between renders.
- A *hook* is a function named `use_…` that keeps state for a component
  between runs. Hooks are called on every run, in the same order, never inside a
  condition.
- `use_signal(|| initial)` returns a `Signal<T>`, a small `Copy` handle to a
  value the runtime holds, so it can be moved into closures and async blocks.
  `signal()` clones the value and `signal.read()` borrows it. Either, called
  while a component renders, makes the component a *subscriber*; `peek()` reads
  without subscribing. `set`, `write` and `with_mut` replace or change the value
  and mark every subscriber to run again.
- Subscription happens only by reading while rendering. A read in an event
  handler or in an async task subscribes nothing.
- `use_memo` caches a value computed from signals and recomputes it when they
  change; `use_effect` runs code after a render and again when the signals it
  read change; `spawn` runs a future, here an HTTP call, tied to the component
  that started it.
- `Signal::global(|| initial)` makes a `GlobalSignal`, a signal that is not
  tied to one component.

### How the client uses Dioxus

- **Propagation, free.** Read a signal in the render body and the component
  runs again when it changes. The client leans on that everywhere: derived
  values such as `can_start`, `can_stage_moves` and `selected_id` are computed
  on render, which is the idiomatic thing, and not stored.
- **Invalidation, not free.** Dioxus renders a stale value faithfully. Nothing
  tells it that `staged_placements` stopped meaning anything when `game`
  changed, because nothing in the code says the two are related.

The client takes a different shape from the server's one event type and one
handler, and the reason is Dioxus: it is already an update mechanism, so a
reducer would sit on top of the framework's own propagation and duplicate it,
at the cost of rewriting a 5,500-line component.

## WebAssembly

WebAssembly is explained in
[`71-05-wire.md`](71-05-wire.md#the-webassembly-technology), the first file to
rely on it.

### How the client uses WebAssembly

- **One crate, two targets.** `cfg(target_arch = "wasm32")` selects `gloo-net`
  for HTTP and WebSocket, `gloo-storage` for the token and `gloo-timers`; the
  native build selects `reqwest`, `tokio-tungstenite` and `tokio`.
- **The rules run in the browser.** `rules-shared` is compiled into the wasm
  module, and `client_rules.rs` validates and scores a staged word with it, as
  [the wire's as-is](71-05-wire.md#worth-keeping) records. Where a dictionary
  is compiled in natively, on wasm it is fetched (`load_client_dictionary`). The
  composition's [validity re-check](#the-composition-is-keyed-by-game-and-seat)
  is this code run on every board change.
- **A search in the browser would run on the main thread** unless moved to a
  worker, which bears on where an engine can run
  ([lifting the engine](71-06b-engine-bots.md#what-makes-lifting-it-possible)).

## Stop clearing; start matching

**Clearing is a push model**: every writer must participate, and one that does
not is a defect found in testing, which is how ten remembered calls and the
sites that forgot came about. **Matching is a pull model**: nobody
participates, and a writer that forgets cannot cause the failure.
`on_remove_game` sets the selection to `None` and is finished; the staged tile
disappears because it no longer matches, not because anything remembered it.

Matching is already in this codebase: the `rack_order` reset
([worth keeping](#worth-keeping)) is the same idea, inline, which is why it is
not one of the composition's signals.

Three kinds of state remain, and each has a maintainer:

| Kind | Where it lives | Who maintains it |
| --- | --- | --- |
| derived (`selected_id`, `can_stage_moves`, …) | not stored, computed on render | Dioxus |
| keyed (the composition) | stored with its key, filtered on read | Dioxus |
| side effects (token storage, socket teardown) | one function each | the code, about two of them |

**One consequence, taken deliberately.** Under matching, the composition of a
game not selected is ignored, not destroyed, so leaving a game mid-turn to check
another and coming back restores the half-typed word. That is better behaviour
than clearing it and costs nothing: the bug fix and the small feature are the
same change.

## Where the state lives

```rust
selected_game: Signal<Option<GameId>>,    // intent
cache:         Signal<Option<GameView>>,  // what the server last said
compositions:  Signal<HashMap<CompositionKey, Composition>>,

pub struct Composition {
    pub staged: Vec<StagedPlacementView>,
    pub cursor: Option<usize>,
    pub direction: Option<DirectionDto>,
    pub blank_letter: Option<String>,
    pub exchange: Option<HashSet<usize>>,
}
```

The cache holds `game-wire`'s `GameView`
([the interface layer](71-05-wire.md#the-interface-layer)), which the client
builds from each `GameStateDto` it receives.

Six of the seven composer signals become one struct, kept for each
[composition key](#the-composition-is-keyed-by-game-and-seat), so staging a word
in a second game, or for a second seat, leaves the first where it was:
`exchange_mode` and `exchange_selected` become the one `Option`, `exchange`.
`dragging_tile_id` stays a plain signal among the presentation state. The
selection is `selected_game` and `selected_id` is no longer read back out of the
loaded DTO, so *deselect* and *clear the panes* are separate things.

## How updates are centralised

**One entry point for anything the server says.** `apply_game_update` is called
from 21 sites in `app.rs` today, each a place that could forget something. It
becomes one:

```rust
/// The only function that writes `cache`. Every answer that carries a game's
/// state (an `AcceptedDto.game`, or a link's accept's) and every socket
/// frame arrives here.
fn on_server_state(&mut self, incoming: GameView, because: Option<GameEventDto>) {
    if self.selected_game.peek().as_ref() != Some(&incoming.game_id) { return; }
    if !should_apply_update(self.cache.peek().as_ref(), &incoming) { return; }  // as today
    self.cache.set(Some(incoming));
    self.board_drawn_changed();  // the composition key, below
}
```

**A state is applied only while its game is the selected one**, so an answer
that arrives late, after the player has moved to another game, leaves the open
game in place. The selection changes first and the game's state follows, so the
state of the game just opened always passes. `should_apply_update` then
compares versions for the same game, and applies the first state of a game that
the cache does not hold (design authority, 2026-12-23).

The centralisation worth having is **one writer of the server cache**, and the
rest stays with Dioxus. The composition is read through `live_composition`, in
[the key's section](#the-composition-is-keyed-by-game-and-seat), so no writer
has to participate and a writer that forgets cannot cause the failure.

**Two side effects stay explicit**, because they are not state: storing the
session token, and tearing down the socket. Everything else is derived on
render.

## The composition key

### What the composition is keyed on

The key is **the game and the seat**, and nothing else. Whether a composition
is still live is checked against the state the client already holds
([*The composition is keyed by game and seat*](#the-composition-is-keyed-by-game-and-seat)),
so nothing is stored or bumped to keep it.

`version` cannot serve. It moves for any change, including an opponent's chat
message, and keying on it would wipe a half-typed word every time somebody
typed in the panel. That is the same failure as clearing, arrived at from the
other direction. `turn` cannot serve either: undo takes it back, so a
composition keyed on turn 8 would match again after an undo and redo, against a
board that has moved on.

`turn` still comes back as game state, separate from `version`: undo walks it,
the scoreless rule reads it and the player is shown it.

### The composition is keyed by game and seat

A play displaces a staged word only when a tile lands in one of its own cells,
and a staged word ends when a tile it uses leaves the rack (owner, 2026-08-29).
An opponent playing elsewhere takes nothing away, so no counter is part of the
key:

```rust
pub struct CompositionKey {
    pub game: GameId,
    pub seat: u8,
}

fn live_composition(&self) -> Option<Composition> {
    let selected = self.selected_game.peek().clone()?;
    let game = self.cache.peek().as_ref()?;
    let key  = CompositionKey { game: selected, seat: self.acting_seat()? };
    let c    = self.compositions.peek().get(&key).cloned()?;
    (key.game == game.game_id && still_stands(&c, key.seat, game, &self.board_drawn()))
        .then_some(c)
}

/// The conditions a composition is held to, in one place.
fn still_stands(c: &Composition, seat: u8, game: &GameView, drawn: &BoardState) -> bool {
    game.status == GameStatus::Active
        && c.staged.iter().all(|s| drawn.is_empty(s.index))
        && staged_tiles_still_held(c, seat, game)
}
```

**A composition is live only while its game is the selected one**, so removing
or deselecting the game takes it off the board at once. **The other three
conditions compare against the state the client already holds**:

- the game is `Active`;
- the cells are empty on [the board drawn](#every-move-is-shown);
- the seat's rack still holds the letters staged, counted letter by letter.

So a staged word ends with its game, on the update that says so: D57 requires it
for an `Aborted` game,[^d57] and the status condition covers `Aborted` and
`Finished` alike (design authority, 2026-12-13). The rack check covers what the
board check cannot: a rack changes without the board changing, after an exchange
or a timeout returning tiles to the bag. Nothing is bumped and nothing can be
forgotten in a handler.

The same conditions hold the rest of the composition (design authority,
2026-12-23):

- an exchange choice ends when a tile chosen for it leaves the rack;
- the cursor goes when its cell is filled, and the staged word stays.

**A word that has ended stays ended.** `board_drawn_changed` drops each
composition of the selected game that no longer passes `still_stands`, so an
exchange that happens to draw the same letters does not bring an old word back.
It is called from the two places that change the board drawn, `on_server_state`
and a playback step. Leaving a game drops nothing, which is why coming back
restores the word.

### Which seat a composition is for

A player may hold two seats in one game (GAME-4). Both racks are drawn, and one
of the two is the *acting seat*, the seat staging and exchanging apply to:

- it is the player's seat on turn, or while neither is on turn, the one that
  plays next;
- the player may pick the other, and the pick holds until the turn next reaches
  one of their seats.

A word is live only for the acting seat; the other seat's word is kept under
its own key and returns with its seat (design authority, 2026-12-23).

**Composing does not need the turn; submitting does.** A composition survives
an opponent's turn, so a player can arrange a word while waiting (#88, carried
by this project). The client offers Submit only when `current_seat` is the
key's seat, and the server refuses anything else with `ApplyError::NotYourTurn`.

**Validity is a separate question from survival**, and conflating them would
throw work away. An opponent playing *adjacent* to a staged word leaves its
cells free but may make the word illegal: a cross-word that no longer exists,
or a connection that has become something else.

| Case | What happens |
| --- | --- |
| the cells are taken | the tiles come back to the rack. There is nowhere for them to be |
| the cells are free but the word is now illegal | **the tiles stay**, and the client says so |

Because the client runs the rules, it can re-validate on every board change and
mark the word rather than silently dismantling it.

## Three tile states, and all three already exist

Owner, 2026-08-29: *"we will need to make sure that staged, just played, and
previously played tiles are easily distinguished"*, and *"we currently
distinguish tile played in the last move."* This is a **requirement to
preserve**, and the third state is on the **cell**:

| State | Drawn as | Driven by |
| --- | --- | --- |
| **staged** | `tile-face tile-face-staged` | the composition |
| **just played** | `board-cell-last-move` on the cell | `last_move_cells: HashSet<usize>` |
| **previously played** | `tile-face` | the board |

So what this change owes is that all three survive it. Two things put that at
risk, and neither is obvious from the type definitions:

**`last_move_cells` is computed from the DTO's move list.**
`last_move_board_indices` reads the `positions` of `moves.last()`. Once
`MoveRecordDto` changes with the seat model and `description` becomes
structured, the computation has to be checked rather than assumed: it is exactly
the kind of derived value that keeps working until it quietly does not. Its unit
tests build records by hand, so they would not notice.

**The staged state must survive board changes that do not touch its cells, and
go when they do.** Today nothing on the update path clears the composer
([*To move away from*](#to-move-away-from)), so the staged class survives every
update, including one that takes its cells, and no test would notice either
failure. The key makes it go when a tile is played in one of its cells, and
only then.

### An enhancement this makes cheap, outside this change

*"Just played"* means the **last move**. A player returning after several moves
sees only the most recent one highlighted, and what they actually want is
everything that happened while they were away.

The client knows the version it held before the update, because
`should_apply_update` compares against it, so *"since the version I last held"*
is derivable, **if move records carry the version they happened at**:

```rust
pub struct MoveRecordDto {
    pub version: i64,      // new — which version this move produced
    // …the rest as today; `description` becomes structured…
}
```

One field, no server state, and the log wants it anyway. It is listed
separately and not folded in, because it is a change to what a player sees, and
that is somebody's decision and does not arrive with a refactor.

## Deriving beats accumulating, and the scoreless rule is the case

Owner, 2026-08-29: *"is turn useful for the terminating condition where there
are multiple non-scoring turns?"* Yes, and it is the better shape.

The game carries an accumulator, `consecutive_scoreless_turns` (see
[to move away from](#to-move-away-from)). It is replaced by a mark:

```rust
pub last_scoring_turn: i64,
// the rule, at the point of use:
let scoreless = self.turn - self.last_scoring_turn;
```

**Three things get better, and the third is the one that matters under undo.**

**It is checkable.** `turn - last_scoring_turn` can be verified against the move
log; `consecutive_scoreless_turns` is a number that can only be trusted. A
count that nothing can contradict is a count that can be wrong for a long time.

**The rule is not baked into the stored value.** Changing the limit from six to
eight is a comparison changing, not stored counters meaning something new.

**And it survives undo without unwinding.** Undo produces a new higher version
whose content is an earlier state, so every field is restored together, and a
derived quantity is right the moment its inputs are. An accumulator restored the
same way is also right; the difference appears if undo is ever implemented as
*applying an inverse* rather than restoring, where every accumulator needs its
own decrement and one that is forgotten is silently wrong. Deriving means there
is nothing to forget.

This is a choice of shape and fixes no bug that exists: as the design has undo,
restore and not inverse, the accumulator would also survive. The derived shape
stays correct if the undo strategy changes, at a cost of nothing.

*Scoreless* keeps its meaning: a pass or an exchange, each a turn, so `turn`
advances for both, and any placement ends the run. If either ever stops
advancing the turn, this derivation breaks silently, which is worth a test
rather than a comment.

## Every move is shown

**Requirement** (owner, 2026-11-15): every move is displayed, slowly enough for
the browser to draw it and for a person to register it. Today a client that
receives an update before it has drawn the last one skips the last one, so a
bot-against-bot game can show only its final position. The server's 120 ms pause
([the engine's as-is](71-06-engine.md#worth-keeping)) goes when a bot becomes
a client.

**The client paces what it shows, as a playback queue** (owner, 2026-11-15).
The game runs at the speed its seats play. No wire change is needed: every state
carries the whole move list (`moves: Vec<MoveRecordDto>`), and each record has
the `positions` it filled:

- The client keeps `shown_moves`, the number of moves drawn so far, in
  presentation state. When a state arrives with more moves, `shown_moves`
  steps forward one move at a time. The first new move is drawn on arrival, and
  each is held for the playback interval before the next.
- The board drawn is the server's board with the cells of every move after
  `shown_moves` left empty, and each seat's score is the sum of its
  `score_delta` up to `shown_moves`, which holds because
  [every score change is a move record](71-05b-wire-types.md#every-score-change-is-a-move-record).
  Both are derived on render, so a state that arrives mid-playback only
  lengthens the queue.
- **just played** marks the cells of the last turn up to `shown_moves`, not of
  `moves.last()`; a `rack_adjustment` is not a turn.
- While the queue is behind, the viewer cannot stage, submit a play, pass or
  exchange, so a player never moves against a past board. Taking staged tiles
  back and rearranging the rack stay available, and so does resigning. A word
  already staged is checked against the board drawn, so it stays until the move
  that takes its cells is shown.
- A viewer's own move is drawn at once: `shown_moves` jumps to it, past any move
  still waiting before it.
- Selecting a game, or reconnecting, sets `shown_moves` to the full count: a
  game opened after the fact shows where it stands rather than replaying it. A
  state with fewer moves than are shown, as an undo would send, does the same,
  until WP E compares [the moves two states share](71-13-undo.md#the-client). A
  reconnect is the first frame of a new socket. `because` is absent there, and
  also when states were skipped on a socket still open, whose moves are played
  back.
- A finished game's result, final racks and rack adjustments, like the move
  list, wait until playback reaches them, so the last move is seen before the
  result. An abort shows at once, and draws every move with it.
- A `Finished` game with no `winner_seat` is a tie, and its joint winners are
  the seats that played to the end with the highest score (GAME-15).

**The queue is a count, not a store, and it is capped** (owner, 2026-11-15).
Nothing is queued but the number `shown_moves`; the moves are in the latest
state. An update that adds no move, such as a chat message, replaces the state
and is drawn at once. Intermediate states are still skipped; their moves are
played back. When more than the cap of moves is
unshown, `shown_moves` jumps to that many behind the latest, so a slow or
hidden tab never falls further behind than the cap.

The interval and the cap are client product settings, listed with the others in
[4.4.1](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.1-configuration.md).
They start at 600 ms and ten moves, a first guess that Core Client UI's user
testing tunes. Playback ships in Core Client UI, which goes out with Core Game
Lifecycle, so moves are never left unpaced.

## Setting up a game

One panel serves a new game from the new-game button to the start (owner,
2026-08-11, 2026-12-28 and 2026-12-29): a roster whose rows change state, with a
row below it for each way to add a seat. It stays at the top of *Games*, and its
layout does not change when the game is created, until the game starts or another is
opened. A new game that is not in the panel is a row in *Your games*. Choosing one
not yet saved puts it back in the panel; choosing one that exists opens it under its
own row, as any game does, with the same roster, seat rows, terms, *Start Game* and
*Remove Game*.

- **The roster holds real seats only**: the creator's own, bots, and people
  invited. Adding a person's seat is the invitation, whether by name, by email or
  open to anyone, so no row waits to be sent and there is no *Invite* for the
  whole game.
- **Two buttons begin a new game** (owner, 2026-12-29), side by side at the top of
  *Games*: *New Game*, which starts with the creator's own seat, and *Bot
  Showdown!*, which starts with two bots.
- **Each way to add a seat has a row of its own** (owner, 2026-12-29), always
  shown until the start:

  | Row | Its control | Its button |
  | --- | --- | --- |
  | a player | a name | *Invite* |
  | an email address | an address | *Invite* |
  | anyone | none | *Open a seat* |
  | a bot | the engines `GET /engines` lists | *Add* |
  | yourself | none | *Add* |

  Each control keeps what was typed or chosen in it, and a refusal shows on the
  row it answers. Enter in a control presses its own row's button. A row's control
  is cleared once its seat is added. On a phone each row stays on one line, the
  control taking the width its button leaves, and nothing scrolls sideways. What a
  start is refused for shows beside *Start Game*.

  The bots offered are the engines, which are
  [the bots the server runs](71-06b-engine-bots.md#the-bots-the-server-runs)
  while one engine is built and `TILE_LITE_ELITE_BOTS` is unset. The change that
  adds a second engine or sets that list makes this row read the server's bots.
- **The first invitation creates the game.** The client sends one `POST /games`
  with the seats in the order shown and the one being invited. Later seats are
  each a `seat_added`. Refused, nothing is created, and what was typed stays with
  the reason on its row.
- **Before it, the game is in the tab alone, and in the list.** Nothing leaves the
  list while its player stays logged in there (owner, 2026-12-28): opening another
  game, or pressing a new-game button again, leaves this one as a row marked *Not
  saved*, with its seats, edition, time limit and what was typed. There may be
  several, each on its own. *Remove Game* removes the one in the panel. All of them go
  on logging out, however the session ends, and on closing the tab. Nobody was told
  of any. A player logged in on two browsers, or in two tabs, may have different
  ones in each (owner, 2026-12-28); a saved game is in both, once each has read
  its list again. A duplicated tab starts with its own copy of them, separate from
  then on.
- **They survive a reload**, by hand or by the client itself for a new build
  (owner, 2026-12-28), each as it was and in the panel if it was there. The web
  client keeps them in the tab's `sessionStorage` with the account they belong to,
  and takes back only that account's; logging out clears them. One whose first
  invitation or start was unanswered at the reload comes back as one whose answer
  was lost. What a new build cannot read is dropped, and where the browser refuses
  storage they last until the reload.
- **The buttons say what may be done to the game now** (owner, 2026-12-29), and
  creating the game changes neither of the first two:

  | The game | Shown to its creator | Shown to another player |
  | --- | --- | --- |
  | not started, saved or not | *Start Game*, *Remove Game* | *Withdraw*, on a seat they hold; *Accept* and *Decline*, on one they are invited to |
  | in play | *Abort Game* | *Remove Game*, once their seat has left |
  | over, called off included | *Remove Game* | *Remove Game* |

  *Remove Game* before the start takes a game not saved out of the page at once
  and tells the server nothing. A saved one had somebody invited, so the page asks
  first, saying that the game will be called off for everyone invited and that this
  can't be undone, and then sends one `call_off`
  ([*Calling off a game*](71-03-version.md#calling-off-a-game)). *Remove Game* of a
  game that is over, or whose seat has left, is the hide of DEL-5 and asks nothing.
- **A game called off is shown as *Called off***, in the list and on its page,
  where one aborted in play is *Aborted*. The client reads which from the seats: an
  `Aborted` game with no seat `Playing` or `Departed` never started. A player who
  had joined keeps it, marked so, until they remove it (owner, 2026-12-29). An
  invitation nobody had answered is cancelled, so its player's list loses the game
  at once, and an emailed link's page says that the game was called off.
- **Chat appears once the game exists.** While the server's answer to the first
  invitation or to *Start Game* is awaited, *Remove Game*, the seats, the edition
  and the time limit are disabled, as the game may already exist.
- **Where the answer to a `call_off` is lost**, the list is read again and shows
  whether the game went. Refused because the game has started meanwhile, in another
  tab, the page says so and shows the game in play; nothing has ended it.
- **A first invitation whose answer is lost is never sent again by itself**, as
  the game may exist and the person have been told. What was typed stays, the page
  says that the invitation may have been sent, and the games list is read again
  once the server answers, so a game that was created shows there. Sending again
  is the player's choice. Where the server answers that it is busy (503), the page
  says to try again, and the list is read again there too. A server error (500) is
  taken as a lost answer, since it does not say what was saved.
- **The creator may change the edition and the time limit until the start**
  (owner, 2026-12-29). Before the game is saved a change applies as it is chosen.
  Afterwards the choice is sent only by the *Change* button that appears beside a
  control whose value differs from the game's, because everyone invited is told of
  it. While one is unsent, *Start Game* is disabled with that as its reason, so a
  game never starts under terms its creator thinks they have changed. Putting the
  value back takes the button away, and leaving the game drops the unsent choice.
  The value shown after a refusal is the game's. After a busy or lost answer the
  game is read again, so the control shows whether the change was made.
- **Every member sees the edition and the time limit** of a game that has not
  started, as text for all but the creator, and sees each change as it is made.
  Players who have joined stay in, and may withdraw (owner, 2026-12-29). The chat
  carries one entry from the game itself for each change, worded by the client:
  *Edition changed to English (Americas)*, *Time limit changed to 2 days*
  ([*Changing the terms*](71-03-version.md#changing-the-terms)). It is unread to
  everyone but the creator, as a player's message is to everyone but its author.
- **The creator may remove their own seat at any time**, and still invite. A name
  that is the creator's own adds their own seat, a second one where they already
  hold one (GAME-4), and invites nobody.
- **One *Start Game* button throughout**, disabled with its reason until it would be
  accepted: every seat answered, and `MINIMUM_SEATS` of them held (GAME-3). Opening
  another game meanwhile does not stop the start, and the started game is then not
  opened over it.
- **Where nobody was invited, *Start Game* creates and starts the game in one request**,
  a `POST /games` with `start` true, which does both or neither. Where it fails,
  nothing is saved: the new game stays as it was, with the reason, and *Start Game*
  may be pressed again. Where the server is busy or the answer is lost, the list is
  read again, as for a first invitation, because the game may have been started;
  where it is lost, the page says so.
- **A new game whose answer was lost is not marked *Not saved***, but *May have been
  saved*. The list may then show the game as well, and *Remove Game* removes the
  row that the page kept.
- **An invitation refused because the game has started meanwhile** says so on that
  game's board, where it is still the one open. Otherwise the reason is not shown,
  as the game shows that it has started.
- **Each row says its own state**: invited, joined where the seat is held,
  declined or withdrawn. The wire does not say who withdrew a seat, so neither
  does the row.

`start` is an optional field of `CreateGameRequest`, false where it is left out, in
api 3.0, which has not been released. The server applies the start to the new game
before it first saves it, under the start's own rules and refusals, so a refused
one leaves no game, no invitation and no event. A started one is then as after any
start: its bots play when their turn comes. Once asked for, a creation is finished
on the server though the page that asked is reloaded or closed, so its invitations
are sent and its bots play all the same. Without `start` it refuses only a create
with no seat. GAME-3 says when a game is saved, and it is the client that keeps to
it: it creates a game only by inviting somebody or by starting it.

A game once created stays, whatever becomes of its seats: where the only person
invited declines, the creator sees it, and may invite somebody else or remove the
game (owner, 2026-12-28).

A bot's name typed as a person's invites nobody. The client knows it by its
`(bot)` ending, which no player's name may have (ACC-7), so before the game exists
it adds that bot's seat to the panel and sends nothing. The create then asks for
the seat by the name typed, and the server gives it to the bot at once (GAME-9). A
name that is no bot's is refused at that create, and nothing is created.

## Naming the version under test

A tester has to know which build is in front of them, and the image under test is
the one later released, so its test name cannot be built into it (owner,
2026-12-28):

- **`TILE_LITE_ELITE_TEST_VERSION`** is a server setting, read at startup, such as
  `#71 WP B-3`. It names the project as well as the package (owner, 2026-12-29).
  Unset, empty or only spaces means none. Only
  `docker-compose.preview.yml` passes it on, so Rehearsal and Production cannot
  set it.
- **`/health` carries it as `test_version`**, a string that is absent where there
  is none.
- **The top line starts with it, and then names both halves**, on a release build
  as on a development one:
  `#71 WP B-3 · client app 0.12.0+abc1234 · api 3.0 · server app 0.12.0+abc1234 · api 3.0`.
  With none, a release build shows only its own half and a development build shows
  both, as they do now. On a phone the longer line wraps.
- **It is given on the deploy's command line**,
  `TILE_LITE_ELITE_TEST_VERSION="#71 WP B-3" turpin deploy preview SHA`, and never kept
  in Preview's `.env`, where it would name the next build wrongly. A deploy that
  leaves it out shows none.

`test_version` is part of api 3.0, which has not been released, so the version
does not move for it.

## The page behind an invitation link

The link opens the invitation as its own dialog, with no sign-in first (owner,
2026-12-23). It names the inviter, the game and the address the invitation was
sent to, and offers:

| Button | Shown | What it does |
| --- | --- | --- |
| Accept as *name* | signed in | sends the accept |
| Accept, or Accept as another account when signed in | always | shows the standard sign-in dialog, signing out first; signing in or registering there sends the accept |
| Decline | always | sends the decline, which needs no account |
| Decide later | always | closes the dialog and sends nothing; the link still works |

- An invitation left for later is in nobody's games list, because it is
  associated with no account (INV-5). The email is the way back to it.
- Abandoning the sign-in dialog returns to the invitation, unanswered.
- Where an accept's answer is lost, the client sends it again
  ([*The routes*](71-05-wire.md#the-routes)). Where an accept is refused, it
  reads the preview again and shows what that says, which for a visitor who
  already holds the seat is the game.
- A link its visitor has accepted opens the game at once, with no page between,
  unless their seat has since been withdrawn. Signed out, that visitor is told
  that the invitation is no longer available, as anybody is, and is offered
  sign-in (INV-8).
- Once #439 *Player interactions* adds verification, registering accepts when the
  address is verified, and an invitation that verifying associated with the
  visitor offers Accept and Decline as one in the games list does.

## This is delivered in Core Client UI

Raised as **#157**, which carries the reproduction and the two handlers it
lands in. Client-only: no server change, no API version move, no migration. The
staged tile left behind after a game is removed is a symptom of how state
changes are managed today, so the fix is the composition key, delivered in #269
(Core Client UI) rather than as a separate release.[^d57] The fault stays live
until #269 ships. #269 fixes the Remove case with the composition key, and the
Abort case with `live_composition`'s status condition. The two `test.fixme`
cases in `e2e/tests/ui-state.spec.ts`, which [the as-is](#to-move-away-from)
names, are the acceptance tests of #269.

[^d57]: Decision #443 (D57): fixed in Core Client UI (#269), by the
    composition key; the Abort case's status condition is the design
    authority's (2026-12-13).
