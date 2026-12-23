# One Game Model: the map change

What #71 changes in the design map, as entries on Tile Lite Elite's
`docs/design-map/model.dsl`. Each entry is tagged `new`, `changed` or
`removed`, and with the work package that makes the change. Format:
[406-map-format.md](../406-architecture-views/406-map-format.md).

*Prototype.* WP A is complete: every component of the game server it changes,
adds or removes is an entry. The test client is not drawn, because it is a
development tool outside the deployed server. WP C is complete for the server.
WP B, WP D and WP C's client half change the client and are not drawn, because the
map does not draw the client's components yet. WP E and WP F have no entries. Proposed artefact paths are
marked as proposed; the work package settles them.

After any edit here, regenerate the drawing from a Tile Lite Elite checkout
whose programme checkout sits beside it at `../programme`:

```bash
../programme/scripts/docs/design-map/design-map.py --change <path to this file> --write
```

The command takes the application from the current directory and reads its
profile (for its document range) from the live programme checkout:
`../programme`, or the path in the environment variable `PROGRAMME_DIR`. It
never reads it from the `programme/` submodule. Once Tile Lite Elite's
submodule pin moves past this change, `programme/scripts/docs/design-map/`
replaces `../programme/scripts/docs/design-map/` in the command.

## The work packages

Each heading titles its package's section of
[71-map-diagrams.md](71-map-diagrams.md).

### WP A, #268 Core Game Lifecycle

`GameSession::apply` (Game model) is the one method that changes a game. A
submit function of the Game service saves and logs the change, and
`events::publish_to_watchers` (Event stream) publishes it to that game's `watch`
channel only, which holds the latest state. Every caller builds a
`GameCommand` and hands it to the Game service's submit functions, which alone
call `apply`:

- the handlers (Game service), which carry the seat messages through the message
  route;
- the Invitations;
- the Scheduler's timeouts and reminders;
- the admin routes (Admin endpoints) for a force-end or an account deletion;
- the account service (Accounts) for a rename.

