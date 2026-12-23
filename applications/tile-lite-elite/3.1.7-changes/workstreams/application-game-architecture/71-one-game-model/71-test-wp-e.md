# 71 Tests: WP E, #272 Undo and Redo

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP E uses of them. The design is
in [`71-13-undo.md`](71-13-undo.md), with its proposed rules GAME-16 to GAME-18
and RATE-6. A case marked UQ1 to UQ4 changes if the owner answers that question
differently.

## What it proves

The tests prove three things:

- an undo returns the game exactly to what it was before the play;
- a redo returns it exactly to what it was after the play;
- neither applies to a position other than the one its creator saw.

**The oracle is a recording.** The whole snapshot is recorded before and after
every play. An undo must equal the earlier recording and a redo the later one,
save only what
[the swap leaves out](71-13-undo.md#what-the-swap-leaves-out). Comparing undo
then redo with the start passes an undo that does nothing, and comparing a
step's own fields misses a field the step lacks.

## Which layers it uses

- **Pure function tests** on the game model, over generated small games: every
  kind of play, in every order of undo and redo.
- **Scripted test clients**: who may undo, who is told what, races and a
  restart.
- **The server crate's own tests**: what needs the clock moved, a save made to
  fail, a log row read or a bot's refusal seen, none of which a client can do.
- **Pure function tests and Playwright** on the client: playback, the warning,
  the buttons and the notice.
- **Rehearsal**: the upgrade and the rollback, on a copy of production's games.
- **Preview**: the owner judges the wording and the feel.

## The journeys and rules it covers

[U4.7 Undo or redo a play](71-journeys-u4-u6.md#u47-undo-or-redo-a-play), and
these rules:

| Rule | What is tested |
| --- | --- |
| GAME-16, GAME-17, GAME-18, RATE-6 | each in full |
| GAME-4, GAME-7, GAME-8, GAME-14 | two seats of one player, tiles returned by a departure, a creator with no seat, hidden tiles staying hidden |
| TIME-1, TIME-3, TIME-4, NOTE-1 | a fresh limit and a fresh reminder after an undo, and *their turn* sent only where the turn moved |

## Its acceptance

The game model, by pure function tests:

- [ ] **Claude** — over generated small games, an undo equals the snapshot recorded before the play and a redo the one recorded after, for a placement, a pass, an exchange, a resignation, a force-resignation and a timeout, the two resignations both on turn and out of turn (GAME-16 to GAME-18, UQ4)
- [ ] **Claude** — any walk of undos and redos, down to the first person's play and up again, matches the recording at each depth, and `version` rises by exactly one at each step of the walk
- [ ] **Claude** — the edges of a play return exactly: a blank and its letter, a square's premium, a draw that empties the bag or draws nothing, and the bag's order after an exchange or a departure (GAME-17)
- [ ] **Claude** — where one player holds two seats, only the acting seat changes (GAME-4)
- [ ] **Claude** — at every step of a walk, the tiles on the board, in the racks and in the bag make the full set, and each score is the sum of its seat's move records
- [ ] **Claude** — the same play made by hand after its undo draws the same tiles, an exchange included
- [ ] **Claude** — after an undo crosses a placement, the game ends at exactly the scoreless-turn limit, counted from the last scoring turn that stands
- [ ] **Claude** — every kind of play after an undo empties the redo; a chat, a rename, a hide, a reminder and a refused message leave it
- [ ] **Claude** — with one, two and three bots, an undo takes the last person's play and every bot's play since, and a redo returns exactly those (UQ2); a bot's opening is never offered
- [ ] **Claude** — a bot's timeout is undone with the bot's plays, and a bot's force-resignation as the creator's play (UQ2, UQ4)
- [ ] **Claude** — undoing a departure made during a bot's turn puts the bot back on turn (UQ2, UQ4)
- [ ] **Claude** — each ending of a game, an abort included, empties both stacks, and an undo or redo of a game not in play is refused (UQ1)
- [ ] **Claude** — a redo stands though the dictionary no longer holds its word
- [ ] **Claude** — a chat and a rename made between a play and its undo survive both (GAME-17)
- [ ] **Claude** — a departed player's hide is lifted by the undo and returns with the redo (GAME-17, UQ4)
- [ ] **Claude** — a snapshot of the version before reads with no steps and still rated, and undo stops at the first play made after

The server, by scripted test clients except where marked *(crate)*, the server
crate's own tests:

- [ ] **Claude** — anyone but the creator is refused, and a creator with no seat or a departed one is not
- [ ] **Claude** — of two undos naming one play, one applies and the other is refused; the same for a redo
- [ ] **Claude** — an undo overtaken by another player's play is refused, changes nothing and leaves the game rated
- [ ] **Claude** — a bot's answer sent after an undo is refused, also when the turn has come round to it again, and the bot then plays on the new board; a chat or a rename during its search costs it nothing, and a seat leaving out of turn one more search *(crate)*
- [ ] **Claude** — the seat on turn after an undo or a redo has its whole limit, and an undo that arrives when a timeout is already due is refused, the timeout standing (GAME-18, TIME-3) *(crate)*
- [ ] **Claude** — a player reminded at a turn that is undone and reached again is reminded again (TIME-4) *(crate)*
- [ ] **Claude** — an undo whose save fails answers `503`, publishes nothing, leaves both stacks and the rating as they were, and succeeds when sent again *(crate)*
- [ ] **Claude** — undo and redo work after a restart, and a bot whose departure is undone after one plays its turn (UQ4)
- [ ] **Claude** — an unrated game's end changes no rating and adds no rating history, and its statistics count, without an undone bingo; a game never undone still settles its ratings
- [ ] **Claude** — no view, event, log row or games list entry holds a rack, the bag or a tile from a step, for the creator, an opponent, a departed player and a bot (GAME-14) *(crate, for the log row)*
- [ ] **Claude** — the offers to undo and redo reach the creator alone (GAME-16, GAME-18)
- [ ] **Claude** — everyone receives `unrated`, and until the next play the plays taken back (GAME-18, RATE-6, UQ3)
- [ ] **Claude** — each undo and redo is one log row naming the creator, and its event is a board change where a placement moved and a game change otherwise *(crate)*
- [ ] **Claude** — *their turn* is sent after an undo or a redo only where the seat on turn changed, never to the creator, and *another player's move* never (with WP C)

The client:

- [ ] **Claude** — pure function table: `shown_moves` after an undo, a redo, an undo during playback, and an undo and a new play received as one state, which plays the new move back
- [ ] **Claude** — in the browser, the warning shows only while the game is rated, its **Cancel** sends nothing, and an undo confirmed after another play has landed is refused and shows the newer board
- [ ] **Claude** — in the browser, **Undo** and **Redo** show only to the creator and only when offered, and are disabled until playback has caught up; the notice and the *unrated* mark show to another player (UQ3)
- [ ] **Claude** — in the browser, a creator whose redo a timeout discards is told that the timeout is why, until the next play by a person, an undo or the end of the game, a bot's play leaving it in place whether it arrives in the same state or the next; a redo discarded by a play says nothing
- [ ] **Claude** — each new Playwright case is shown failing once

Deployed:

- [ ] **Claude** — (WSL) on Rehearsal, a game under way before the upgrade plays on, and is undone back to its first play after it; the release before refuses the new snapshot, and restoring its backup works
- [ ] **Claude** — (WSL) on Rehearsal, the size a step adds to a snapshot is measured on a long game against the design's estimate
- [ ] **owner** — on Preview, against a bot and with a second player: undo and redo do what the buttons say, and the warning, the notice and the text about a timeout are clear
