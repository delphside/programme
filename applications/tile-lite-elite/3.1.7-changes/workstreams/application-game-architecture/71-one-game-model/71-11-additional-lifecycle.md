# 71 Additional game lifecycle

This file holds three parts of WP C (#270 *Additional Game Lifecycle*): the
countdown on a game that never started, the child-friendly game, and deleting
a set of accounts with their games. The fourth part, notifications, is in
[`71-12-notifications.md`](71-12-notifications.md). It builds on the one
handler ([71-03](71-03-version.md)) and the storage
([71-08](71-08-storage.md)) of WP A, and adds no schema change (D64).

## What WP A leaves ready

- `games.last_activity_at`, which the save sets for each change RET-3 counts
  as activity (`GameEvent::is_activity`).
- `GameMessage::KeepRequested`, the *keep* answer.
- `scheduler_jobs::tiers`, the list a new job is added to.
- `delete_game_unless`, which deletes under the game's write lock and refuses
  a game in play.
- The mature list, which `is_avoided_by_engines` reads and only engines obey.

Missing: anything that asks the question or runs the countdown, a *delete*
answer, a rule of play fixed at a game's creation, and any deletion of more
than one account.

## The countdown on a game that never started

[RET-3](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#retention)
gives a waiting game thirty days from its last activity and asks its creator
part-way what to do with it.

```mermaid
stateDiagram-v2
  [*] --> Quiet: created
  Quiet --> Quiet: activity
  Quiet --> Asked: idle for the asking period,<br/>the job asks
  Asked --> Quiet: activity,<br/>which a keep is
  Asked --> [*]: the creator deletes it
  Asked --> [*]: the countdown ends,<br/>the job deletes it
  Quiet --> Left: started or aborted
  Asked --> Left: started or aborted
  Left --> [*]
```

*Left* means that the game has left `Waiting`, so RET-3 no longer applies.

### What the game stores

The snapshot gains one field:

```rust
/// RET-3's question, once it has been asked.
pub struct KeepQuestion {
    /// The game's `last_activity_at` when it was asked.
    pub for_activity_at: i64,
    pub asked_at: i64,
}
// on GameSession
keep_question: Option<KeepQuestion>,
```

**The question stands** while the game is `Waiting` and `for_activity_at`
equals `games.last_activity_at`. Any activity moves the column, so it closes the
question with nothing to reset, as a new turn does for `reminder_sent_turn`.

**The column is the one copy of that time.** The save writes it from its own
clock, and `GameSession` does not hold it. Whoever asks whether the question
stands therefore reads the column: the job and the creator's *delete* while they
hold the game's write lock, which no save can pass, and the games list in one
query for all its games. The lock's holder first reloads a game that a failed
save left `unsaved`.

**A standing question ends in deletion** at the later of two times: thirty days
after the last activity, and twenty-three days after it was asked. The two are
at most a pass apart unless the job asked late, after the server was down or
because the game was already old when the job first ran. The second time gives such a
creator the full period to answer. It changes RET-3, so
[the owner agrees it first](#rules-the-owner-is-asked-to-agree).

### The job

`run_waiting_countdown` joins the scheduler's slow tier. An hour's tolerance is
ample against a period of days, and it makes no network call. It selects the
`Waiting` games whose `last_activity_at` is at least the asking period ago, which
needs no snapshot loaded, and takes them one at a time:

1. No standing question: it submits
   `SystemMessage::AskWhetherToKeep { for_activity_at }` through the Game
   service, and `apply` stores the question and answers with
   `GameEvent::KeepAsked`.
2. A standing question whose time has come: it deletes the game through the
   Game service.

`apply` refuses to ask of a game that has left `Waiting`. The Game service
refuses, under the lock and before `apply`, where the column no longer equals
`for_activity_at`: somebody acted after the job's select. Nothing is then stored
and nobody is notified.

**`KeepAsked` moves the version.** The unique index on `game_events` over
(`game_id`, `version`) leaves out only `seat_hidden` and `reminder_sent`, so
another event that left the version alone would clash with the row before it.
It is also a change that a client shows. It is not activity. **It has no event on
the wire**, as `PlayerReleased` has none: everybody watching receives the new
version with no reason attached, and only the creator's list entry shows the
question.

The notification that points to the question follows from the event, as every
other does ([71-12](71-12-notifications.md#from-a-change-to-a-notification)).

### The creator's answers

| Answer | Route | What it does |
| --- | --- | --- |
| keep | `POST /games/{game_id}/messages` with `KeepRequested`, as WP A built it | counts as activity, so the question closes |
| delete | `DELETE /games/{game_id}`, new, session required | deletes the game and answers 204 |
| none | — | the countdown carries on |

A deletion leaves no game to hold a version, so *delete* is a route of its own
and not a `GameMessage`. `delete_game_unless` takes its refusal as a condition
in place of today's `refuse_in_play` flag. The condition is read under the
game's write lock, so a game that starts, or that another tab keeps, is not
deleted from under it. A game that is not held, or has no stored row, answers
404 before any deletion, where today's function goes on to the database:

| Under the lock | Answer |
| --- | --- |
| no such game, or already deleted | 404 `GameNotFound` |
| the caller did not create it | 403 `NotGameCreator` |
| it has left `Waiting` | 400 `GameNotWaiting` |
| the question does not stand | 400 `KeepNotAsked`, a new reason |
| otherwise | deleted; watchers get `GameRemoved` |

The job's deletion passes the same condition with the countdown's end in place
of the caller, and the administrator's passes *not in play*.

A creator may send a keep before being asked, as any activity is allowed then.
*Delete* needs a standing question, because RET-3 offers it as an answer to one.
Members of a deleted game who are not watching it are not notified: NOTE-1 has
no such event.

### What the creator sees

`GameSummaryDto` gains `keep_question: Option<KeepQuestionDto>`, holding
`removed_at`, the time the game goes if nothing is done. It is set for the
creator alone, while the question stands. The games list shows those games in a
section of their own beside the invitations
([4.2.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.2.4-persistence.md)),
each with the time left, *Keep* and *Delete*.

## The child-friendly game

A creator may make a game child-friendly when creating it. In that game no
seat, a person's or a bot's, can play a word on the mature list (#690
*Child-friendly games that refuse mature-list words*).

### Where the option lives

`child_friendly: bool` is a rule of the game fixed at creation, and nothing
changes it afterwards. The edition and the time limit may change until the start
(GAME-19, owner, 2026-12-29); whether this option may too is a question for the
owner ([*Rules the owner is asked to agree*](#rules-the-owner-is-asked-to-agree)).

- `CreateGameRequest` gains `child_friendly`, false where a client leaves it
  out.
- The snapshot holds it, and a game stored before it existed reads as false.
- `GameView`, `GameStateDto`, `GameSummaryDto` and the invitation's preview and
  open-seat DTOs carry it, so a player knows before accepting.

### The one word check

**The check is in `rules-shared`'s `validate_move`**, which the server's move,
its preview route and the client's own preview all call. `RulesEngine` gains a
field:

```rust
pub struct RulesEngine<'a, D> {
    pub rules: &'a VariantRules,
    pub dictionary: &'a D,
    pub words: WordPolicy,      // Any, or ChildFriendly
}
```

The field has no default, so code that builds a `RulesEngine` without saying
which policy applies does not compile. Under `ChildFriendly`, the main word and
every cross word the move forms are looked up in the mature list, whole
(WORD-4).

The lookup is on the finished words, and not in the dictionary, because the
cross-word check reads the letters cached for each square. That cache is built
from the edition's dictionary, which every game of the edition shares.

An engine already avoids the list in every game (WORD-2). The server checks its
move like anyone's, so a bot built elsewhere is held to the rule too.

**A refused word gets the message every invalid word gets**,
`MoveError::InvalidWord`, for the reason WORD-5 gives. No new reason or wording
is needed, and the player already knows that the game is child-friendly.

One mature list serves every edition today. When #292 *Per-edition mature lists,
and a generation check for maturelist.txt* gives each edition its own, the
lookup takes the edition's, and this design does not change.

## Deleting a set of accounts with their games

`users delete` refuses an account while any game refers to it (DEL-2), so
cleaning up after a test run takes a loop in a shell script. `users delete
--force` takes several accounts and does it as one operation on the server
(#251 *Deleting a test account takes two ordered commands, and the order is
heading into a shell script*).

**It deletes a game only when everyone the game refers to is in the same
call.** A game belongs to its other players too (DEL-7). If a blocking game
refers to an account outside the set, the call is refused, names the game and
the outsiders, and changes nothing.

- *Refers to* is DEL-2's meaning. The ordinary refusal asks whether a game
  refers to one account; this asks for every account that a game refers to, so
  one function lists them and both use it. It joins the snapshot's (the creator,
  each seat's player whatever its state, each addressee, each chat author) to
  those in the game's rows (invitations and log). The log's actor
  `administrator` is not an account.
- An address that was invited and has no account is not an outsider. Its link
  stops working, as it does whenever a game is deleted.
- A bot the server runs is not an outsider: it plays with everyone, and its
  rating history outlives the game (RET-2). Its account cannot itself be in the
  set (DEL-12).
- A game in play is aborted as the administrator and deleted in the same
  transaction, which is ADM-2's order
  ([*The abort*](#the-abort)).
- Live sessions end with their accounts. DEL-11 protects an account in use from
  a routine deletion, and `--force` is the operator saying that it is not.

### How it runs

`POST /admin/users/force-delete` takes the account IDs. Like every admin route,
it answers only on the container's loopback.

```mermaid
sequenceDiagram
  participant C as Admin CLI
  participant A as Admin routes
  participant G as Game service
  participant D as Database

  C->>A: the account IDs
  A->>A: refuse an unknown account, or a listed bot
  A->>G: delete these accounts and their games
  G->>G: find the games that refer to them
  G->>G: take each game's write lock, in ID order
  G->>G: reload an unsaved game, then refuse<br/>if any game refers to an outsider
  G->>D: begin immediate
  G->>D: look for any other game naming one of the accounts
  G->>D: delete the games, then the accounts
  Note over G,D: another game found, or an account<br/>already gone: roll back
  G->>D: commit
  G->>G: log each abort, retire each game,<br/>close its feed, release the locks
  G->>G: send AccountDeleted to every other game,<br/>for each account
  G-->>C: the counts of accounts and games deleted
```

**Every lock is held until the commit**, so the check is still true when the
deletion happens. It is the one place that holds more than one game's lock.
Taking them in ID order means that two such calls cannot each wait for the
other, and every other path holds one lock at a time. The transaction takes the
database's write lock at its start, as a save does, and takes no game's lock.

**Nothing in memory changes before the commit.** If the transaction fails, the
games are as they were in memory and in the database, and the call answers 503.

**An account may create or join a game after the first search**, because
`--force` allows it a live session. That game is not among those locked, and
deleting the account from under it would leave it unable to save: a seat in play
and a chat message both hold the account's ID as a foreign key. So the
transaction looks once more, by a query over the rows and `snapshot_json` that
needs no lock. If it finds a game, it rolls back and answers 503, and the operator
runs the command again.

No other save can commit until the transaction ends. A save that then adds a
seat's holder or a chat message for a deleted account fails on the foreign key,
and the game reloads. Only an invitation, or a new game whose creator holds no
seat, can still name one. `AccountDeleted` goes to every game afterwards, as in
the ordinary deletion, and releases both.

Two calls that share an account run one after the other. The second finds, in its
transaction, an account that its deletion does not reach. It rolls back and
answers as for any unknown account.

`clean-test-accounts.sh` then makes one call for all the accounts that match its
prefix, in place of its loop, and still refuses production.

#### The abort

An abort changes no rating (GAME-5), and deleting a game in play changes none
either. The game's own log, where GAME-11's record of the abort would go, is
deleted in the same transaction. So the abort writes nothing to the game: after
the commit, the server's log records for each game in play that the
administrator aborted and deleted it. Its players are the accounts being
deleted, so there is nobody to notify.

## The snapshot's next schema version

`keep_question` and `child_friendly` go into `snapshot_json` under the next
`schema_version`, with a converter from the version before
([71-08](71-08-storage.md#so-that-this-is-the-last-deletion)). The converter
sets no question and `child_friendly` to false. Undo (WP E) also needs a new
version. Where both packages ship in one release, one version holds both.

An older server refuses a snapshot whose version it does not know, so a
rollback past this release follows
[4.3.6](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.6-when-a-release-goes-wrong.md#2-roll-back-across-a-migration),
as one past a migration does.

## Settings

Product settings, each a constant with a row in 4.4.1:

| Setting | Proposed value | What it sets |
| --- | --- | --- |
| `WAITING_GAME_RETENTION` | 30 days | how long a waiting game is kept after its last activity |
| `KEEP_QUESTION_AFTER` | 7 days | how long a waiting game is idle before its creator is asked |

The time to answer is the first less the second. RET-3 then names the settings
in place of its numbers, as 4.1.0's introduction says it should once built.

## Rules the owner is asked to agree

Each is a change to
[4.1.0](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md)
and is not built until agreed:

- **RET-3**: a creator asked late has the full answering period, so a game may
  outlast thirty days. Asking and deletion each happen at the job's next pass
  after they fall due, as RET-4 says of RET-1.
- **WORD-6, new**: in a child-friendly game nobody plays a word on the mature
  list. The creator chooses it at creation and it never changes; or, as a
  question, they may change it until the start, as GAME-19 lets them change the
  edition, with an entry in the chat. The refusal is
  the ordinary one. WORD-2, which lets a player play such a word, gains *except
  in a child-friendly game*.
- **DEL-13, new**: an administrator may delete a set of accounts together with
  the games and sessions that hold them, only where every account those games
  refer to is in the set or is a bot the server runs. It is an exception to
  DEL-2 and DEL-11, and each says so.

## Non-functional design

- **Capacity**: the countdown reads one column for each waiting game once an
  hour. RET-3 is what bounds the number of waiting games, which #405
  *Thresholds and limits* relies on.
- **Failure**: a pass that fails part-way leaves the rest for the next, and its
  error count shows in `/admin/scheduler-health`. A forced deletion is one
  transaction.
- **Limits and timeouts**: none new. The settings above are the only periods.
- **Secrets and access**: *delete* is the creator's alone, and the forced
  deletion is on the loopback routes only.
