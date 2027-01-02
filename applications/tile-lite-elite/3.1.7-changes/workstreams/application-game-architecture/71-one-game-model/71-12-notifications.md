# 71 Notifications

This file holds how a player who is not looking is told of an event: the
technology, how a change becomes a notification, how one is sent and what a
player controls. It is part of WP C (#270 *Additional Game Lifecycle*) and
follows [`71-11-additional-lifecycle.md`](71-11-additional-lifecycle.md). What
is sent for which event is
[NOTE-1](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.1.0-rules.md#notifications)'s
table.

## The model

```mermaid
flowchart LR
  subgraph server [Game server]
    game[Game service] -->|the saved change| notes[Notifications]
    notes -->|queue| sender[Sender task]
    sender --> store[(preferences,<br/>subscriptions)]
  end
  sender -->|encrypted, HTTPS| push[Push service<br/>of the browser's maker]
  push --> worker[Service worker<br/>on the device]
  worker --> alert[the device's<br/>notification]
  alert -->|tap| client[Web client,<br/>opened at the game]
  client -->|subscribe, preferences| notes
```

**A notification points to the game and never replaces it.** One that is lost
costs a player some promptness, and the games list still shows the truth. That
is why the rest of the design can be simple: it sends each at most once, keeps
the queue in memory and has no delivery receipts.

## Web Push

### The Web Push technology

Web Push reaches a browser whose page is closed. Four parts take part:

- A *service worker* is a script that the browser keeps for a site and wakes
  when a message arrives, with no page open.
- A *push service* is run by the browser's maker. The browser holds one
  connection to it, and senders post messages to it over HTTPS (RFC 8030).
- A *subscription* is what the browser hands the site for one device: an
  *endpoint*, which is a URL at the push service, and two keys (`p256dh` and
  `auth`) for encrypting to that browser (RFC 8291).
- *VAPID* (RFC 8292) identifies the sender. The server signs a short-lived
  token with a private key, and the browser ties the subscription to the
  matching public key, so nobody else can send to it.

The push service sees who is being told and when, but not the text, which only
the device can decrypt. A message holds up to 3993 bytes of text (RFC 8291).

Two limits come from the devices:

- On iPhone, a site can subscribe only after it has been
  [added to the home screen](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/),
  which needs a web app manifest, and only when the player taps something.
- Safari requires every message to be shown. A site whose worker receives one
  and shows nothing
  [loses its permission](https://developer.apple.com/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers).

The second limit means that the decision not to disturb somebody is the
server's, made before sending. The worker always shows what it is given.

### How the design uses Web Push

The server holds the VAPID private key, encrypts each message and posts it with
a `reqwest` client of its own, which follows no redirect. The `web-push-native` crate (0.6.0 when
this was written) does the encryption and the signing in Rust. The better-known
`web-push` crate brings OpenSSL and a second HTTP client, where the server uses
rustls. The build checks the choice again against the
[RustSec advisories](https://rustsec.org/).

## From a change to a notification

**The Game service hands each saved change to Notifications.** One function
decides who is told of what, once the save has succeeded and while the game's
lock is still held, so it reads the state that the change left. What it returns
is queued after the lock is released, beside `publish_to_watchers`. Every
saved change passes through it, a `ReminderSent` that leaves the version alone
included. A refused message, or a change that could not be saved, notifies
nobody.

```rust
fn notices(before: Option<SeatId>, game: &GameSession, applied: &Applied,
           actor: Option<&PlayerId>) -> Vec<Notice>;
```

`before` is the seat on turn before the change, and none where the game was not
in play or was paused. A `Notice` names a player, an
`EventKind` and the game, and carries the few facts its text needs (who acted,
the score, the seat's deadline). A later reading of the game could be of a
different turn.

A game's creation does not go through a message, so `create` queues an `Invited`
notice for each seat it made with an account as addressee.

| `EventKind` | Raised by | Who is told |
| --- | --- | --- |
| `YourTurn` | any change that leaves a different seat on turn, the start included | the player of the seat now on turn |
| `MoveReminder` | `ReminderSent` | the seat's player |
| `ChatMessage` | `ChatPosted`, `EditionChanged`, `MoveTimeLimitChanged`, and any change of WP E's that [adds an entry to the chat](71-13-undo.md#the-chat) | the game's other members (GAME-15); for an entry about a pause or a turn reset, all but the creator, even when it ends by itself |
| `KeepQuestion` | `KeepAsked` | the creator |
| `Invited` | `SeatAdded` with an account as addressee | the addressee |
| `OtherMove` | a place, pass or exchange | the players holding a *Playing* seat |
| `GameStarted` | `Started` | the participants |
| `GameEnded` | a change that ends the game, by play or an abort | the participants |

Three rules apply to every row:

- **Nobody is told of what they did themselves.** With no actor, as for a
  timeout, nobody is left out.
- **A player gets one notification for one change**: of `GameEnded`, `YourTurn`,
  `GameStarted`, `OtherMove` and `ChatMessage`, in that order, the first that
  applies and that they have on.
- **A bot is never told**, nor a player who has hidden the game.

A player who holds two seats is told when a timeout passes the turn from one to
the other, and not when their own move does.

`YourTurn` follows the seat on turn and not the event. A game that its creator
has [paused](71-13-undo.md#the-pause) (WP E) has no seat on turn, so a pause, an
undo and a redo tell nobody that it is their turn, and the restart tells the
player whose turn it is.
None of them is an `OtherMove`.

NOTE-1's row for an invitation associated while signed out waits for #439
*Player interactions*, which verifies addresses, and so do the two emails about
verifying and changing an address. The code holds the rows from the start, with
nothing raising them. NOTE-1 has no row for an invitation by name, or for losing
a seat while the game plays on: both are
[questions for the owner](#rules-the-owner-is-asked-to-agree).

### NOTE-1 in code

`EventKind` and one exhaustive `match` give each kind its email and
notification values: Always, On, Off or Never. A kind with no value does not
compile, and a unit test reads the table against NOTE-1's text. Rows that only
email are in the enum too, so the test covers the whole table. The module is
`app/notifications/events.rs`, and 4.4.1 gains a row for it.

### A player who is already looking

**A player looking at the game is not sent a notification about it.** Two people
playing at the same moment would otherwise have every move announced on their
phones. A connected WebSocket does not show that anyone is looking, because a
desktop tab stays connected behind other windows all day. So the client says so:

- While its page is visible, a client sends `{"kind": "looking", "version": 41}`
  on the game's WebSocket: when it becomes visible, when it shows a new version,
  and every `LOOKING_INTERVAL`. When the page is hidden it sends `away`, with the
  version it last showed.
- The server remembers, in memory and for each connection, when it last heard
  *looking*. The player counts as looking until `LOOKING_WINDOW` has passed, or
  the connection says *away*. A connection that closes keeps its window, so a
  brief reconnection alerts nobody.

**A notice for a player who is looking is held, not dropped**, with the version
of its change. A frame that reports that version or a later one shows that they
have seen it, and discards the notice. One received before the sender
reaches the notice counts too. If the window passes first, or they go
away without having seen it, it is sent. So a player whose phone lost its signal
just after moving still hears of the reply. A held `YourTurn` is also discarded
once the turn has moved on. Held notices count towards `PUSH_QUEUE`.

These are the first frames that a client sends. The event stream gains a branch
that reads them. It ignores any other frame, and closes a connection that sends
one longer than `CLIENT_FRAME_MAX`. Only the latest frame is kept, so
sending many costs no memory. `MoveReminder` and `KeepQuestion` are sent regardless: each goes once
only, and the cost of missing one is higher. This is a change to NOTE-1, which
[the owner agrees first](#rules-the-owner-is-asked-to-agree).

## Sending

The Game service puts notices on a bounded in-memory queue and never waits. One
task takes them off, and for each it:

1. leaves out what the player's preferences turn off;
2. holds it while the player is looking;
3. reads the player's subscriptions, then encrypts and posts to each.

Up to `PUSH_PARALLEL` posts run at once, whichever notices they belong to, and
one waiting to be retried gives up its place. One slow push service therefore
does not hold up the rest.

It is a task of its own and not a scheduler job, because it responds to a change
and has no cadence. A slow push service delays other notifications and nothing
else. When the queue is full, the notice is dropped and counted.

Each message carries three headers of RFC 8030:

| Header | Value | Why |
| --- | --- | --- |
| `TTL` | the time left on the turn for `YourTurn` and `MoveReminder`, `PUSH_TTL` otherwise | a phone switched on after the turn has passed is not told of it |
| `Urgency` | `high` for `MoveReminder`, `normal` otherwise | a sleeping phone may hold back a normal message to save its battery |
| `Topic` | a keyed hash of the player, game and kind | the push service cannot tell which players share a game; a newer message replaces an undelivered one, so ten chat messages arrive as one |

What the push service answers:

| Answer | What the server does |
| --- | --- |
| 2xx | nothing more |
| 404 or 410 | deletes the subscription: the device has gone |
| 429 or 5xx, or a timeout | tries once more after a short wait, or after `Retry-After` where that is within `PUSH_RETRY_LIMIT`; then gives up |
| any other | logs the host and status, and keeps the subscription: 401 and 403 mean that this server's key is wrong, not that the device has gone |

### What a message says

The text is the server's, as an email's is, because the worker that shows it has
no game state and no copy of the client's code. It holds a title, a line of
text, the path to open and a tag:

```json
{ "title": "Your turn", "body": "Alex scored 48",
  "path": "/?game=…", "tag": "…" }
```

A notification can show on a locked phone, so the line never holds the text of a
chat message, only who wrote one, nor a word that was played, which may be on
the mature list. The tag makes a second notification of the
same kind and game replace the first on the screen.

## Subscriptions

| Route | Who | What it does |
| --- | --- | --- |
| `GET /players/{player_id}/notifications` | the player | the public key, absent where notifications are off, and each kind a player may change, with its current value |
| `POST /players/{player_id}/notifications/{event_kind}` | the player | turns a kind on or off; 400 for one NOTE-1 fixes |
| `POST /players/{player_id}/push-subscriptions` | the player | stores this device's subscription and answers with its ID |
| `DELETE /players/{player_id}/push-subscriptions/{subscription_id}` | the player | forgets it |

They sit under `/players/`, which the `Caddyfile` already passes to the server.
A preference is stored only where it differs from NOTE-1's default, so a later
change to a default reaches everybody who never chose.

**A subscription outlives the session that made it.** A session ends after
`SESSION_IDLE_WINDOW_SECS` unused, and a player who has been away for longer is
the one a notification is for. The cost is that somebody else using the device
meanwhile can see whose turn it is and who wrote. It ends when:

- the player signs out on that device: the client ends it in the browser, asks the
  server to delete it, then signs out. If the server cannot be reached, the
  device is silent all the same, and the row goes when the push service next
  answers 410;
- every session of the account is ended by a password change, a reset or the
  administrator: the same call deletes the account's subscriptions;
- the push service says that it has gone;
- the account is deleted, by the foreign key.

**One device tells one account.** The endpoint is unique, so when another player
subscribes on the same browser, the row moves to them. The client sends its
subscription at each sign-in, so it moves then.

### An endpoint is an address a client supplies

The server posts to a URL that it was given, so an unchecked one would let a
player aim the server at hosts only it can reach. The server accepts an endpoint
only if it is `https`, on the default port, at a host in `PUSH_HOSTS`: the push
services of Chrome, Firefox, Safari and Edge. An entry matches a host that equals
it, or that ends with a dot and the entry, because Edge's hosts vary by region. A
refused host is logged, so a browser missing from the list is found. A
subscription whose keys do not decode is refused too.

An account keeps `PUSH_DEVICES_MAX` subscriptions, and one more replaces the
oldest. A renewal writes the row again with a new `created_at`, so the oldest is
the device not used for longest.

## The client's half

WP C builds it with the server's half, because each is useless without the other
(owner, 2026-12-23).

- **The service worker** is a small JavaScript file served from the site's root.
  It does two things: shows a message that arrives, and opens or focuses the
  game when it is tapped. It caches nothing and does not handle the site's
  requests, so it cannot serve an old build. A message it cannot read still
  shows a notification, *Something happened in one of your games*.
- **A path for a game**, `/?game=…`, which the client does not have today, opens
  that game once the player is signed in. For a game that has gone, or that the
  player may not see, it opens the games list and says that the game is not
  available.
- **The manifest and icons** let the site be added to a home screen. They are
  built here because an iPhone needs them. The first option of #423 *Mobile
  client* then starts from them.
- **Asking**: the browser's permission question can be asked once, and a refusal
  is final. The client therefore first shows its own line, *Get told when it is
  your turn*, once the player has a game in play, and asks the browser only when
  they tap it. On an iPhone browser, that line explains adding the site to the
  home screen.
- **Preferences**: one switch for each kind the player may change, and whether
  this device is subscribed.
- **Renewal**: at each start and each sign-in, a client whose browser holds a
  subscription sends it again. This repairs one that the server has lost or the
  browser has replaced. A browser that holds none is not subscribed unasked,
  even where it still has the permission: the player taps the line.

Rehearsal is behind an access cookie, and a browser fetches a manifest without
cookies unless told to. The manifest's link therefore carries
`crossorigin="use-credentials"`.

## The move reminder leaves email

TIME-4's reminder becomes a `MoveReminder` notification, and
`email::send_move_time_reminder` goes with its message kind. The sweep still
records `ReminderSent` and no longer looks up an address. NOTE-1 already says
this.

**A player with no subscribed device then gets no reminder**, and can lose a
seat to the clock with no warning. The design follows the rule as it stands. It
recommends to the owner that the reminder is emailed where the player has no
device, which keeps the email and adds one branch to the sender.

A reminder is recorded as sent before it is delivered, so one lost with the queue
is not sent again.

## Settings

Deployment settings, in `.env` and 4.4.1:

| Variable | What it sets |
| --- | --- |
| `VAPID_PRIVATE_KEY` | the sender's private key, a secret; the public key is derived from it |
| `VAPID_SUBJECT` | the contact a push service may use, a `mailto:` of the support address |

With neither set, notifications are off, as email is without its key: the client
offers nothing and everything else works. With one set and not the other, the
server refuses to start and names the missing one.

**Each environment has a key of its own.** Rehearsal can hold a copy of
production's database, subscriptions included, and with production's key it would
notify real players. A subscription accepts only the key it was made with.
`seed-rehearsal.sh` also empties the table, so a wrong key is not the only
guard.

Changing a key ends every subscription made with it. Each device subscribes
again when its client next starts and finds that the public key has changed.

Product settings, held in `app/notifications/`, with proposed values:

| Setting | Proposed value | What it sets |
| --- | --- | --- |
| `PUSH_QUEUE` | 1000 | notices waiting to be sent, held ones included |
| `PUSH_PARALLEL` | 8 | sends in progress at once |
| `PUSH_TIMEOUT` | 10 s | one call to a push service |
| `PUSH_RETRY_LIMIT` | 30 s | the longest wait before the one retry |
| `PUSH_TTL` | 1 day | how long a push service keeps an undelivered message, where the turn does not set it |
| `PUSH_DEVICES_MAX` | 10 | subscriptions one account keeps |
| `PUSH_HOSTS` | the four services | the hosts an endpoint may name |
| `LOOKING_INTERVAL` | 20 s | how often a visible client says that it is looking |
| `LOOKING_WINDOW` | 45 s | how long the server believes it |
| `CLIENT_FRAME_MAX` | 1 KB | the longest frame a client may send |

## Rules the owner is asked to agree

- **NOTE-1**: a player is not notified of a change they made or have seen, or
  about a game they have hidden, and gets one notification for one change. A
  move reminder and RET-3's question are sent even to a player who is looking.
- **NOTE-1**, a new row: an invitation by name, to a player with an account.
  Proposed: email *Never*, phone notification *On*.
- **NOTE-1**, a question: whether a player is told that they lost a seat, by
  timing out or a forced resignation, while the game plays on. Recommended: yes,
  *On*, as an `EventKind` of its own.
- **NOTE-1 and GAME-19**, a question: whether a change of edition or time limit
  before the start is notified as a chat message is. Recommended: yes, under the
  chat's own setting, since a player who has joined may want to withdraw.
- **NOTE-1 and TIME-4**, a question: whether a move reminder is emailed to a
  player who has no subscribed device. Recommended: yes, unless they have turned
  the reminder off.

The owner is also told that a device goes on receiving notifications after its
session expires ([*Subscriptions*](#subscriptions)).

A sound and a notice inside the page, which #87 *Tell a player a message has
arrived when they are not looking at the game* lists as cheaper steps, are not
built: NOTE-1 names the phone notification alone, which covers a player at
another tab too.

Quiet hours, which #87 also raises, are left to the phone's own setting for them, which
knows the player's time zone and covers every app.

## Non-functional design

- **Capacity**: at most one encryption and one small HTTPS request for each
  device of each player told. A full queue holds IDs and a line of facts for each
  notice, not games, so it stays well under a megabyte.
- **Failure**: a push service that is down costs its own notifications. A server
  stopped with notices queued loses them.
- **Limits and timeouts**: the product settings above. Subscribing falls under
  the ordinary rate limit for signed-in requests.
- **Secrets and access**: the private key is held as `RESEND_API_KEY` is. The
  endpoint and its keys let their holder reach one device, so they are never
  logged or returned.
