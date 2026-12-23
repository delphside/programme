# 71 Tests: WP C, #270 Additional Game Lifecycle

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP C uses of them. The design is
in [`71-11-additional-lifecycle.md`](71-11-additional-lifecycle.md) and
[`71-12-notifications.md`](71-12-notifications.md).

## What it proves

That what happens with nobody looking happens on its schedule and through the
one handler: RET-3's countdown, and a message reaching a player. That a
child-friendly game holds for every seat, and that a forced deletion takes
nothing belonging to anyone else.

## Which layers it uses

- **Pure function tests** for `notices`, for NOTE-1's table in code, for
  `validate_move` under each word policy, and for the snapshot's converter.
- **Scripted test clients** with the clock passed to the job, so that a job is
  proved to run with no request triggering it.
- **A stub push service**: an HTTP server in the test that records what it is
  sent, decrypts it with a test device's keys, and answers with the status the
  test asks for. The test adds its host to those an endpoint may name.
- **Playwright** against the real server, for the client's half, in full Chromium
  (`channel: 'chromium'`): the default headless shell never shows a notification.
  A push is delivered to the service worker through the DevTools protocol. A test
  browser cannot subscribe with a push service, so the test supplies the
  subscription in place of `pushManager.subscribe()`. Only the owner's phones
  prove the real call.
- **A real phone and a real push service**, on Preview and Rehearsal, for what no
  stub can answer: that the notification appears.

## The journeys and rules it covers

