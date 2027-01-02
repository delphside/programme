# 71 Tests: WP E, #272 Undo and Redo

Fitted to [`71-test-approach.md`](71-test-approach.md), which holds the layers
and what each can answer; this file says what WP E uses of them. The design is
in [`71-13-undo.md`](71-13-undo.md), with its proposed rules GAME-16 to GAME-18,
GAME-20, GAME-21 and RATE-6.

## What it proves

The tests prove four things:

- an undo returns the game exactly to what it was before the play;
- a redo returns it exactly to what it was after the play;
- neither applies to a position other than the one its creator saw;
- nothing but the creator's undo, redo, restart or abort moves a paused game,
  and no pause lasts for ever.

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
  the buttons and the chat's entries. The Playwright cases run against the real
  server, as the clock's answer after a restart and the refusal of an undo made
  too late are the server's.
- **Rehearsal**: the upgrade and the rollback, on a copy of production's games.
- **Preview**: the owner judges the wording and the feel.

## The journeys and rules it covers

[U4.7 Pause a game, undo or redo a play](71-journeys-u4-u6.md#u47-pause-a-game-undo-or-redo-a-play),
and these rules:

| Rule | What is tested |
| --- | --- |
| GAME-16, GAME-17, GAME-18, GAME-20, GAME-21, RATE-6 | each in full |
| GAME-1, GAME-2, RET-1, DEL-5 | an aborted game stays over, each way a game finishes, retention after a finish is undone, hides lifted |
| GAME-4, GAME-7, GAME-8, GAME-14 | two seats of one player, tiles returned by a departure, a creator with no seat, hidden tiles staying hidden |
| GAME-12 | the chat's entries about a pause and a reset |
| TIME-1, TIME-3, TIME-4, NOTE-1 | no limit during a pause, the time left or a fresh limit and reminder after the restart, and *their turn* sent by the restart |

## Its acceptance

The game model, by pure function tests:

- [ ] **Claude** — over generated small games, an undo equals the snapshot recorded before the play and a redo the one recorded after, for a placement, a pass, an exchange, a resignation, a force-resignation and a timeout, the two resignations both on turn and out of turn (GAME-16 to GAME-18)
- [ ] **Claude** — any walk of undos and redos, down to the deal and up again, matches the recording at each depth, and `version` rises by exactly one at each step of the walk
- [ ] **Claude** — the edges of a play return exactly: a blank and its letter, a square's premium, a draw that empties the bag or draws nothing, and the bag's order after an exchange or a departure (GAME-17)
- [ ] **Claude** — where one player holds two seats, only the acting seat changes (GAME-4)
- [ ] **Claude** — at every step of a walk, the tiles on the board, in the racks and in the bag make the full set, and each score is the sum of its seat's move records
- [ ] **Claude** — the same play made by hand after its undo draws the same tiles, an exchange included
- [ ] **Claude** — after an undo crosses a placement, the game ends at exactly the scoreless-turn limit, counted from the last scoring turn that stands
- [ ] **Claude** — every kind of play after an undo empties the redo; a chat, a rename, a hide, a reminder and a refused message leave it
- [ ] **Claude** — one undo takes back one play and one redo returns one, a bot's as a person's, in games with no bot, one bot and only bots, a bot's opening included (GAME-16)
- [ ] **Claude** — after an undo and its redo, a second undo with the first one's name is refused and changes nothing, and one with the name now offered is accepted; the same for a redo after a redo and an undo (GAME-16, GAME-18)
- [ ] **Claude** — in a game in play and not paused, an undo and a redo are refused and change nothing; a pause allows them, and a pause after a restart still allows the redo until the next play (GAME-16, GAME-18, GAME-20)
- [ ] **Claude** — a pause changes nothing but the pause, `version` and the chat, and leaves a rated game rated; a pause of a game not started, finished or aborted is refused (GAME-20)
- [ ] **Claude** — the undo of a finished game's last play leaves it paused for `DEFAULT_PAUSE_SECONDS`, and the redo of it ends the pause
- [ ] **Claude** — in a paused game, every kind of play, by a person or a bot, and a timeout are refused and change nothing; a chat, a rename, an abort, an undo and a redo are accepted (GAME-20)
- [ ] **Claude** — a restart changes no rack, board, score or stack; a restart of a game not paused changes nothing, `version` included
- [ ] **Claude** — a paused game restarts by itself at exactly the end set, and not a second before, whether its move time limit is shorter or longer; an undo, a redo and a chat leave the end where it is (GAME-20)
- [ ] **Claude** — a pause that runs out leaves the game exactly as the creator's restart at that moment would, `turn_started_at` included, with nothing undone, with plays undone and after the undo of a finish (GAME-20)
- [ ] **Claude** — undos that are all redone leave the recording made at the first pause, the time the seat on turn had left and a rated game rated: within one pause, and across two or three with the game restarted at an earlier point between them, by the creator or by itself, and nobody playing (GAME-18, GAME-20, RATE-6)
- [ ] **Claude** — each position keeps its own time: an undo gives a whole turn, a pause and a restart at that earlier position keep what is left of it, and a redo and a second undo return to it (GAME-20)
- [ ] **Claude** — a reset gives the seat on turn its whole limit and changes nothing else but its reminder, `unrated`, `version` and the chat, in play and paused; the game is unrated at once and for good, also after every undo is redone; both stacks stay, and no undo takes it back (GAME-21, RATE-6)
- [ ] **Claude** — a reset made before an undo is what the redo brings back, less the time run after it; one made at an earlier point leaves the last position's time as it was (GAME-20, GAME-21)
- [ ] **Claude** — a reset that names a turn that has passed, also where the seat on turn has just timed out, resigned or been force-resigned, which leaves the turn's number as it was, or for a game not in play, is refused and changes nothing; the chat gains one entry for a reset, naming the seat and whether the game became unrated, which is false where it already was (GAME-21)
- [ ] **Claude** — from an earlier point, each kind of play, a timeout and a resignation out of turn included, empties the redo and makes a rated game unrated; with nothing left to redo it leaves the game rated; where that play finishes the game no rating settles and it can be undone (GAME-18, RATE-6)
- [ ] **Claude** — the creator moves the end of a pause later and earlier; the same end again changes nothing, `version` and the chat included; an end that has passed, or one second past `MAX_PAUSE_SECONDS`, is refused, and one exactly at it accepted; moving the end, before an undo and after one, leaves the time the seat on turn will have and the chat's count at the end of the pause as they would have been (GAME-20)
- [ ] **Claude** — the chat gains one entry for each pause and each change of its end, holding the time (GAME-20)
- [ ] **Claude** — a pause ends with one chat entry, by a restart and by running out alike, holding how many plays are left to redo, also from an earlier pause, and whether the next play would make the game unrated: false in an unrated game and where nothing is left to redo; no undo or redo adds an entry of its own, save that the undo of a finish adds the one for the pause it starts; a redo that finishes the game and an abort add none (GAME-18, GAME-20, RATE-6)
- [ ] **Claude** — an abort of a paused game, by its creator or an administrator, leaves no pause (GAME-1, GAME-11)
- [ ] **Claude** — the finish of a rated game, one that moves nobody's rating included, and any abort, of an unrated or a paused game too, empty both stacks, and an undo or a redo is then refused, as it is in a game not started (GAME-16)
- [ ] **Claude** — in an unrated game, the play that finished it is undone and redone against the recording, for each finish: a player going out with its bonus, the scoreless-turn limit, and each kind of departure that leaves one seat; restarted, the game plays on to a different finish and winner (GAME-16, GAME-17)
- [ ] **Claude** — hides made after the finish, a player's and the creator's, are lifted by its undo and return with its redo; a hide made before the finish by a player who had left stays (GAME-17)
- [ ] **Claude** — a hide that a departed player makes between the undo of a finish and its redo stands after the redo (GAME-17)
- [ ] **Claude** — a redo stands though the dictionary no longer holds its word
- [ ] **Claude** — a chat and a rename made between a play and its undo survive both (GAME-17)
- [ ] **Claude** — a departed player's hide is lifted by the undo and returns with the redo (GAME-17)
- [ ] **Claude** — a snapshot of each earlier version reads with no steps and not paused, and still rated unless it was already marked unrated, and undo stops at the first play made after

The server, by scripted test clients except where marked *(crate)*, the server
crate's own tests:

- [ ] **Claude** — anyone but the creator is refused a pause, an undo, a redo, a restart and a reset, and a creator with no seat or a departed one is not
- [ ] **Claude** — of two undos naming one play, one applies and the other is refused; the same for a redo
- [ ] **Claude** — an undo that arrives after the pause has run out and another player has played is refused, changes nothing and leaves the game rated
- [ ] **Claude** — against a bot, the creator pauses and undoes back past several of its replies without it playing, and it plays as soon as a restart leaves it on turn
- [ ] **Claude** — a bot's answer sent after an undo is refused, also when the game has restarted with the bot on turn again, and the bot then plays on the new board; a chat or a rename during its search costs it nothing, and a seat leaving out of turn one more search *(crate)*
- [ ] **Claude** — a pause and a restart with nothing undone, both during a bot's search, leave its answer accepted; an answer that arrives during the pause is refused, and the bot plays after the restart *(crate)*
- [ ] **Claude** — after a restart the seat on turn has the time it had left where nothing was undone, the same after undos that were all redone, and its whole limit at a position an undo returned to, however long the pause, and two pauses in one turn add up the time it has run; a player reminded before a pause is not reminded again in that turn, also after an undo and its redo; a paused game sends no reminder and retires no seat; where a timeout is already due as a pause arrives, the timeout stands and can be undone (GAME-20, TIME-3, TIME-4) *(crate)*
- [ ] **Claude** — after a reset the seat times out a whole limit later and not before, and is reminded again; a turn already out of time as the reset arrives has timed out, and the next player's turn is not reset; a bot's search goes on and its answer is accepted (GAME-21, TIME-4) *(crate)*
- [ ] **Claude** — a game read, a move previewed or a play sent just after a pause runs out finds the game restarted, before any sweep (GAME-20) *(crate)*
- [ ] **Claude** — with no request made, the job restarts a game whose pause has run out, also where it ran out while the server was stopped: its watchers receive the game in play, and a bot on turn plays (GAME-20) *(crate)*
- [ ] **Claude** — a paused game is not under *Your turn* in anyone's list, and is again for the player on turn after the restart
- [ ] **Claude** — a player reminded at a turn that is undone, and reached again by a new play, is reminded again though the turn has the same number (TIME-4) *(crate)*
- [ ] **Claude** — an undo whose save fails answers `503`, publishes nothing, leaves both stacks and the rating as they were, and succeeds when sent again *(crate)*
- [ ] **Claude** — of a pause and the play that finishes a rated game, sent together, the finish landing first has the pause refused and the ratings settled, and the pause landing first has the play refused
- [ ] **Claude** — a game returned to play survives the retention sweep, also when the sweep had already listed it, and its retention runs from its next finish (RET-1) *(crate)*
- [ ] **Claude** — a bot plays on in a finished game returned to play and restarted, also when the undo arrives as its task ends *(crate)*
- [ ] **Claude** — after the server restarts, a paused game is still paused with the same time left, undo, redo and restart work, and a bot whose departure is then undone plays its turn
- [ ] **Claude** — an unrated game's end changes no rating and adds no rating history, the same for a game played on from an earlier point, whose new play was then undone and redone, and for one whose clock was reset, also where plays were then undone and redone, and its statistics count, without an undone bingo; a game never undone still settles its ratings, and so does one whose undos were all redone, in the same pause or a later one
- [ ] **Claude** — undoing the finish of an unrated game takes its result out of every player's statistics, and the next finish counts once, with no rating change
- [ ] **Claude** — no view, event, log row or games list entry holds a rack, the bag or a tile from a step, for the creator, an opponent, a departed player and a bot (GAME-14) *(crate, for the log row)*
- [ ] **Claude** — the offers to undo and redo reach the creator alone; there is none to undo at the deal, and none to redo when nothing is undone (GAME-16, GAME-18)
- [ ] **Claude** — everyone receives `unrated`, and while the game is paused when the pause ends (GAME-20, RATE-6)
- [ ] **Claude** — each pause, undo, redo, restart and reset is one log row naming the creator, or nobody where the game restarted by itself, and the event is a board change where a placement moved and a game change otherwise *(crate)*
- [ ] **Claude** — a pause, an undo and a redo send neither *their turn* nor *another player's move*; a restart sends *their turn* to the player on turn, the creator only where the game restarted by itself; a redo that finishes the game sends *the game ended*; a reset sends no *their turn*; each chat entry about a pause or a reset is sent as a chat message is, never to the creator, and not to a player sent *their turn* or *the game ended* for the same change (with WP C)

The client:

- [ ] **Claude** — pure function table: `shown_moves` after an undo, a redo, an undo during playback, and an undo and a new play received as one state, which plays the new move back
- [ ] **Claude** — pure function table: the sentence for each chat entry about a pause: its end, and a restart with no play, one and several undone, each with and without the next play making the game unrated; and for a reset with and without the game becoming unrated
- [ ] **Claude** — in the browser, the warning shows at a restart with plays left to redo, and not at a pause, an undo or any other restart, only while the game is rated, and its **Cancel** sends nothing; the *unrated* mark appears with the new play and not before; *Play then goes on from here.* shows to the creator alone, while there are plays left to redo; an undo sent after the pause has run out is refused and shows the newer board
- [ ] **Claude** — in the browser, during a pause another player sees each undo and redo as the creator makes it: the board, their rack, the scores, the last move and who is next to play, with the chat unchanged until the restart (GAME-17, GAME-18)
- [ ] **Claude** — in the browser, **Undo** and **Redo** show only to the creator and only when offered, **Pause** only to the creator of a game in play, and are disabled until playback has caught up; the chat's entry and the *unrated* mark show to another player (GAME-18, RATE-6)
- [ ] **Claude** — in the browser, a paused game shows *Paused* in place of the clock and disables playing for everyone, shows **Restart** to the creator alone; **Pause** offers one day and takes another time, the longest it offers accepted from a device whose clock is two minutes fast, which the creator changes during the pause, and another player in another time zone reads each in the chat in their own time; a restart with nothing undone runs the clock on from where it stopped, and one after an undo starts a whole limit
- [ ] **Claude** — in the browser, **Reset the clock** shows only to the creator, warns first only while the game is rated, and its **Cancel** sends nothing; the reset restarts the clock every player sees, and the *unrated* mark shows (GAME-21)
- [ ] **Claude** — in the browser, a finished game shows **Undo** to its creator only if it was unrated, and the undo takes the result off both players' pages and, once restarted, lets them play on
- [ ] **Claude** — each new Playwright case is shown failing once

Deployed:

- [ ] **Claude** — (WSL) on Rehearsal, a game under way before the upgrade plays on, and is undone back to its first play after it; the release before refuses the new snapshot, and restoring its backup works
- [ ] **Claude** — (WSL) on Rehearsal, the size a step adds to a snapshot is measured on a long game against the design's estimate
- [ ] **owner** — on Preview, against a bot and with a second player: pause, undo, redo, restart and reset do what the buttons say, and the warning, *Paused* and the chat's entries are clear
