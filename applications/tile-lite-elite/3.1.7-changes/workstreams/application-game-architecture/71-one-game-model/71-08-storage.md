# 71 Storage

This file holds what the design stores and how: what is worth keeping from
today's storage and what to move away from, the model, the technologies the
storage rests on (SQLite, sqlx and serde), the migration, the database schema
and which modules change. It follows [`71-07-client.md`](71-07-client.md) and is
followed by [`71-09-open-questions.md`](71-09-open-questions.md).

## As-is

Sources: `crates/server-game/src/persistence.rs` and
`crates/server-game/migrations/`.

### Worth keeping

- **One transaction per save.** `save_game` writes the game row, the seats,
  the moves, the messages and the rating step together, so a game and its
  rating never disagree.
- **Rating is settled once.** `save_game` runs `settle_ratings` only on the
  save that first makes a game finished, gated by the previous status and
  `games.stats_settled_at`, so a re-save never re-rates.
- **Columns for what a query needs.** Stats read `game_participants.outcome`,
  `bingo_count` and `score`, the sweeps read `status` and `ended_at`, and the
  games list and the admin routes read `last_activity_by_game`
  (`app/games.rs`, `app/admin.rs`), without loading a snapshot.
- **Migrations are embedded and checked.** `sqlx::migrate!("./migrations")`
  runs at startup and each applied file is checksummed
  (`migrations/README.md`); `applied_schema_version` (`persistence.rs`) puts the
  newest on `/health` for the deploy script.
