# 71 The wire types

This is the second of two files on the wire, and it is read second. The first,
[`71-05-wire.md`](71-05-wire.md), holds the as-is, the model, the technologies
(traits and generic types, serde, WebAssembly, Cargo workspaces and axum), why
the DTOs are invisible and the interface layer, and defines the terms this file
uses: the DTO, the view and the interface layer. This file holds
the types that cross the wire: the seat, the game, structured descriptions, the
message and its answer, invitations and open seats, the rating types, the
envelope and the error body. They live in `api::game`
([*The routes*](71-05-wire.md#the-routes)), except the rating types, which
stay at the root of `api` (`crates/api/src/lib.rs`). It is followed by
[`71-06-engine.md`](71-06-engine.md).

## The seat, on the wire

```rust
pub struct SeatDto {
    pub id: u32,                      // the seat's SeatId
    pub number: u8,
    pub player_id: Option<String>,
    pub state: SeatStateDto,          // mirrors SeatState, tagged
    pub rack: Option<SeatRackDto>,    // present only for Playing
    pub score: Option<i32>,
}

#[serde(tag = "kind", rename_all = "snake_case")]
pub enum SeatRackDto {
    Visible { tiles: RackDto },
    Hidden  { count: u8 },
}

#[serde(tag = "kind", rename_all = "snake_case")]
pub enum SeatStateDto {
    Invited  { invitation: InvitationDto },   // never the invitation's ID
    Claimed,
    Declined { address: Option<String> },     // an emailed seat's, for the creator alone
    Withdrawn,
    Playing,                                  // rack and score are the seat's
    Departed { how: DepartureDto },
}

#[serde(tag = "kind", rename_all = "snake_case")]
pub enum InvitationDto {
    ByName { addressee_id: String },
    Email  { addressee_id: Option<String>, address: Option<String> },
    Open,
}
```

The invited state's field is `invitation`, because the enum is already tagged
by `kind`. What each viewer is shown of it is in
[*What a viewer sees of an invited seat*](71-04-seats.md#what-a-viewer-sees-of-an-invited-seat).

`ParticipantDto` loses `display_name`, `invitation_status`, `invited_email`,
`resigned`, `rating_before`, `rating_after` and `current_rating`. The first four
are now the seat's state; the last three are facts about an event or a
projection, per the design.

## The game, on the wire

```rust
pub struct GameStateDto {
    pub id: String,
    pub version: i64,
    pub turn: i64,                    // new — game state, shown to the player
    pub status: GameStatus,
    // …variant, language, board_layout, current_seat, winner_seat,
    //   final_bonus_*, bag_count, move_time_limit_seconds, turn_started_at,
    //   board, moves, messages unchanged in shape…
    pub seats: Vec<SeatDto>,          // was `participants`
    pub players: Vec<PlayerRefDto>,   // new — the lookup, resolved at build
}

/// Everything about a person that a game refers to but does not own.
pub struct PlayerRefDto {
    pub id: String,
    pub display_name: String,
    pub current_rating: Option<f64>,
}
```

**`players` is what makes the lookup rule renderable.** The game holds IDs; the
client needs names; resolving at DTO-build time is what makes a rename arrive
without anything being copied into game data. It carries every player that
the game mentions (seats, chat authors, event subjects) and this viewer may know
of, so a client never has a dangling ID.

`racks: Vec<RackDto>` disappears from the top level: a rack belongs to a seat,
and hiding one is `SeatRackDto::Hidden`, not an empty rack.

### The chat's entries

```rust
/// One entry of a game's chat, in `GameStateDto.messages`.
pub struct ChatMessageDto {
    pub id: String,
    pub created_at: i64,
    #[serde(flatten)]
    pub content: ChatContentDto,
}

#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ChatContentDto {
    Posted { player_id: String, body: String },   // a player's message
    EditionChanged { variant: String },           // from the game itself, with no author
    MoveTimeLimitChanged { move_time_limit_seconds: u64 },
    #[serde(other)]
    Unknown,                                      // an entry newer than this client: not shown
}
```

An entry from the game names no player, because the game made it, and carries the
value it changed to, because the client words it (GAME-12, GAME-19). The author
moves into the content, so an entry without one cannot be written with a blank
name. `last_message_received_at` counts such an entry for every member but the
game's creator.

## Every score change is a move record

The server decides every score, so the history carries every change to one
(owner, 2026-11-15). Today a placement records its `score_delta`, but the
end-of-game adjustment does not: `finish_game` (`game_state.rs`) takes each
seat's rack value off its score and gives the seat that went out the others'
total, recording only `final_bonus_seat` and `final_bonus_points`. So a seat's
moves do not sum to its score once a game is over.

At the end of a game the server adds one move record per seat whose score the
adjustment changes, with `move_type` `rack_adjustment` and the change as its
`score_delta`. They come from the event of the turn that ends the game: a
placement that goes out, or the pass or exchange that reaches the scoreless
limit, carries them in `ended`
([*Structured descriptions*](#structured-descriptions)). That turn is one
`Applied` and one logged event, so the log holds them. A seat's score is then
always the sum of its records' `score_delta`. These records are not turns, so
the scoreless count
([*Deriving beats accumulating*](71-07-client.md#deriving-beats-accumulating-and-the-scoreless-rule-is-the-case))
skips them, and so does any lookup of the last move, such as the "just played"
cells and the score change beside a seat. Playback steps through them like any
other record, so the final step shows the adjustment.

## Structured descriptions

`MoveRecordDto.description` and the prose in events are replaced:

```rust
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum GameEventDto {
    Placed    { seat: u8, main_word: String, score: i32, ended: Option<GameEnd> },
    Passed    { seat: u8, ended: Option<GameEnd> },
    Exchanged { seat: u8, count: u8, ended: Option<GameEnd> },
    Resigned      { seat: u8 },
    ForceResigned { seat: u8 },
    TimedOut      { seat: u8 },
    // Before the start, a seat is named by its id (SeatId), because a
    // swap or the start renumbers it (71-04-seats.md, The seat).
    Created,
    InvitationAccepted { seat: u32 },
    InvitationDeclined { seat: u32 },
    SeatWithdrawn { seat: u32 },
    SeatAdded     { seat: u32 },
    SeatsSwapped  { a: u32, b: u32 },
    EditionChanged { variant: String },                     // GAME-19
    MoveTimeLimitChanged { move_time_limit_seconds: u64 },  // GAME-19
    KeepRequested,
    SeatHidden    { seat: Option<u32> },  // by id: a withdrawn seat may hide before the start; None: the creator's hide without a seat; a seated creator may also hide with their seat
    ReminderSent  { seat: u8 },
    Started, Aborted,                     // Aborted: a call-off before the start too
    UserDetailsUpdated { player: String },
    ChatPosted    { seat: Option<u32>, player: String },  // by id: chat is allowed in any state (GAME-12)
    #[serde(other)]
    Unknown,                              // an event newer than this client
}

impl GameEventDto {
    /// Which of the three categories this change belongs to. The client reads
    /// it to decide what to redraw; nothing on the server branches on it.
    pub fn category(&self) -> ChangeCategory {
        use GameEventDto::*;
        match self {
            Placed { .. }                          => ChangeCategory::Board,
            ChatPosted { .. }                      => ChangeCategory::Periphery,
            _                                      => ChangeCategory::Game,
        }
    }
}

pub enum ChangeCategory { Board, Game, Periphery }

/// The end a turn caused: going out, or reaching the scoreless limit.
pub struct GameEnd { pub winner: Option<u8>, pub adjustments: Vec<RackAdjustment> }
pub struct RackAdjustment { pub seat: u8, pub score_delta: i32 }
```

**An event a client does not know reads as `Unknown`**, as a `Reason` does, so a
client built before WP C or WP E adds an event still reads the frame and draws
its state. The server never makes or logs one (design authority, 2026-12-23).

**A game's end has no event of its own.** A turn that ends the game says so in
`ended`, a resignation or timeout that leaves one seat playing keeps its own
event, and an administrator's force-end is an `Aborted` event (GAME-11), so a
client reads the end from the state's `status`, not from one event.

**`ForceResigned` does not say who did it**, though only the game's creator may
(GAME-6). The log row's `actor_id` records it
([*Database*](71-08-storage.md#database)).

**Undo and redo are classified by what they undo**, not by being undo —
undoing a placement is a board change, undoing a pass is a game change. That
falls out if the event carries what it reversed, which it must anyway for the
log to be readable.

Seat ids or numbers and player IDs, not sentences: an event that may come
before the start names the seat by its id, and an event of play by its number,
which is fixed once play starts. A client renders an id with the seat's current
number and player; once the start has dropped the seat, the event is shown as
one about a seat that has left. The client renders them, which is
the only way any of it is readable in a language other than the one the server
was written in — and this service already ships Spanish dictionaries.

## The message, and its answer

```rust
/// The body of POST /games/{game_id}/messages: one variant per GameMessage
/// (71-03-version.md, One version, moved in one place), and no sender.
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum GameMessageDto {
    Place { seat: u8, candidate: MoveCandidateDto },
    Pass { seat: u8 },
    Exchange { seat: u8, tiles: Vec<TileDto> },
    Resign { seat: u8 },
    ForceResign { seat: u8 },
    Abort,
    CallOff,
    EditionChanged { variant: String },
    MoveTimeLimitChanged { move_time_limit_seconds: u64 },
    SeatAdded { seat: NewSeatDto },   // own, bot { player_id }, by_name { display_name }, by_email { email }, open
    InvitationAccepted { seat: u32 },
    InvitationDeclined { seat: u32 },
    SeatWithdrawn { seat: u32 },
    KeepRequested,
    Start,
    SeatsSwapped { a: u32, b: u32 },
    ChatPosted { body: String },
    Hide { seat: Option<u32> },
}
```

### The answer to a message

```rust
/// The 200 answer: the state the message produced, for its sender.
pub struct AcceptedDto {
    pub game: GameStateDto,
    pub reason: Option<InfoReason>,   // left out when None
}

/// A reason that informs on a success.
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]   // as Reason is: "GAME_ALREADY_STARTED"
#[non_exhaustive]
pub enum InfoReason {
    GameAlreadyStarted,               // a keep after the start, or a second start, did nothing
    #[serde(other)]
    Unknown,                          // a newer server's; never sent
}
```

**An informing reason is its own enum** (design authority, 2026-12-13). It
informs on a success, so it has no error type, status or blip, while a `Reason`
of the error body is always a 4xx or 5xx. An `InfoReason` variant is stable and
never reused, as a `Reason` is.

## Invitations and open seats

```rust
/// GET /invitations/{invitation_id}/preview: what the link's page shows.
/// `inviter` is the creator's display name.
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum InvitationPreviewDto {
    Open    { inviter: String, game_id: String, variant: String,
              seats_filled: u8, seats_total: u8,
              invited_email: Option<String> },   // an emailed seat's; never logged
    Yours   { game_id: String, seat: u32 },   // signed in as its holder or addressee (INV-8)
    Spent   { inviter: String },        // never who took it
    Aborted { inviter: String },
    Started { inviter: String },        // the game has left Waiting (INV-7)
}

/// One open seat of a waiting game, for GET /open-seats (GAME-10).
pub struct OpenSeatDto {
    pub game_id: String,
    pub seat: u32,                    // the seat's ID
    pub creator: PlayerRefDto,
    pub variant: String,
    pub seats_filled: u8,
    pub seats_total: u8,
    pub created_at: i64,
}
```

```rust
/// The 200 answer to POST /invitations/{invitation_id}/accept.
pub struct LinkAcceptedDto {
    pub game: GameStateDto,
    pub seat: u32,                    // the seat's ID: an account may hold several
}
```

Neither answer to a link has a body, a decline is answered with none, and the
refusals are `ErrorDto` ([*The routes*](71-05-wire.md#the-routes)).

## The rating types

Each edition has its own rating ([D58](71-08-storage.md#database)), so a point
means nothing without its edition. Both types carry it, as `edition: String`,
the game's `variant` as stored in `rating_history.edition`:

- `RatingPointDto` gains `edition`: the edition the point was rated in;
- `RatingPointDto` gains `rating_before`: the player's rating in that edition
  before the game, so a client shows what a finished game changed by reading its
  one point. It is absent only from an older server's answer;
- `PlayerStatsDto` gains `edition`: the edition of its single `rating`, the one
  last rated.

`GET /players/{player_id}/rating-history` returns every edition's points, oldest
first, and a client groups or picks. All three are additive on api 3.0.

## The envelope

```rust
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum ServerMessageDto {
    /// The whole state, redacted for this recipient. Sent on connect, on
    /// reconnect, and after every change.
    State { game: GameStateDto, because: Option<GameEventDto> },
    /// The account's full list of seats: the first message of a subscription
    /// to every seated game, then one whenever the list changes.
    Seats { seats: Vec<SeatRefDto> },
    /// The game no longer exists; nothing more follows for it.
    GameRemoved { game_id: String },
}

pub struct SeatRefDto { pub game_id: String, pub seat: u32 }  // the seat's ID
```

`ExternalLink` maps each `GameUpdate`
([the interface layer](71-05-wire.md#the-interface-layer)) to a
`ServerMessageDto` one to one: `Game` to `State`, `Seats` to `Seats`,
`GameRemoved` to `GameRemoved`. A refused submission is an HTTP error
(`ErrorDto`, next), so the envelope has no variant for it. Issue #10 *Bot
client harness* decides the socket that carries an account's seat list for an
external harness: one per account or a separate route.

**Whole state, never a diff.** A diff needs the client to hold the prior version
and needs the server to know which one it holds; the state is small, and the
client's version comparison, `should_apply_update`
([as-is](71-07-client.md#worth-keeping)), already discards what it has.
`because` is what the log records and what a client shows in the move list —
it is not applied.

## The error body, shared by every endpoint

**The error body is #402's** (owner, 2026-11-16): RFC 9457 Problem Details,
typed by docs/1.10's error scheme, delivered by
[#606](https://github.com/delphside/tile-lite-elite/issues/606) before 1.0.0,
and adopted here. Its fields, its `Reason` enum in `crates/api` and its
headers are in [#402's design](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.7-changes/workstreams/operations/402-server-error-handling/402-design.md), *The model*, *The body* and *Coordination
with #71*. This design calls that body `ErrorDto` and adds only what Core and
the routes refuse:

- **Each `ApplyError` maps to its `Reason`**, which several variants share
  (every `SeatChangeAfterStart` is `GameNotWaiting`). `IllegalMove`'s
  `MoveError` is the body's `detail`.
- **The message route's `authorise` refuses with `NotGameCreator` or
  `NotYourSeat`** ([*The message*](71-03-version.md#the-message)). These
  replace `MoveRefused` for a sender-role refusal only. `MoveRefused` stays
  for an illegal move and for a message the rules cannot hold (`IllegalMove`,
  `RackMismatch`, `BagTooSmall`, `TilesNotInRack` and a `WireError`).
- **`SubmitError::NotSaved` is `ServiceBusy`**: 503, technical, a blip, with
  `Retry-After` ([the interface layer](71-05-wire.md#the-interface-layer)).
- **A deleted game is `GameNotFound`**, 404, and a live socket on it closes
  with 4404.
- **An administrator's delete of an `Active` game is `GameInPlay`**, 400,
  business (design authority, 2026-12-14): it changes nothing, as ADM-2 in
  [4.1.0](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#administration)
  requires.

This supersedes D65 (#465).