[U4.6 Remind the player on turn](71-journeys-u4-u6.md#u46-remind-the-player-on-turn)
and [U6.3 Remove expired games](71-journeys-u4-u6.md#u63-remove-expired-games):
RET-3, TIME-4, NOTE-1, DEL-4. Also GAME-5, GAME-11, DEL-2, DEL-6 to DEL-12, ADM-1
and ADM-2 for the forced deletion, WORD-2, WORD-4 and WORD-5 for the child-friendly
game, and the rules the two design files ask the owner to agree (RET-3's late
question, WORD-6, DEL-13, and the changes to NOTE-1). A box on one of those
changes if the answer does.

## Its acceptance

A box that says somebody is told nothing first shows, in the same test, a notice
arriving. Each Playwright case is shown to fail once, by breaking the client or
the server's answer.

### RET-3's countdown

- [ ] **Claude** — a waiting game is asked about once its last activity is the asking period old, by the first pass from then on and not by one a second before, by the job alone with no request made
- [ ] **Claude** — the question goes once: a second pass, and a restart between passes, ask nothing more
- [ ] **Claude** — each kind of activity (a seat added, withdrawn, reordered, accepted, declined or claimed, and a keep) closes the question and starts the thirty days again; a chat, a rename, and a hide by the creator of a seat they gave up do neither
- [ ] **Claude** — a game asked about a second time, after a keep and another idle period, notifies its creator again
- [ ] **Claude** — unanswered and asked on time, the game is deleted by the first pass from thirty days after its last activity and not by one a second before, and its invitations with it; its watchers are told `GameRemoved`
- [ ] **Claude** — a game already idle for forty days when the job first runs is asked about and not deleted, and is deleted twenty-three days later; one asked at day 20 is deleted at day 43
- [ ] **Claude** — a keep on day 8, and one on day 29, are each accepted, and the game is asked about again seven days later
- [ ] **Claude** — a game that starts, or is aborted, with its question standing is never deleted by this job, and its list entry shows no question
- [ ] **Claude** — the creator's *delete* on a standing question deletes the game at once; from another player it is refused with `NotGameCreator`, on a started game with `GameNotWaiting`, with no standing question with `KeepNotAsked`, and each refusal changes nothing
- [ ] **Claude** — a keep and a *delete* sent together, and a keep and the job's deletion together, end either with the game kept and the deletion refused, or with the game gone and the keep answered `GameNotFound`; so does a start, or an invitee's accept, against either deletion
- [ ] **Claude** — a keep that lands between the job's select and its question leaves no question stored, no version moved and nobody notified
- [ ] **Claude** — the creator's *delete* takes the invitations and tells watchers `GameRemoved`; with no session it is refused, and on a game already gone, or one the server does not hold, it answers 404
- [ ] **Claude** — the question and its deadline are in the creator's games list and in no other player's; a creator who holds no seat has it too; the deadline shown is when the job deletes the game, asked on time or late
- [ ] **Claude** — asking logs one `keep_asked` row, moves the version by one and leaves `last_activity_at` alone; a watcher receives the new version with no event named
- [ ] **Claude** — DEL-2 to DEL-4: an account that the game named only as an unanswered, declined or withdrawn invitee, or as an author of chat, can be deleted once the countdown has taken the game, and so can its creator's
- [ ] **Claude** — #400 R6: the job is added in `scheduler_jobs::tiers` with no change to `scheduler.rs`

### Notifications

- [ ] **Claude** — the table in code equals NOTE-1's, row by row, email and notification, the rows that wait for #439 included
- [ ] **Claude** — each row of the design's `EventKind` table, from a real change through the Game service, reaches the players this table names and nobody else
- [ ] **Claude** — nobody is told of their own change; a player holding two seats is told when a timeout passes the turn from one to the other, and not when their own move does; a timeout tells the player it retired that the game ended, where it did
- [ ] **Claude** — a player is told once for one change, the first in the design's order that they have on: with *another player's move* on and *a game ends* off, the final move is told as a move
- [ ] **Claude** — a refused message, and a change whose save fails, notify nobody
- [ ] **Claude** — a bot, and a player who has hidden the game, are told nothing
- [ ] **Claude** — each kind that is On by default is sent until turned off, and each that is Off is not sent until turned on; a preference equal to the default leaves no row; changing a kind that NOTE-1 fixes is refused; a choice survives a restart and a new sign-in, and applies on every device of the player
- [ ] **Claude** — every email NOTE-1 says is *Always* sent is still sent, those that wait for #439 aside, and no event it says *Never* emails sends one
- [ ] **Claude** — a chat notification names its author and holds none of the message; a move's holds no word that was played
- [ ] **Claude** — a player whose client says that it is looking at a game is not notified about that game and is about another; one connected and not looking is; one that says *away* is, and one that closes its connection or falls silent is once the window has passed; a change made while they were looking is told unless a frame reports its version or a later one, an *away* included, so one who sees a move, replies and puts the phone down is told nothing; a held `YourTurn` whose turn has moved on is not sent; a move reminder and RET-3's question are sent to one who is looking
- [ ] **Claude** — the stub decrypts the message, the VAPID token names its origin and expires within a day, the TTL is the time left on the turn for `YourTurn` and `MoveReminder` and `PUSH_TTL` for the rest, `MoveReminder` alone is urgent, and the topic is the same for one player, game and kind and different for another player
- [ ] **Claude** — a WebSocket frame longer than `CLIENT_FRAME_MAX` closes the connection, and any other unknown frame is ignored
- [ ] **Claude** — a 404 and a 410 delete the subscription; a 401, 403, 429 and 500 keep it; a 429, a 500 and a timeout are tried once more and no further; a `Retry-After` within `PUSH_RETRY_LIMIT` is waited for, and one beyond it ends the attempt
- [ ] **Claude** — with a push service that never answers, a move, a chat and a turn's expiry each take no longer than with a stub that answers at once, within a tenth of a second, the server stops as quickly, a notice to another push service arrives, and a full queue drops the notice and counts it
- [ ] **Claude** — an endpoint is refused that is not `https`, names a port, names an IP address or a host outside the list, or has a listed host's name inside another (`fcm.googleapis.com.example.org`); a redirect is not followed; keys that do not decode are refused; an endpoint at each of the four services is accepted, one of Edge's regional hosts included
- [ ] **Claude** — a second account subscribing with the same endpoint takes it over, and the first is no longer told there
- [ ] **Claude** — one device more than `PUSH_DEVICES_MAX` replaces the one renewed longest ago; a client that finds the public key changed subscribes again
- [ ] **Claude** — a password change, a reset and an administrator's sign-out remove all the account's subscriptions; an expired session removes none; deleting the account, ordinarily or by force, removes its subscriptions and preferences
- [ ] **Claude** — no player reads, changes or deletes another's subscriptions or preferences, and no answer or log line holds an endpoint or its keys
- [ ] **Claude** — with no VAPID settings the server runs, offers no key and sends nothing; with only one it does not start, and names the other
- [ ] **Claude** — TIME-4: a reminder goes with no request made, once for a turn and again for the player's next, as a notification and not an email; not before the fraction of time left is reached, and never at a limit of exactly `REMINDER_MIN_TIME_LIMIT_SECONDS`, where a limit a second longer has one

### The child-friendly game

- [ ] **Claude** — in a child-friendly game a mature-list word is refused as the main word and as a cross word, for a person and for a bot's move submitted as a client's; in an ordinary game it is accepted; the same with a blank in it, in every edition, and where the main word is allowed and only a cross word is not
- [ ] **Claude** — a refusal leaves the board, rack, bag, turn and version alone, and the player can then play an allowed word
- [ ] **Claude** — the server's own engine, given a rack whose only words are on the mature list, exchanges or passes; a word the denylist removed is refused in both kinds of game
- [ ] **Claude** — the refusal is the one a word outside the dictionary gets, from the move, the server's preview and the client's preview alike
- [ ] **Claude** — a longer word that contains a mature-list word is accepted (WORD-4)
- [ ] **Claude** — the option is in the game's state, its list entry, its invitation's preview and its open seats, and no message changes it
- [ ] **Claude** — a request that leaves the option out makes an ordinary game

### The forced deletion

- [ ] **Claude** — two accounts that played each other, with games waiting, in play and over, are deleted with every game, and with their live sessions; no rating changes, the server's log names each game in play as aborted and deleted, and each game's watchers get `GameRemoved`
- [ ] **Claude** — with one participant outside the set the call is refused, names the game and the outsider, and leaves every game, account and session as it was; the same where the outsider is only the creator without a seat, invited, declined, withdrawn, timed out, resigned, named in an aborted game's cancelled invitation, or an author of chat, or is a bot no longer on the server's list
- [ ] **Claude** — a game against a bot the server runs is deleted and the bot's rating history stays; a listed bot in the set is refused; the bot's current rating does not move
- [ ] **Claude** — an unknown account in the set refuses the whole call, in different words from an outsider's; names and IDs mixed reach the same accounts; an account with no games, the same account given twice, and an address invited with no account are each no obstacle; an empty set is refused
- [ ] **Claude** — a transaction made to fail leaves every game as it was, in memory and in the database, and answers 503
- [ ] **Claude** — ADM-1: the route is refused from off the container's loopback
- [ ] **Claude** — an account in the set that joins, or is invited to, another game during the call: the call includes that game, or answers 503 and changes nothing (forced by holding the call after its first search); a seat claim, a chat and an invitation saved just after the commit leave no game that names the account or cannot be saved
- [ ] **Claude** — two forced deletions of the same accounts at once: one succeeds, and the other answers that the accounts are unknown and changes nothing, also where the sets only partly overlap
- [ ] **Claude** — `users delete` without `--force` refuses as before: an account with games, naming them (DEL-6), one signed in (DEL-11) and a listed bot (DEL-12); `clean-test-accounts.sh` still refuses production

### The client's half

- [ ] **Claude** — the games list shows a game whose question stands in its own section, with the time left; *Keep* and *Delete* each do what they say, and a refusal shows its message
- [ ] **Claude** — creating a game offers the child-friendly option, off at first, and an invited player sees it before accepting
- [ ] **Claude** — the line about notifications shows only to a player with a game in play, on a device not subscribed, and the browser is asked only when it is tapped; a refusal is not asked again, and with no key on the server nothing is offered
- [ ] **Claude** — a push shows a notification, and tapping it opens that game, in the open page where there is one, and after signing in where the player is signed out
- [ ] **Claude** — the switches show each kind's value and change it
- [ ] **Claude** — the real client sends `looking` with the version it shows when its page becomes visible, on each new version and every `LOOKING_INTERVAL`, and `away` when the page is hidden, after which it sends no more `looking` until it is visible again
- [ ] **Claude** — signing out ends the subscription in the browser and removes that device's row alone; where the server's delete fails, the browser's subscription has ended all the same
- [ ] **Claude** — at each start and each sign-in, a client whose browser holds a subscription sends it, and one the server has lost is stored again; a browser that holds none is not subscribed without a tap
- [ ] **Claude** — a push whose content the worker cannot read still shows a notification
- [ ] **Claude** — a notification, or a `/?game=…` path, for a game that has gone or that the player may not see opens the games list with a message
- [ ] **Claude** — in an iPhone browser, the line explains adding the site to the home screen; the manifest and its icons load from behind an access cookie
- [ ] **Claude** — a new build still reaches a client that has the service worker

### The snapshot

- [ ] **Claude** — a snapshot of each earlier `schema_version` loads with no question and `child_friendly` false, and is written back in the new one; a standing question and a child-friendly game survive a save and a restart

## Its functional user tests, on Preview

- [ ] **owner** — on an Android phone, turn notifications on from the line the client shows, close the browser, and be told when it is your turn; tapping it opens that game
- [ ] **owner** — turn chat notifications off, and be told of a turn and not of a chat message
- [ ] **owner** — play somebody with the game open in front of you, and get no notifications for it
- [ ] **owner** — create a child-friendly game, and have a mature-list word refused as any invalid word is
- [ ] **owner** — on two games that Claude has aged, answer *Keep*, which removes the question and leaves the game, and *Delete*, which removes the game from every list
- [ ] **Claude** — (WSL) `clean-test-accounts.sh` removes an account that holds a game, accounts and games counted before and after (#251)

## Its technical tests, on Rehearsal

- [ ] **Claude** — (WSL) the countdown over a copy of production's data asks about exactly the games that a query lists beforehand, and deletes none on its first pass; Claude ages a game there first if the query lists none
- [ ] **Claude** — (WSL) on a copy of production's data, every game stored before the upgrade loads after it, with the same count, state, racks and version
- [ ] **Claude** — (WSL) `push_subscriptions` is empty after `seed-rehearsal.sh`, and Rehearsal's public key is not production's
- [ ] **owner** — on an iPhone with the site added to the home screen, be told on Rehearsal that it is your turn

## Its post-deployment checks

- [ ] **Claude** — (WSL) `/admin/scheduler-health` shows `run_waiting_countdown` completing with no errors; #400 R6: with no change to `scheduler.rs`; RET-3: a month on, no waiting game is older than its countdown allows (#68)
- [ ] **owner** — #690: create a child-friendly game on production, and have a mature-list word refused
- [ ] **Claude** — (WSL) #251: the next clean-up of test accounts on Preview needs one command
- [ ] **owner** — #87: your phone tells you that it is your turn in a real game
- [ ] **Claude** — (WSL) a week on, the log shows at least one accepted send and no push service refusing this server's key, and any endpoint refused for its host is looked at