The engine proxy goes; the in-process bot is a client of the game, hears it is
on turn from the Event stream and submits through the
[in-process glue](71-06-engine.md#the-model) to the Game service, which calls
`apply` for it. The server builds each `GameView`; the `game-wire` crate (Game
wire) converts it to and from the DTOs, which stay in `crates/api`.

### WP C, #270 Additional Game Lifecycle

The Game service hands each saved change to a Notifications component, which
sends it by Web Push to the devices of the players NOTE-1 says to tell
([71-12](71-12-notifications.md)). The Scheduler gains RET-3's countdown, and
the Game service the deletion of a waiting game and of a set of accounts' games
([71-11](71-11-additional-lifecycle.md)).

## The extension

```structurizr
workspace extends model.dsl {
    model {
        // 71-06-engine.md, "The engine is a client" and 71-10-documents-changed.md, "1.2 — the component
        // diagram" ("Engine Proxy goes"), and 71-06b-engine-bots.md, "A bot
        // posts what a person posts": an engine reaches the game as a
        // client does.
        !element tle.server.proxy {
            tags "removed" "wp:268"
        }

        // 71-08-storage.md, "Modules" (app/games.rs): the handlers become
        // thin, so the old description is no longer true.
        !element tle.server.games {
            tags "changed" "wp:268"
            description "Creates and lists games, and submits each action through one sequence that applies, saves, logs and publishes it."
        }
        // 71-03-version.md, "One version, moved in one place", and
        // 71-03-version.md, "The one handler" (the one handler): apply is
        // the only writer, and the game carries the unsaved flag.
        !element tle.server.session {
            tags "changed" "wp:268"
            description "GameSession: one game's authoritative state, and apply, the one method that changes it."
        }
        // 71-08-storage.md, "Modules" (app/events.rs): publish_to_watchers
        // sends the saved change, on the game's own channel (71-06-engine.md,
        // "How the Event stream uses watch").
        !element tle.server.events {
            tags "changed" "wp:268"
            description "Pushes the game's latest state, with its cause, to its players over a watch channel per game."
        }
        // 71-08-storage.md, "Modules" (app/roster.rs): the module goes; seat
        // changes are messages that come through the message route into the
        // Game service.
        !element tle.server.roster {
            tags "removed" "wp:268"
        }
        // 71-08-storage.md, "Modules" (app/invitations.rs): invitation
        // changes become messages; the table write stays.
        !element tle.server.invitations {
            tags "changed" "wp:268"
        }
        // 71-08-storage.md, "Modules" (app/sweeps_game.rs,
        // app/scheduler_jobs.rs): a scheduler job is a caller like any other.
        !element tle.server.scheduler {
            tags "changed" "wp:268"
        }
        // 71-08-storage.md, "Modules" (app/admin.rs): force-end becomes a
        // message.
        !element tle.server.adminApi {
            tags "changed" "wp:268"
        }
        // 71-09-open-questions.md, "Open questions" (a change to user details is a
        // SystemMessage): update_player_details sends one to each of the
        // player's games.
        !element tle.server.auth {
            tags "changed" "wp:268"
        }
        // 71-08-storage.md, "Database": the append-only game log, the
        // snapshot's schema version, foreign keys, and the rating key becoming
        // (player_id, edition) with a bot's rows moving to its account. Its
        // description stays true; ratings.rs is unchanged in substance (71-08-storage.md, "Modules").
        !element tle.server.store {
            tags "changed" "wp:268"
        }

        !element tle.server {
            // 71-06-engine.md, "The engine is a client", and 71-06b-engine-bots.md,
            // "The bots the server runs". Built in `bots.rs`.
            bot = component "In-process bot" "An engine seat as a client of the game: one bot object per seat, over the glue and the in-process link." {
                tags "new" "wp:268"
                properties {
                    "artefact" "crates/server-game/src/app/bots.rs"
                }
            }
            // 71-06-engine.md, "The model" (the four layers): the in-process transport,
            // which joins under the Transport API (71-06b-engine-bots.md,
            // "What changes: who calls it" gives the two calls). The client core is game-wire's (71-05-wire.md, "The interface layer"), so it is not
            // drawn.
            glue = component "In-process glue" "The in-process transport: the bot's two calls without a socket." {
                tags "new" "wp:268"
                properties {
                    "artefact" "crates/server-game/src/app/bots.rs"
                }
            }
            // 71-05-wire.md, "The interface layer".
            wire = component "Game wire" "GameView, GameLink, Bot and take_turn, and GameView's conversion to and from the DTOs." "Rust crate" {
                tags "new" "wp:268"
                properties {
                    "artefact" "crates/game-wire"
                }
            }
            // 71-12-notifications.md, "The model".
            notifications = component "Notifications" "Decides who is told of a change, as NOTE-1's table says, and sends it by Web Push." {
                tags "new" "wp:270"
                properties {
                    "artefact" "crates/server-game/src/app/notifications/ (proposed)"
                }
            }
        }

        push = softwareSystem "Push services" "The browsers' Web Push services." {
            tags "External" "new" "wp:270"
        }

        // Removed: 71-06-engine.md, "The engine is a client".
        !relationships "tle.server.games -> tle.server.proxy" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.proxy -> tle.server.engines" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.proxy -> tle.server.session" {
            tags "removed" "wp:268"
        }

        // The Roster goes (71-08-storage.md, "Modules"), so its two other
        // relationships go with it: the route to it, and its ratings lookup,
        // which the Game service's own relationship to the ratings covers.
        !relationships "tle.server.api -> tle.server.roster" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.roster -> tle.server.ratings" {
            tags "removed" "wp:268"
        }

        // Replaced: 71-08-storage.md, "Modules". The save moves into
        // a submit function of the Game service; what the caller still writes is
        // the table rows.
        !relationships "tle.server.roster -> tle.server.store" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.invitations -> tle.server.store" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.scheduler -> tle.server.store" {
            tags "removed" "wp:268"
        }

        // Replaced: every caller sends the one handler a GameCommand instead
        // of changing the game itself. 71-03-version.md, "One version, moved in
        // one place". A relationship entry cannot set a description (the
        // export fails), so each old line is removed and a new one added.
        !relationships "tle.server.games -> tle.server.session" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.roster -> tle.server.session" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.invitations -> tle.server.session" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.scheduler -> tle.server.session" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.adminApi -> tle.server.session" {
            tags "removed" "wp:268"
        }

        // games -> store: the relationship below is replaced by the one added
        // further down, "saves each applied change and appends it to the game
        // log" (71-08-storage.md, "Modules"; a new game too, 71-03-version.md,
        // "One version, moved in one place").
        !relationships "tle.server.games -> tle.server.store" {
            tags "removed" "wp:268"
        }

        // publish_to_watchers writes the game's state, with its cause, to that game's
        // watch (71-06-engine.md, "How the Event stream uses watch"), so the old label
        // "publishes GameEventDto to" is replaced on these five by the
        // one relationship below.
        !relationships "tle.server.games -> tle.server.events" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.roster -> tle.server.events" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.invitations -> tle.server.events" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.scheduler -> tle.server.events" {
            tags "removed" "wp:268"
        }
        !relationships "tle.server.adminApi -> tle.server.events" {
            tags "removed" "wp:268"
        }

        // The replacements, 71-03-version.md, "One version, moved in one place".
        // Every caller but the Game service itself goes through its submit
        // functions, so each of the others relates to the Game service, which
        // applies, saves and publishes.
        tle.server.games -> tle.server.session "sends each action as a GameMessage to apply" {
            tags "new" "wp:268"
        }
        tle.server.api -> tle.server.games "routes seat requests, as messages, to" {
            tags "new" "wp:268"
        }
        tle.server.invitations -> tle.server.games "submits invitation messages through" {
            tags "new" "wp:268"
        }
        tle.server.scheduler -> tle.server.games "submits due messages through" {
            tags "new" "wp:268"
        }
        tle.server.adminApi -> tle.server.games "submits force-end and account-deletion messages through" {
            tags "new" "wp:268"
        }
        tle.server.games -> tle.server.store "deletes expired sessions, records the database size" {
            tags "new" "wp:268"
        }

        // The replacement for the five above, 71-06-engine.md, "How the
        // Event stream uses watch": only the Game service publishes, so the
        // other four have no relationship to the Event stream.
        tle.server.games -> tle.server.events "publishes the game's state, with its cause, and deletes old games through" {
            tags "new" "wp:268"
        }

        // 71-06-engine.md, "The engine is a client": a bot hears it is on turn
        // from the Event stream, searches holding no lock, and submits to the
        // Game service as the bot's account. The glue joins under the
        // Transport API at two calls, so it skips the rate limiter; the Game
        // service calls apply (see "The in-process glue joins under the
        // Transport API at two calls" in 71-06b-engine-bots.md, "What changes: who calls it").
        tle.server.bot -> tle.server.glue "hears of each change through, and submits its move through" {
            tags "new" "wp:268"
        }
        tle.server.bot -> tle.server.engines "searches with, holding no lock" {
            tags "new" "wp:268"
        }
        tle.server.bot -> tle.server.wire "uses GameView, GameLink, Bot and take_turn from" {
            tags "new" "wp:268"
        }
        tle.server.glue -> tle.server.events "hears of its seat's game's changes through updates_for, which the WebSocket also uses, from" {
            tags "new" "wp:268"
        }
        tle.server.glue -> tle.server.games "submits the bot's GameMessage to, as the bot's account" {
            tags "new" "wp:268"
        }

        // 71-09-open-questions.md, "Open questions" (a change to user details is a
        // SystemMessage).
        tle.server.auth -> tle.server.games "submits UpdateUserDetails, for each game the player is in, through" {
            tags "new" "wp:268"
        }

        // 71-03-version.md, "The one handler" (what a failed save leaves)
        // and 71-08-storage.md, "Database" (game_events).
        tle.server.games -> tle.server.store "saves each applied change and appends it to the game log" {
            tags "new" "wp:268"
        }
        tle.server.games -> tle.server.session "clears its unsaved flag, or replaces it with the stored row" {
            tags "new" "wp:268"
        }
        tle.server.invitations -> tle.server.store "writes invitation rows" {
            tags "new" "wp:268"
        }
        tle.server.scheduler -> tle.server.store "reads player rows" {
            tags "new" "wp:268"
        }

        // 71-05-wire.md, "The interface layer": the conversion moves
        // out of server-game. The server builds each GameView with
        // GameSession::view_for and passes it to game-wire, which never sees
        // GameSession.
        tle.server.games -> tle.server.wire "converts each GameView to a GameStateDto and reads each MoveCandidateDto with" {
            tags "new" "wp:268"
        }
        tle.server.invitations -> tle.server.wire "converts each GameView to a GameStateDto with" {
            tags "new" "wp:268"
        }
        tle.server.adminApi -> tle.server.wire "converts each GameView to a GameStateDto with" {
            tags "new" "wp:268"
        }
        tle.server.events -> tle.server.wire "converts each connection's GameView to a GameStateDto with" {
            tags "new" "wp:268"
        }
        tle.server.wire -> tle.server.rules "converts to and from the domain types of" {
            tags "new" "wp:268"
        }

        // 71-12-notifications.md, "From a change to a notification", "Sending"
        // and "Subscriptions".
        tle.server.games -> tle.server.notifications "hands each saved change to" {
            tags "new" "wp:270"
        }
        tle.server.notifications -> push "sends encrypted messages to" "HTTPS, VAPID" {
            tags "new" "wp:270"
        }
        tle.server.notifications -> tle.server.store "reads and writes subscriptions and preferences" {
            tags "new" "wp:270"
        }
        tle.server.api -> tle.server.notifications "routes subscription and preference requests to" {
            tags "new" "wp:270"
        }
        tle.server.events -> tle.server.notifications "says who is looking at a game to" {
            tags "new" "wp:270"
        }
        // 71-11-additional-lifecycle.md, "The job" and "How it runs".
        tle.server.scheduler -> tle.server.games "deletes unstarted games past their countdown through" {
            tags "new" "wp:270"
        }
        tle.server.adminApi -> tle.server.games "deletes a set of accounts and their games through" {
            tags "new" "wp:270"
        }
    }
}
```