- **WAL mode.** `connect` sets the write-ahead journal
  ([write-ahead logging](#the-sqlite-technology)), so readers do not wait
  behind a writer.
- **A rating outlives its game.** `delete_game` leaves `rating_history`
  alone.

### To move away from

- **No foreign keys.** No migration declares one, so `delete_game` and
  `delete_player` delete or null every child row by hand, in the right order.
- **An unversioned snapshot.** `snapshot_json` (`PersistedGame`) has no schema
  version. Changes of shape are absorbed by `#[serde(default)]` and
  `deserialize_i64_flexible`, which never retire, and `load_game` panics
  (`expect`) on a blob it cannot read.
- **History stored twice and rewritten.** The moves and messages are inside
  `snapshot_json` and also in `game_moves` and `game_messages`, which
  `save_game` deletes and reinserts in full on every save, as it does the seats.
- **No log of changes.** Nothing records what happened to a game, only its
  latest state.
- **Ratings keyed by `(subject_kind, subject_id)`.** `rating_history.game_id`
  is not null, so a point of a deleted game would name nothing.
- **Names copied into rows.** `game_participants.display_name` and
  `game_messages.display_name` copy a player's name at the time.

## The model

The design stores a game as one `games` row whose `snapshot_json` carries a
*schema version*, with the columns the sweeps need beside it and every change
appended to `game_events`. The relations between tables are declared as
foreign keys, so the database deletes what belongs to a deleted row.
[*Migration*](#migration) says what happens to the data that exists.

- A *schema version* is a small integer in `snapshot_json` naming the shape
  of the blob, which a reader checks before anything else
  ([*So that this is the last deletion*](#so-that-this-is-the-last-deletion)).
- A *variant object* is the reader for one schema version: it reads a whole
  blob of that version and converts it to the current one.
- *Append-only* is the rule for `game_events`: a row is written once and
  removed only with its game.

## SQLite

### The SQLite technology

SQLite is a database that runs inside the application's own process and keeps
everything in one file, rather than a server the application talks to
([sqlite.org](https://www.sqlite.org/about.html)). The server links it in:
sqlx's SQLite driver bundles it through `libsqlite3-sys` 0.40.0 in
`Cargo.lock`. The features this design relies on:

- A *transaction* groups statements so that all take effect or none does. A
  change is durable once the commit returns.
- *Write-ahead logging* (WAL) is a journal mode in which a writer appends to a
  log file and readers carry on reading the last committed state. There is
  still one writer at a time: a second writer waits. The mode is stored in the
  database file.
- A *foreign key* is a column declared to hold the key of a row in another
  table. Its `on delete` action says what happens to the referencing row when
  the referenced one goes: `cascade` deletes it, `set null` empties the
  column. SQLite checks and acts on foreign keys only on a connection where
  `PRAGMA foreign_keys` is on, a per-connection setting that cannot be changed
  inside a transaction.
- `DROP TABLE` on a table that foreign keys point at first deletes its rows as
  if by `DELETE`, so the `on delete` actions fire. This matters to a migration
  that rebuilds tables.
- `ALTER TABLE` cannot add a constraint to an existing column. Adding one
  means building a new table, copying the rows, dropping the old table and
  renaming the new one
  ([SQLite's guidance](https://www.sqlite.org/lang_altertable.html#otheralter)).
- Column types are *affinities*: `integer` and `text` say what a value is
  converted to, not what the column can hold. A timestamp is an `integer` of
  Unix seconds here, so a comparison or a sort is on a number.
- `insert ... on conflict do update` is an upsert: one statement that inserts
  a row or updates the one with the same key.

### How storage uses SQLite

- Every write path is one transaction, as `save_game` is today. The new `save`
  writes the `games` row, the seat rows and, for an `Applied` that carries an
  event, the `game_events` row together, so a game and its log never disagree.
- WAL stays, with the pool of five connections `connect` opens.
- Foreign keys are declared in the table definitions
  ([Database](#database)), and the connection options turn the pragma on
  explicitly rather than relying on a default.
- The migration that adds them rebuilds tables, and a table that foreign keys
  point at must not be dropped while the pragma is on, or its `on delete`
  actions would delete or null the children. No migration before it declares
  a foreign key, so [*Migration*](#migration) renames the old tables aside
  before any new one exists, and nothing ever points at a table it drops.
- `game_events` has the primary key (`game_id`, `seq`), a per-game sequence the
  log owns. `version` is a column beside it, because `Hide` and `ReminderSent`
  log a row without moving the version. A partial unique index on
  (`game_id`, `version`), over the rows whose `kind` is not `seat_hidden` or
  `reminder_sent`, makes the database refuse an event written twice. `kind` is
  a column for that reason.

## sqlx

### The sqlx technology

sqlx is the Rust library the server uses to talk to the database
([docs.rs](https://docs.rs/sqlx/0.9.1/sqlx/)). `Cargo.lock` pins 0.9.1.

- A *pool* (`Pool<Sqlite>`) holds a set of open connections and lends one to
  each query or transaction. `max_connections` caps it, and a request that
  finds none free waits.
- `sqlx::query(sql).bind(value)` runs a statement with parameters (`?1`), so a
  value is never spliced into the SQL text. The queries are checked when they
  run, not when the server is built: sqlx also has macros that check a query
  against a live database at build time, which the server does not use.
- `pool.begin()` starts a transaction, which is rolled back if dropped before
  `commit`.
- A *migrator* applies numbered `.sql` files in order, records each in the
  `_sqlx_migrations` table with a checksum, and refuses to start if an applied
  file has changed. `sqlx::migrate!` embeds the files at build time. Each file
  runs in a transaction, and its `_sqlx_migrations` row is written in that
  transaction. A file whose first line is `-- no-transaction` runs without one.
- `SqliteConnectOptions` sets what each connection is opened with: the journal
  mode, `foreign_keys` and the busy timeout, which is how long a writer waits
  for the lock before failing.

### How storage uses sqlx

`persistence.rs` stays the module for the game's tables, with runtime queries
and `migrate!` as today; `stats.rs` runs its own queries for ratings and
statistics. The migrations directory gains this design's migrations, and its
`README.md` rules (never edit an applied file, add a file to change the
schema) apply to every later one. The rebuild breaks two of the rules, so the
README gains a line for each ([*Migration*](#migration)).

## serde

serde is explained in
[`71-05-wire.md`](71-05-wire.md#the-serde-technology), the first file to rely
on it.

### How storage uses serde

`snapshot_json` is written with `serde_json::to_string` and read with
`from_str`. The schema version is the field a reader looks at first; the reader
for each version is a variant object
([*So that this is the last deletion*](#so-that-this-is-the-last-deletion)). The
wire's tagged enums are in [`71-05-wire.md`](71-05-wire.md).

## Migration

The schema and the shape of `snapshot_json` both change. **Existing games are
deleted rather than migrated**, and
[the schema version](#so-that-this-is-the-last-deletion) makes this the last
time. Users, ratings and rating history are kept: they belong to the player and
not the game, and they are what makes deleting games acceptable at all. The risk
is entirely in what the migration must *not* delete (`players`,
`player_ratings`, `rating_history`, `sessions`). The rating tables are rekeyed
to `(player_id, edition)`. The migration copies every row of the four, and a row
whose player is missing fails its foreign key, with one exception: a `player`
row of `player_ratings` or `rating_history` whose account is gone is left out.
Deleting an account did not remove its ratings before 0.4.11, and DEL-7 says
they go with it. Production holds four such ratings and one such history row
(a copy read on 2026-12-30).

Before the migration runs, the owner checks on production that nobody else is
mid-game:

```bash
./scripts/admin.sh games list --status active
```

It shows every game still in play with its seats and their players. Waiting
games matter less, because nobody is mid-move, but they are visible the same
way.

**Additive changes come first** (design authority, 2026-12-13). A migration
that only adds, such as `game_events` or a new column with a default, lands
ahead of the rebuild: 0008 adds `game_events`. It declares no foreign key, so
that the rebuild's renames stay safe, and the code deletes its rows by hand
until then, as `delete_game` does for every table today. Once applied anywhere
it is never edited (`migrations/README.md`, rule 1). The rebuild, 0009,
rebuilds the table 0008 added with its foreign key. Both ship in 1.0.0, so the
deletion still runs once.

**The rebuild is one file, run inside the transaction sqlx gives it**
(design authority, 2026-12-13), so the file and its `_sqlx_migrations` row
commit together. No migration from 0001 to 0008 declares a foreign key, so
renaming an old table rewrites no reference, and no new table ever points at
one that is dropped. `PRAGMA foreign_keys` stays on, as the connection sets it,
so every copy is checked as it happens. In this order:

1. Drop the named indexes of the tables step 2 renames. They keep their names
   when their tables are renamed and would clash with the new ones.
2. Rename to `*_old`, before any new table exists, every table that
   [Database](#database) changes or that gains a foreign key, except `games`
   (step 3): `players`, `game_participants`, `game_invitations`, `game_moves`,
   `game_messages`, `game_events`, `sessions`, `password_reset_tokens`,
   `player_ratings` and `rating_history`. Once a new table points at `players`,
   a rename would rewrite that reference too. `engine_profiles`,
   `database_size_history` and `_sqlx_migrations` stay as they are, with their
   rows. No migration from 0001 to 0008 creates a trigger or a view, which a
   rename would also rewrite; the file fails if `sqlite_schema` holds one.
3. Empty `games` in place. It gains no foreign key and keeps its columns, so it
   is not renamed, and the new children point at it.
4. Create each new table with its indexes and copy the rows to keep into it,
   parents first ([Database](#database)), so each foreign key is checked as the
   row arrives. `players`, `player_ratings`, `rating_history` and `sessions`
   keep their rows, `players` first. No game is copied, nor any row keyed to a
   game: `game_moves`, `game_messages`, `game_participants` and
   `game_invitations`, the four `delete_game` empties by hand
   (`persistence.rs`), and 0008's `game_events`. Of the rest, only
   `rating_history` holds a game's ID (`sessions.game_id` went in migration
   0003). `rating_history` is copied into the new nullable table with `select …,
   null as game_id, …`, because every game is deleted. The two rating tables leave
   out the rows of deleted players, as above.
   Before the rating tables are copied, one `players` row is inserted for each
   engine that has rating rows (each distinct `subject_id` whose `subject_kind`
   is `engine`), and that engine's rows are copied to the new account's ID;
   without it, every bot row fails its foreign key as it is copied. What that
   row holds, and how a listed bot finds it, are answered in
   [71-09](71-09-open-questions.md#open-questions-about-the-shapes).
   `password_reset_tokens` is rebuilt without its rows: a token is short-lived,
   so a player with one pending requests another.
5. Drop the `*_old` tables. Nothing points at them, so no `on delete` action
   fires.
6. Run the enforced check, so that a violation fails the migration before the
   commit. `PRAGMA foreign_key_check` only reports, and the table-valued
   `pragma_foreign_key_check` lets a constraint refuse a non-zero count:

   ```sql
   create temp table fk_ok(n integer check (n = 0));
   insert into fk_ok select count(*) from pragma_foreign_key_check;
   drop table fk_ok;
   ```

The rebuild breaks the rules of `migrations/README.md`. It is not additive (rule
3) and it drops and renames columns in one file (rule 4), so the README gains a
line for each. An older image cannot roll back across it: it does not boot
against the new schema ([rolling back across a
migration](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.6-when-a-release-goes-wrong.md#2-roll-back-across-a-migration)),
and the games are gone.

This is a **breaking wire change**, so the api major version moves
([deciding whether it moves](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.7-how-testing-and-release-work.md#43-decide-whether-the-api-version-moves)):
an old client cannot read the new shapes. A tab learns of the new build from its
build ID and reloads
([how a client learns there is a new build](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.7-how-testing-and-release-work.md#44-how-a-client-learns-there-is-a-new-build)).

### So that this is the last deletion

`snapshot_json` gains a **schema version**: a small integer naming the shape
of the blob, written by whatever wrote it and read before anything tries to
interpret it.

It is deliberately not the `version` already in there. That one counts state
changes within a game and answers "is this snapshot newer than the one I am
showing". This one identifies the *shape*, changes only when the shape does, and
answers "can this reader understand this blob at all".

Without it, a reader meeting an old blob has no way to know that is what
happened — it deserialises into something plausible and wrong, or fails with
an error about a missing field that says nothing about the real cause. With
it, a future change can branch on the number and convert, so the games survive
the change instead of being thrown away.

Which is the point: this deletion is licensed because nobody else is mid-game
today, and that will not be true forever. Adding the field costs a line now
and is impossible to add retrospectively — an unversioned blob stays
unversioned, and version 1 can only be declared while every row is
being rewritten anyway.

The habit exists in a weaker form already: 4.4 records `#[serde(default)]` on
fields added since, which recovers a single missing field but cannot express
a change of shape, and gives a reader no way to tell an old blob from a new
one with a field omitted.

**A later shape is read by a variant object, one per schema version** (owner,
2026-09-02). Each reads a whole version and converts it to the current one, so a
version retires as a unit: once no blob of it remains, which retention makes
foreseeable, its reader goes. A per-field shim such as
`deserialize_i64_flexible` never retires, because nothing records when the
last old blob has gone.

## Database

| Table | Change |
| --- | --- |
| `games` | no column of its own in the rebuild: `version`, `turn`, `last_scoring_turn` and the creator's hide are fields of `snapshot_json`, which changes shape and gains `schema_version` (#302 *snapshot_json has no schema version, so evolving it needs a shim per field forever*, [*So that this is the last deletion*](#so-that-this-is-the-last-deletion)). `last_activity_at` is added after the rebuild ([*`last_activity_at`*](#last_activity_at)) |
| `game_participants` | drop `display_name`, `kind`, `engine_id` and the built `id` ([*The seat*](71-04-seats.md#the-seat)). The primary key becomes (`game_id`, `seat_id`), where `seat_id` is the seat's `SeatId`; `seat_number` stays as the turn order without its unique constraint, because a swap changes two numbers at once. A seat's state, invitation and hide are in the snapshot. Keep `outcome`, `bingo_count`, `score` — stats read them without loading a snapshot |
| `game_invitations` | `seat_number` becomes `seat_id`, which a swap and the start leave alone; its existing `invited_player_id` is the addressee: the player who may accept, set at send when the address is one an account has verified, or later when a link is accepted or the address is verified; null while the link is still the credential, and after a link's decline, which records no player (see [*Who may accept*](71-04-seats.md#who-may-accept)).[^d72] An index on the invited address over open rows with no addressee serves the pass on verification, added after the rebuild. It stays the record of who was asked and what they said, which DEL-2 reads |
| `player_ratings`, `rating_history` | the key becomes `(player_id, edition)` and `subject_kind` goes, in one migration with the rest of Core.[^d58] An edition is the game's `variant` (`games.variant`, 4.2), so a game is rated in the edition it was played in, bot against bot included. The rating step sums an account's per-seat changes into one update, and a seat's change against another of its own seats cancels, so a bot that holds several seats in one game needs no special case and a game it plays only against itself nets zero (`settle_ratings`, `stats.rs`). A bot's rows move to the ID of its account, and every existing row becomes English (International)'s; other editions start at 1500. `rating_history.game_id` becomes nullable, which the set-null rule below needs |
| `game_events` | new: `game_id`, `seq`, `version`, `kind` (the event's tag), `actor_id`, `payload_json` (the serialised `GameEventDto`, or `{"kind": …}` for `PlayerReleased`, the one event the wire has no DTO for), `created_at`; primary key (`game_id`, `seq`), where `seq` is a per-game sequence the log owns, so `Hide` and `ReminderSent` log a row without moving `version`, and each row still names its version. `actor_id` holds a `players.id`, the literal `administrator` for an administrator's force-end (`AdminForceEnd`; no account, and IDs are UUIDs, so the two cannot collide), the renamed player for a rename (`UpdateUserDetails`), the accepting account for a link's accept (`LinkAccepted`), or null for any other `SystemMessage`, such as `TimeOut` or a link's decline. It has no foreign key; DEL-2 keeps every `actor_id` naming an existing account, because an account a log row names cannot be deleted. Appended once per `Applied` that carries an event, never updated or deleted except with its game (RET-1).[^d61] |
| `players` | gains `stats_private integer not null default 0`: whether the player's stats and rating history are hidden from others (RATE-5); added after the rebuild |
| `push_subscriptions` | new, for Web Push (WP C): `id`, `player_id`, `endpoint text not null unique`, `p256dh text not null`, `auth text not null`, `created_at`. One row per device a player has allowed; a send answered 404 or 410 deletes it. Added after the rebuild |
| `notification_preferences` | new: `player_id`, `event_kind text not null`, `enabled integer not null`; primary key (`player_id`, `event_kind`). A missing row means the event kind's default, so a new kind needs no migration. Added after the rebuild |
| `game_moves`, `game_messages` | drop `display_name` from messages; descriptions become structured. `game_messages` holds players' messages alone: an entry the game adds itself is in the snapshot ([*Changing the terms*](71-03-version.md#changing-the-terms)). `game_moves` is no longer rewritten on every save: it is read from `game_events`, or dropped where nothing needs it as a table |

**Foreign keys arrive with the rebuild (#253).** Every table it changes is
rewritten anyway, so the constraints 4.2 says are missing are declared now,
matching the deletes `persistence.rs` does by hand today, and `PRAGMA
foreign_keys = ON` is set on every connection:

| Reference | On delete |
| --- | --- |
| `game_moves`, `game_messages`, `game_participants`, `game_invitations`, `game_events` → `games` | cascade |
| `sessions`, `password_reset_tokens`, `game_invitations`, `player_ratings`, `rating_history`, `push_subscriptions`, `notification_preferences` → `players` | cascade |
| `game_participants.player_id`, and any other reference from game history to a player except `game_events.actor_id` (which has no foreign key) → `players` | set null — the seat is unclaimed, not deleted |
| `rating_history.game_id` → `games` | set null — the point outlives its game (RET-2, DEL-10) |

The last row is #66's fix: `RatingPointDto.game_id` becomes `Option<String>`, so
a client is told plainly that the game has gone rather than handed an ID that
names nothing.

**`schema_version` is a field of `snapshot_json`** (#302 *snapshot_json has no
schema version, so evolving it needs a shim per field forever*), an integer
whose first value is 1, read before anything else in the blob. A reader matches
on it and has one deserialiser per version it still accepts; a version it does
not know is an error naming the version, not a missing-field error. Why it is
separate from `version` is in
[*So that this is the last deletion*](#so-that-this-is-the-last-deletion).

**State stays in `snapshot_json`, and a column exists only where a query needs
it** ([*Worth keeping*](#worth-keeping)). Every schema change the project needs
ships in 1.0.0 ([D64 in 71-delivery](71-delivery.md)), so what the rebuild
leaves of the [*Database*](#database) table goes in additive migrations on WP
A's branch, after the rebuild and before the 1.0.0 release:

- `games.last_activity_at`, with the code that sets it
  ([*`last_activity_at`*](#last_activity_at));
- `players.stats_private`, `push_subscriptions` and `notification_preferences`,
  with their rows in the on-delete table that follows *Foreign keys arrive
  with the rebuild*, added with no reader yet, for WP C to WP E;
- the invited-address index on `game_invitations`, likewise.

The rebuild builds the rest.

### `last_activity_at`

`games.last_activity_at` is `integer not null default 0`, added with the code
that sets it and backfilled from `created_at`. RET-3's countdown selects the
waiting games whose last activity is older than its limit without loading a
snapshot, which is the test for a column. The one handler sets it for the
changes that
[RET-3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#retention)
counts, and a keep counts only on a `Waiting` game. The save writes it in the
same transaction as the snapshot. The games list's latest-move reading
(`last_activity_by_game`) is a different thing and is unchanged.

## Modules

| Module | What happens to it |
| --- | --- |
| `game_state.rs` | `ParticipantState` → `Seat`; gains `apply` and `view_for`; loses every other mutator. Its private fields are what enforce the single writer |
| `app/games.rs` (1,030 lines) | the action handlers become thin: parse, build a `GameMessage` and submit it through the Game service. `run_engine_turns` and `MAX_ENGINE_TURNS_PER_TRIGGER` go, and so do `suggest_move` and its route, until #585 *Hints, which make a game unrated* builds hints (G7) |
| `app/roster.rs` (391) | goes: seat add/remove/swap, and the creator's force-resign (GAME-6), are `GameMessage`s that come through the message route (`app/messages.rs`) into the Game service |
| `app/invitations.rs` (442) | send/accept/decline become `GameMessage`s; the table write stays, the seat write moves into `apply` |
| `app/events.rs` (105) | gains `publish_to_watchers`, which only publishes (the submit function's save persists and logs it), and `updates_for`, the one redacted subscription, that a socket and the in-process glue both use; the channels and their rules are in [How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch) |
| `app/sweeps_game.rs` (301), `app/scheduler_jobs.rs` (297) | timeouts and reminders go through `apply` rather than writing rows, which is what makes them visible to clients. A scheduler job is a caller like any other |
| `app/sweeps_capacity.rs` (81) | expiring a finished or aborted game deletes it rather than changing it, so it does not call `apply`; it goes through the Event stream ([How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch)) |
| `app/admin.rs` (430) | force-end becomes a `SystemMessage`; `admin_delete_game` goes through the Event stream ([How the Event stream uses watch](71-06-engine.md#how-the-event-stream-uses-watch)) |
| `stats.rs`, `app/ratings.rs` | unchanged in substance; read `Applied.finished` instead of inspecting status transitions, and settle ratings only for `Finish::Played`, which replaces looking for an `admin_force_end` move record |
| `crates/ui/src/app.rs` (5,522) | [the client](71-07-client.md) |
| `crates/engine-core` | gains `Level`, `LevelError`, `check_level` and `EnginePlayer`, the engine's strength and the player a bot holds for one game; `GameEngine` gains `max_level`, `default_level` and `start`, and `EngineRequest` a `stop` flag that bounds an overrun search ([71-06b](71-06b-engine-bots.md)). What changes most is who calls it |

[^d72]: Decision #479 (D72): how an emailed invitation behaves once an address
    identifies one account. It supersedes D59 (#445).

[^d58]: Decision #444 (D58): editions and bots as accounts change the rating key
    once, in Core.

[^d61]: Decision #461 (D61): Core lays down the append-only log and writes it.
