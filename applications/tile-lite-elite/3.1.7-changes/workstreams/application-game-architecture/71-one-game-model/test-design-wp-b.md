# Test design specification: WP B, the core client UI

Project: `delphside/tile-lite-elite#269` *#71 WP B: Core Client UI* ·
type of change: functional · route: Production Release · release: 1.0.0

The layers, and the acceptance boxes this answers, are in
[`71-test-wp-b.md`](71-test-wp-b.md). The conditions were derived from the
rules without reading the client.

## 1. Rules

| ID | Rule |
| --- | --- |
| R1 | The cache has one writer. The same game's state applies only at a higher version (71-07 *How updates are centralised*) |
| R2 | Every pane matches the selection, including no selection (71-07 *The model*; #152) |
| R3 | A composition is live only while its game is selected and `Active` (71-07; D57, #157) |
| R4 | A staged word ends when a tile lands in its cells or a tile it uses leaves the rack, and survives anything else (71-07; #88) |
| R5 | Composing does not need the turn; Play is offered only to the seat on turn (71-07) |
| R6 | A staged word made illegal stays and is marked (71-07) |
| R7 | Staged, just played and previously played tiles look different. *Just played* is the last turn shown; a `rack_adjustment` is not a turn (71-07, 71-05b) |
| R8 | Every move is shown in order, each held for the interval, 600 ms (71-07 *Every move is shown*) |
| R9 | At most 10 moves are unshown; beyond that, playback jumps to 10 behind (71-07) |
| R10 | Selecting, reconnecting or receiving fewer moves shows everything at once; the viewer's own move is drawn at once (71-07) |
| R11 | While playback is behind, the viewer cannot stage (71-07) |
| R12 | A drawn score is the sum of `score_delta` up to the moves shown (71-07, 71-05b) |
| R13 | GAME-4: a player may hold two seats; both racks show and the page says which seat is on turn |
| R14 | GAME-14: each playing seat's tile count is public; only its holder sees the tiles |
| R15 | GAME-9: a seat is invited as it is added, each independently; a spent seat stays spent and is replaced by a new one (71-02 *WP B*) |
| R16 | GAME-3, GAME-9: a start needs no pending seat and at least two left; spent seats then drop |
| R17 | INV-2, INV-3: a link opens its invitation with nobody asked to sign in, naming its inviter and the address invited. Accepting takes an account, the one signed in or another; declining takes none and names nobody; leaving it sends nothing. It is answered once |
| R18 | INV-6: only the creator sees an invited address; others see an invited seat |
| R19 | INV-7, INV-8: a used link shows its inviter and that it is unavailable, never the address or who answered it; for the account that accepted it, signed in, it opens the game |
| R20 | GAME-10: every signed-in player sees open seats; the first to accept takes one |
| R21 | GAME-12: members chat in any state; the creator is shown even without a seat. An entry the game itself added names no author, and is unread to all but the creator (71-07) |
| R22 | ACC-9: a rename reaches every game the player is in |
| R23 | A refused message changes nothing; a client waits for each answer before sending again (71-03, U4.1) |
| R24 | GAME-1: an abort ends a game in play at once and freezes its seats |
| R25 | #313: the topbar shows the mark, a 96 px PNG |
| R26 | After `game_removed` or close 4404 or 4403 the client stops; after 4500 or 1001 it reconnects (4.4.3 *WebSocket*) |
| R27 | #88: the rack can be rearranged out of turn, and the order holds |
| R28 | The client words each move itself, from its record (71-05b *Structured descriptions*) |
| R29 | DEL-5: a player who has left a game may hide it before it ends |
| R30 | A finished game shows its player what it did to their rating, once its last move is drawn, and nothing where it changed none (design authority, 2026-12-23) |
| R31 | The client says when the server is away, busy or failing, and asks again by itself only where 4.4.3 *What the web client does when the server is away, busy or failing* says |
| R32 | A new game's panel lists real seats only. Adding a person's seat invites them, and the first invitation creates the game; before it nothing is sent, and the new game stays in its creator's list, as it was, through a reload of the page, until they remove it, log out or close the tab (71-07 *Setting up a game*) |
| R33 | The panel keeps its place and layout through the first invitation, until the start or another game is opened (71-07) |
| R34 | GAME-3: two occupied seats to start and any number before; a create with no seat is refused, and a game once created stays, whatever becomes of its seats, and its creator still finds it after closing the page and coming back (71-07) |
| R35 | A game nobody was invited to, such as one against bots, is created and started by one press of Start, in one request that does both or neither (71-07) |
| R36 | Where the server was given the name of a version under test, the top line starts with it and names the client's and the server's versions; where it was not, nothing changes (71-07 *Naming the version under test*) |
| R37 | GAME-19: until the start the creator, and nobody else, may change the edition and the time limit, within creation's limits. Joined players stay. The chat says what each was changed to, and everybody in the game sees the terms (71-07, 71-03 *Changing the terms*) |
| R38 | A change to a saved game is sent only by its *Change* button, and the start waits while one is unsent (71-07) |
| R39 | GAME-1, DEL-5: before the start the creator calls the game off, in one change that freezes the seats, cancels the invitations and takes it off their list. It never ends a game that has started, and an abort never ends one that has not (71-03 *Calling off a game*) |
| R40 | A saved game is removed only after a question; one not saved, over, or already left goes unasked (71-07) |
| R41 | A game that ended before its start is shown as *Called off*, and one aborted in play as *Aborted*, to every player who still has it listed (71-07) |
| R42 | Each way to add a seat has its own row, which keeps what is in it and shows its own refusal (71-07) |
| R43 | GAME-11: an administrator may end a game before the start or in play; before it, the creator keeps the game listed (71-03) |
| R44 | RET-3: a change of terms is activity (71-03) |
| R45 | *New Game* and *Bot Showdown!* are the only buttons that begin a game (71-07) |

## 2. Conditions, grouped into dimensions

**D1 *game status*** (complete): **D1.1** Waiting · **D1.2** Active · **D1.3** Finished · **D1.4** Aborted

**D2 *selection*** (complete): **D2.1** none · **D2.2** this game · **D2.3** another game · **D2.4** selected, not loaded

**D3 *what arrives*** (not complete): **D3.1** chat or rename · **D3.2** pass · **D3.3** placement elsewhere · **D3.4** placement adjacent · **D3.5** placement in a staged cell · **D3.6** a staged tile leaves the rack · **D3.7** the game ends

**D4 *version against the one held*** (complete): **D4.1** higher by one · **D4.2** higher by several · **D4.3** equal · **D4.4** lower

**D5 *new moves in a state*** (complete): **D5.1** none · **D5.2** one · **D5.3** 2 to 10 · **D5.4** over 10 · **D5.5** fewer than shown

**D6 *viewer's seats*** (complete): **D6.1** none, as creator · **D6.2** one · **D6.3** two

**D7 *turn*** (complete): **D7.1** the viewer's · **D7.2** another's

**D8 *seat state*** (complete): **D8.1** invited by name · **D8.2** by email · **D8.3** open · **D8.4** claimed · **D8.5** declined or withdrawn · **D8.6** playing · **D8.7** departed

**D9 *link preview*** (complete): **D9.1** open · **D9.2** yours · **D9.3** spent · **D9.4** aborted · **D9.5** started · **D9.6** unknown (404)

**D10 *answer to a message*** (not complete): **D10.1** accepted · **D10.2** refused, 4xx · **D10.3** not saved, 503 · **D10.4** lost

**D11 *socket*** (complete): **D11.1** open · **D11.2** dropped then reopened · **D11.3** closed for good

**D12 *new game's stage*** (complete): **D12.1** nobody invited · **D12.2** the first invitation sent, not answered by the server · **D12.3** created

**D13 *seats before the first invitation*** (not complete): **D13.1** the creator's own · **D13.2** none · **D13.3** own and bots · **D13.4** bots only

**D14 *version under test*** (complete): **D14.1** set · **D14.2** unset · **D14.3** empty or only spaces

**D15 *the page's build*** (complete): **D15.1** release · **D15.2** development

**D16 *what the creator does to the terms*** (complete): **D16.1** chooses, not sent · **D16.2** sends · **D16.3** puts back · **D16.4** leaves with one unsent

**D17 *new value of a term*** (complete): **D17.1** another allowed one · **D17.2** the game's own · **D17.3** at a bound · **D17.4** outside a bound, or unknown

**D18 *who sends a call-off or a change*** (complete): **D18.1** the creator, seated · **D18.2** the creator, no seat · **D18.3** a joined player · **D18.4** an invitee · **D18.5** a stranger

**D19 *how a game ended early*** (complete): **D19.1** called off · **D19.2** force-ended before the start · **D19.3** aborted in play

**D20 *kind of chat entry*** (complete): **D20.1** a player's · **D20.2** edition changed · **D20.3** time limit changed · **D20.4** stored with no kind · **D20.5** unknown

## 3. Outcomes

| ID | Outcome |
| --- | --- |
| O1 | The staged tiles are on the board in the staged style |
| O2 | No staged tile is on the board, and the rack shows those tiles again |
| O3 | Board, rack, scores and seats all show the selected game |
| O4 | Board and rack are empty and no game is selected |
| O5 | The staged word is marked as not legal |
| O6 | Play is offered, or not, as stated |
| O7 | New moves appear in order, never two within one interval, and the scores and *just played* mark move with them |
| O8 | All moves are drawn at once |
| O9 | A click on an empty cell, then a rack tile, stages nothing |
| O10 | The stub records exactly the stated message and no other |
| O11 | The refusal's sentence is shown and the game is unchanged |
| O12 | The page names the seat on turn |
| O13 | The seat line shows the stated text and no address or name the viewer may not see |
| O14 | The link's page names the inviter and says the invitation is no longer available, offers no answer and shows no address |
| O15 | The invitation opens before any login form, naming its inviter and the address invited, with its answers offered, and nothing has been sent |
| O16 | The mark is visible beside the name, with at least two pixels of picture to each one shown |
| O17 | The client opens no further socket for that game |
| O18 | The rating before and after the game shows, with the difference |
| O19 | The page says that the server is away or busy, and asks again until it answers |
| O20 | The panel is the one it was, in the same place, with the seats in the same order |
| O21 | The edition and the time limit can be changed, or not, as stated |
| O22 | No game is created and nobody is invited |
| O23 | The page says that the invitation may have been sent, and never that nobody was invited |
| O24 | The top line is the test version, then the client's app and api versions, then the server's, all of it within the page |
| O25 | The top line is a release build's own versions only, or a development build's and the server's |
| O26 | The page says that the game may have started, and never that it did not |
| O27 | The new game is in the list, marked as not saved, with its seats, terms and typed text as they were |
| O28 | The chat shows the entry in words with the new value, and no author |
| O29 | The game is shown as *Called off*, or as *Aborted*, as stated |
| O30 | A question is asked, and nothing is sent until it is answered yes |
| O31 | The text typed in the other rows is as it was |

## 4. Matrix

### Composition (rows: what arrives, D3) by status (D1)

| | *D1.2 Active* | *D1.3 / D1.4 over* | *D1.1 Waiting* |
| --- | --- | --- | --- |
| *D3.1 chat, rename* | stays: S4, U3 | already ended: U3 | n/a, no rack |
| *D3.2 pass* | stays: S4 | n/a | n/a |
| *D3.3 elsewhere* | stays: S4 | n/a | n/a |
| *D3.4 adjacent* | stays, marked: S5 | n/a | n/a |
| *D3.5 in its cell* | ends: S5 | n/a | n/a |
| *D3.6 tile leaves rack* | ends: U3 | n/a | n/a |
| *D3.7 game ends* | n/a | ends: S1, S9 | n/a |

### Playback: new moves (D5) by how they arrive

| | *open socket* | *select or reconnect* | *viewer's own answer* |
| --- | --- | --- | --- |
| *D5.1 none* | unchanged: U4 | all: U4 | unchanged: U4 |
| *D5.2 one* | shown: S4 | all: U4 | at once: S4, U4 |
| *D5.3 2 to 10* | stepped: S8 | all: S7 | own at once, rest stepped: U4 |
| *D5.4 over 10* | jump, then stepped: U4 | all: U4 | U4 |
| *D5.5 fewer* | all: U4 | all: U4 | n/a until undo (WP E) |

### Link page: preview (D9) by session

| | *signed out* | *signed in* |
| --- | --- | --- |
| *open* | S13, S28, S51 | S13, S28, S44, S51 |
| *yours* | n/a | S50; S12 and S49 on signing in from the page |
| *spent* | S12, U8 | S12, U8 |
| *aborted, started* | U8, S43 | U8 |
| *unknown* | S46 | as signed out |

## 5. Scenarios

Sn is a browser scenario; Un is a table of cases in a unit test, listed in
[section 9](#9-test-names).

| ID | Scenario | Conditions | Outcomes |
| --- | --- | --- | --- |
| S1 | Stage a word, abort the game. The word is gone and the played tiles remain. | D1.2, D1.4, D3.7 | O2, O3 |
| S2 | From there, Remove the game. Nothing is left on board or rack. | D2.1, D1.4 | O4 |
| S3 | Stage in game A and post a chat whose answer is held. Select B: only B shows. Release A's answer: B still shows. Return to A: the word is back | D2.2, D2.3 | O1, O3 |
| S4 | Three seats, not the viewer's turn. Rearrange the rack and stage a word; Play is not offered. A chat, a pass and a play elsewhere arrive; word and order hold. Now on turn, play it. The word is drawn once as *just played*, though the socket repeats the same version | D3.1 to D3.3, D4.3, D7, D10.1 | O1, O6, O10 |
| S5 | Stage a word while waiting. An adjacent play makes it illegal: it stays, marked. The next play takes one of its cells: every tile returns to the rack in the player's order | D3.4, D3.5 | O5, then O2 |
| S6 | Play with the answer held, then click and press Enter again: one message is sent. The answer is a refusal: its sentence shows and the word stays. Change the word and play it: accepted | D10.2, D10.1 | O10, O11 |
| S7 | The socket drops and reopens three moves later: all three show at once. A late frame with a lower version changes nothing | D4.2, D4.4, D11.2, D5.3 | O8, O3 |
| S8 | Open a game with history: all shown at once. One frame brings three moves: they appear one by one with their scores and mark, and staging does nothing until the last is drawn. Then staging works | D5.3, D11.1 | O8, O7, O9, O1 |
| S9 | With a word staged, one frame brings two moves, the second ending the game, and two rack adjustments. The word ends. The moves then the adjustments step through to the final scores, with the mark still on the last placement. The rating change then shows, for this game and not another | D1.3, D3.7, D5.3 | O2, O7, O18 |
| S10 | The viewer holds seats 0 and 2, a bot seat 1. Both racks show, and seat 1 shows a count only. The page says seat 0 is on turn. Play for seat 0; the bot replies; the page says seat 2 | D6.3, D7 | O12, O13, O10 |
| S11 | The creator adds a named seat and an email seat; each is invited by one message. The named player declines, and Start is not offered. The creator adds an open seat; both pending seats are accepted; Start is offered and works. The spent seat is gone | D8.1 to D8.5, D1.1 | O10, O13, O6 |
| S12 | Follow a used link signed out: it is no longer available. Log in from the page as the account that accepted it: the game opens, with nothing more to press. Follow it again as another account: it is no longer available. Nothing is sent | D9.3, D9.2 | O14, O10, O3 |
| S13 | Follow a link signed out: the invitation shows. Accept asks for an account, and logging in or registering there accepts as it and opens the game, with nothing sent before. Follow it signed in: Accept as that player opens the game. Decide later and the cross, signed out and in, send nothing, and the link opens again. With somebody first to it, the accept or decline is refused and the page says that the invitation is no longer available. Refused with the link still open, the page gives the server's words | D9.1, D10.1, D10.2 | O10, O11, O15, O3 |
| S14 | The open-seats list shows two games. Take the first: refused, and it leaves the list. Take the second: seated, and it leaves the list | D8.3, D10.2 | O11, O10 |
| S15 | A finished game whose creator holds no seat still names the creator. The viewer posts a chat and it appears. The creator is renamed: seat list and chat show the new name | D1.3, D6.1, D3.1 | O3, O10 |
| S16 | The mark shows in the topbar beside the name | none | O16 |
| S17 | The watched game is deleted. The client stops, and the game leaves the list | D11.3 | O17 |
| S18 | Three moves arrive while the viewer's own play is held. Their own move is drawn at once and held as long as any other | D5.3, D10.1 | O7 |
| S19 | Play a word with the answer held, and stage the next one. The answer comes: the next word stays | D10.1, D4.1 | O1 |
| S20 | Stage a word and pass: it stays. Choose tiles and exchange them: the choice ends | D3.2, D10.1 | O1, O2 |
| S21 | A staged word ends, and the rack is given the same letters again. The word does not come back | D3.6 | O2 |
| S22 | Play a word, with the list refused as busy. The word is drawn and no error shows | D10.1 | O10 |
| S23 | A selected game is asked for again and the server is busy. The game stays open, and the player is told | D11.1 | O3, O11 |
| S24 | Two seats: ask to resign the one not next to play. A move arrives and changes the seat shown. The dialog and the message still name the first | D6.3, D7.2 | O10, O12 |
| S25 | With a word staged, Enter on Cancel closes the Resign dialog and Enter on Pass passes. The word is not played | D7.1 | O10 |
| S26 | Alice leaves a play unanswered, a form and a chat half written, and logs out. Bob signs in: none of it is there, and nothing waits | D2.1 | O3 |
| S27 | Sign in while the open seats cannot be read. The latest game opens, and the player is told | D2.4 | O3, O11 |
| S28 | Decline a link, signed out and signed in. The first try fails, the second is taken, and neither says who declined | D9.1, D10.3, D10.1 | O10, O15 |
| S29 | Take an open seat from the list, and sign out before the answer. The answer comes and opens nothing | D2.1, D8.3 | O3 |
| S30 | Decline an invitation with its game open. The game closes with no error | D8.1, D10.1 | O4 |
| S31 | A player who has left a game still being played removes it from their list, and is asked no question | D8.7 | O10 |
| S32 | A waiting game with one seat held and one declined. Start is not offered, and the page says a game needs two seats | D1.1, D8.5 | O6 |
| S33 | With a word staged, Enter on a letter for a blank chooses it, and Enter on the player's other rack shows that rack. The word is not played | D6.3, D7.1 | O1, O10 |
| S34 | Play a word, open another game, and the play is refused. The refusal is not shown there, and the word still waits in its own game | D2.3, D10.2 | O1, O3 |
| S35 | Press Start, open another game, and the start is refused. The refusal is not shown there | D1.1, D2.3, D10.2 | O3 |
| S36 | Send chat, type more and open another game; the chat is refused as busy. Both parts wait in the first game's box, and the other game keeps its own | D2.3, D10.3 | O3 |
| S37 | Ask for a password reset link while the server is busy: the form says so and promises nothing. Ask again, and it says that the link is on its way | D2.1, D10.3, D10.1 | O11 |
| S38 | The game ends with the Resign dialog open. The dialog goes | D3.7 | O3 |
| S39 | Reload with the stored session's check held, and sign in as somebody else. The answer comes, and they stay signed in. Again, signing out first: nobody is signed in | D2.1 | O3 |
| S40 | Reload with the server away, then busy. The form says the session is still being checked, and the player is signed in once the server answers | D2.1 | O19 |
| S41 | Follow a link with the server away, then busy. The page says it is busy, and shows the invitation once the server answers | D9.1 | O19 |
| S42 | Follow a link with the server busy, and close it. The page stops asking | D9.1 | O10 |
| S43 | Follow a link to a game that was aborted, and to one that has started. The page says why, and Close closes it | D9.4, D9.5 | O11 |
| S44 | Follow a link signed in, and accept as another account: the player is signed out and the login form shows. Go back to the invitation, choose Accept again and sign in as somebody else: it is accepted as them | D9.1, D10.1 | O10, O15 |
| S45 | Follow a link with a stored session the server cannot check yet. The page says so and offers no answer until it knows who is signed in | D9.1 | O19 |
| S46 | Follow a link that names no invitation. The page says so and offers no answer | D9.6 | O11 |
| S47 | Follow a link while the server is slow to say that it is up. The link is read once | D9.1 | O15 |
| S48 | Follow a link signed in, and choose another account after somebody else has accepted. The login form says that the invitation is no longer available | D9.3 | O14 |
| S49 | Follow a link to a game that has started, and log in from the page as the account that accepted it: the game opens, with nothing more to press | D9.5, D9.2 | O3 |
| S50 | Follow a used link already signed in as the account that accepted it, whose latest game is another: the link's game opens, with nothing to press and nothing sent | D9.2, D2.3 | O3, O10 |
| S51 | Accept a link, signed in and again by signing in from the page. The server is busy: the invitation stays, saying so, with Accept offered. Accept again: the game opens. Again signed in, with the accept taken and its answer lost | D9.1, D10.3, D10.1 | O3, O10 |
| S52 | Accept a link that the same account has already accepted, in a game that has started since. The accept is refused, and the game opens with no error | D10.2, D9.2 | O3, O10 |
| S53 | *New Game* and *Bot Showdown!* are the only buttons that begin a game. Choose *New Game*: the panel shows the creator's own seat only, and nothing is sent. Add a bot, move it first, and change the edition and the time limit. Invite a player by name: one create is sent, with the three seats in that order and those terms. The panel stays. Invite by email and offer an open seat: each is one more message. Swap two seats, and remove the creator's own: each is one message, and the panel stays | D12.1, D12.3, D13.1, D13.3, D8.1 to D8.3, D8.5 | O10, O20, O21 |
| S54 | *Bot Showdown!* shows two bots and sends nothing. Remove one: Start is not offered, and the page says a game needs two seats. Add it again and press Start: one create that starts is sent and no other message, and play begins. Again, opening another game while the answer is held: the other game stays, and the new one is in the list once, and no longer marked as not saved | D13.4, D12.1, D7.2, D2.3 | O6, O10, O3 |
| S55 | Remove the creator's own seat and invite one player: the game is created with that one seat. The player accepts: Start is not offered, and the page says a game needs two seats. Invite another, who accepts: Start works, and the creator watches | D13.2, D12.3, D8.4, D6.1 | O10, O6 |
| S56 | The first invitation names nobody known: its sentence shows on its row, the name stays, and the edition can still be changed. Correct the name: the game is created | D12.2, D10.2, D10.1 | O11, O22, O21, O10 |
| S57 | Before any invitation, *Remove Game*: the new game goes from the panel and the list, and nothing is sent. Again, log out and in as the same player; and again, close the page and open it: no such game is in the list. *Start Game* and *Remove Game* are there before the invitation and after it, and *Abort Game* is not | D12.1, D12.3 | O22, O3 |
| S58 | Send the first invitation with its answer held, and press again: one create is sent, and *Remove Game*, the seats, the edition and the time limit cannot be used. Open another game, and the answer comes: the other game stays, and the new one is in the list once, and no longer marked as not saved | D12.2, D2.3, D10.1 | O10, O21, O3 |
| S59 | One invited player declines, and the creator removes the seat of another. The two rows say declined and withdrawn, and a held seat says that it has joined. Start waits for neither. Again, with one player invited, who declines: the game stays, in the list and in the panel, and another can be invited; close the page and open it, and the game is still in the list | D8.5, D12.3 | O13, O6 |
| S60 | The creator types their own name as the first person: their own seat is added, and nothing is sent. Again with their own seat there, and the name typed in another case: it is a second one. Invite a player: one create is sent, with one seat by the creator's claim and one by their name | D12.1, D13.1, D13.2, D12.3 | O22, then O10 |
| S61 | The first invitation is taken and its answer lost. What was typed stays, nothing is sent again, and the list, read again, shows the new game; the row kept in the page says the same, and not that it is not saved. Again, with the server busy (503): the page says so, the list shows no game, and pressing again creates it | D12.2, D10.4, D10.3, D10.1 | O23, O10, O22 |
| S62 | Press Start on a game of bots, and the server is busy (503): the page says so, and the new game stays with its seats and Start offered. Log out and in: it is in the list no more, and the server was given no game. Again, busy, then press Start again: one more create that starts, and play begins. Again, the answer is lost: the page says that the game may have started, nothing is sent again, and the list, read again, shows it; the row kept in the page says the same, and not that it is not saved | D13.4, D12.1, D10.3, D10.4, D10.1 | O22, O10, O6, O26 |
| S63 | *New Game*, and *Open a seat*: one create with an open seat. Again, by email: one create with that address. Again, with a bot's name typed as a person's: the bot's seat is added and nothing is sent; Start then sends one create that starts, with the creator's seat and the bot's | D12.1, D13.1, D13.3, D8.2 to D8.4 | O10, O13, O6, O22 |
| S64 | `/health` carries `#71 WP B-3`, and server versions that are not the client's: the top line shows all of them in order. This is in `client-version.spec.ts`, whose two cases without it take `test_version` out of the answer, so that they hold on a named Preview too | D14.1, D15.1, D15.2, D14.2 | O24, O25 |
| S65 | Set up two new games that differ in seats, edition, time limit and what is typed, and open a saved game: both are in the list, each marked *Not saved*, and stay through a refresh of the list and a lost connection. Choose each: it is as it was left. Invite a player from one: that one is created, and the other is still there. Again, a first invitation that is refused after another game was opened: the new game is still in the list, and choosing it shows the reason | D12.1, D12.2, D13.1, D13.3, D2.3, D10.2 | O22, O27, O10, O11 |
| S66 | Set up two new games as in S65, one in the panel, and reload the page: both are there, each as it was, and that one in the panel. Again, with the session ended before the page is loaded again, and another player logging in: neither is there. Again, reload while the first invitation's answer is held: nothing is sent again, and the row says that it may have been saved. Again, with what was kept replaced by something unreadable: the page opens, with no new games | D12.1, D12.2, D13.1, D13.3, D10.4 | O27, O22, O23, O10 |
| S67 | One player is logged in on two browsers, with a different new game set up in each: neither shows the other's. Invite a player from the first: that game is in both lists, once in each, and the second's own is still there. Log out of the second and in again: the saved game is there, its own is not, and the first is as it was | D12.1, D12.3 | O22, O27, O10 |
| S68 | In a saved game with one player joined, the creator chooses another edition: *Change* appears, nothing is sent, and Start is not offered, with the reason. Put it back: *Change* goes and Start is offered. Choose again and press *Change*: one `edition_changed` is sent, the player is still joined, the chat says the new edition, and the game is not marked unread. The same with the time limit. Choose one and open another game, then return: the game's own value shows, and nothing was sent | D16, D17.1, D8.4, D20.2, D20.3 | O6, O10, O21, O28 |
| S69 | A joined player has the game open: its edition and time limit show, and cannot be changed. The creator changes one: the text changes and the chat says so. With another game open, the row of the first is marked unread. An invitee who has not answered sees the same. After the change the joined player withdraws: one message is sent, and the game leaves their list | D18.3, D18.4, D8.5, D2.2, D2.3, D20.2, D20.3 | O21, O28, O10 |
| S70 | Press *Change*, and the server refuses it: its sentence shows by the control, which shows the game's value. Again, busy, and again with the answer lost before the server took it: the game is read again, the control shows its value, and choosing and pressing *Change* again sends one more message. Again, with the answer lost after the server took it: the control shows the new value with no *Change*, the chat has one entry, and nothing more is sent | D10.2 to D10.4, D20.2 | O11, O10, O21 |
| S71 | *Remove Game* on a saved game, with nobody yet joined and again with one joined: a question names what will happen. No: nothing is sent. Yes: one `call_off` is sent, and the game goes from the panel and the list. Again, busy: the game stays, with the reason. Again, the answer lost after the server took it: the list is read again and the game is gone. Again, lost before the server took it: the game is still listed, and *Remove Game* works when pressed again | D12.3, D18.1, D10.1, D10.3, D10.4 | O30, O10, O4 |
| S72 | The game has started in another tab when *Remove Game* is confirmed. The call-off is refused, the page says so, and the game shows in play with *Abort Game* offered | D1.2, D10.2 | O11, O3 |
| S73 | A joined player's game is called off: their list and page say *Called off*, and Remove Game takes it off with no question and one `hide`. The same for the creator, of a game force-ended before the start. A game aborted in play says *Aborted* to both, whether its seats are playing or departed | D19, D8.4, D8.6, D8.7 | O29, O10 |
| S74 | Before the game is saved, type a name and an address, and press *Invite* by the name: the game is created, and the address is still in its row. Again, in the saved game, type a name and an address, and press *Invite* by the name, which is refused: the sentence is on that row alone, and the address is as it was. Press Enter in the address: one invitation by email is sent and only that row is cleared. *Open a seat*, *Add* a bot and *Add* yourself each send their own seat. On the phone each row is on one line and the page does not scroll sideways | D8.1 to D8.4, D10.2 | O11, O10, O31 |
| S75 | Against the real server, two players: one invites and the other joins. A change of edition, and of time limit, reaches the other without a refresh, in the terms and the chat. The game is called off: it is gone from the first's list, still gone after a reload, and the other sees *Called off* and removes it. Again, with the second player invited and not answered, and the game open: when it is called off, it goes from their page and their list without a refresh, and no error shows | D16.2, D19.1, D18.4, D8.1 | O28, O29, O3 |

S1 and S2 failed before this change, and were parked as `test.fixme` for it.
Each of the others was shown to fail once, by changing the stub's script or the
client:

| ID | What was broken |
| --- | --- |
| S3 | client: apply any state whatever the selection |
| S4 | stub: the play elsewhere takes the staged square |
| S5 | stub: the second play is off the staged square |
| S6 | client: end the composition on any answer |
| S7 | client: apply any version |
| S8 | client: draw every move of a state at once |
| S9 | stub: no `rack_adjustment` records; the rating point is another game's |
| S10 | stub: seat 2 is another player's |
| S11 | stub: one seat stays invited, so Start is not offered |
| S12 | client: a link of one's own is unavailable |
| S13 | client: signing in accepts nothing; an accepted game is not opened; the address bar keeps the link; an error is not shown |
| S14 | stub: the taken seat stays in the list |
| S15 | stub: the rename comes at the version already held |
| S16 | client: the picture is `favicon.ico` |
| S17 | stub: the socket closes with 1001, and the game stays |
| S18 | client: a hold cut to 0 |
| S19 | client: the one before the review |
| S20 | client: an exchange leaves the choice |
| S21 | client: ended words are kept |
| S22 | client: the one before the review |
| S23 | client: the one before the review |
| S24 | client: the one before the fix |
| S25 | client: the one before the fix |
| S26 | client: the one before the fix |
| S27 | client: the one before the fix |
| S28 | client: declining sends the session; an error is not shown |
| S29 | client: the one before the review |
| S30 | client: the one before the review |
| S31 | client: the one before the review |
| S32 | stub: the declined seat is claimed |
| S33 | client: the one before the fix |
| S34 | client: the one before the fix |
| S35 | client: the one before the fix |
| S36 | client: the one before the fix |
| S37 | client: the one before the fix |
| S38 | client: the one before the fix |
| S39 | client: the one before the fix |
| S40 | client: the one before the fix |
| S41 | client: a second reading is not shown |
| S42 | client: closing the page goes on reading |
| S43 | client: the page names only the inviter |
| S44 | client: choosing another account does not sign out |
| S45 | client: the link is read before the session is checked |
| S46 | client: the page does not say why |
| S47 | client: the one before the fix |
| S48 | client: the login form says only how to accept |
| S49 | stub: a started game is said to have started, whoever asks |
| S50 | client: the page closes and opens no game |
| S51 | client: accepting puts the invitation away before the answer |
| S52 | client: the link is not read again after a refusal |
| S53 | client: the create sent without the chosen edition; a creation that starts sent without `start` |
| S54 | client: a game answered late left in the page as *Not saved*; `start` never sent |
| S55 | client: the creator's seat always sent, though removed |
| S56 | client: the typed name cleared by a refusal |
| S57 | client: the tab's stored new games not cleared when the session ends |
| S58 | client: a game answered late left in the page as *Not saved* |
| S59 | client: a withdrawn seat labelled *Declined*; a game with a declined seat dropped from the list |
| S60 | client: the player's own name not recognised |
| S61 | client: a lost answer treated as a refusal; the list not read again after a busy answer |
| S62 | client: a failed start drops the game; a lost answer treated as a refusal |
| S63 | client: an open seat sent as the creator's claim; a bot's name not recognised |
| S64 | client: the version under test left out of the top line |
| S65 | client: putting a game away drops it; the typed name cleared by a refusal; the lines of saved games cleared on opening another |
| S66 | client: another player's new games taken back; "may have been saved" never recorded |
| S67 | client: the tab's stored new games not cleared when the session ends |
| S68 | client: Start offered with a term chosen and not sent |
| S69 | client: the creator's controls shown to everybody |
| S70 | client: the game not read again after a change that failed; the refusal put beside a control that has gone |
| S71 | client: no question before the call-off; the list not used to tell whether the game went; after a reconnect, a game over and off the list left open, only a game still listed closed, any open game that is over and off the list closed, and the lost answer's error kept |
| S72 | client: the game not read again after the refusal |
| S73 | client: every game that was ended named *Aborted* |
| S74 | client: the email row cleared when another row's seat is added |
| S75 | client: the creator's controls shown to the joined player |
| U6 | client: *Remove Game* left out before the start; the creator's own seat not removable; the creator not told apart |
| U11 | server: the server asks for two seats at creation |
| U12 | client: *New Game* starts without the player's seat |
| U13 | server: an empty name not left out |
| U14 | client: the version under test left out of the line |
| U15 | server: the game saved before its start is applied; the bot not started after a create that starts |
| U16 | server: a call-off that does not hide the game; a link that gives the old sentence; anybody may change the edition; the game not read back after a save that failed |
| U17 | server: an abort taken before the start; a force-end that hides the game from its creator |
| U18 | server: the bag of the old edition kept; the other seats dropped by a change of edition; the time per move it already has taken as a change; the longest limit refused; a retired edition taken; the terms open during play; the new limit said in the chat and not kept |
| U19 | server: a change counted as unread for its own creator; the text of an entry stored with no kind lost |
| U20 | server: the terms open during play |
| U21 | wire: a time limit altered in conversion; no catch-all for a new kind |
| U22 | client: a game whose seats had all left named *Called off*; the wrong words for a time limit |
| `terms.rs` | client: a space counted as a change; an answered choice kept |

## 6. Refusals and successes

| Refused | Then succeeds |
| --- | --- |
| S4: Play not offered off turn | offered on turn, and accepted |
| S6: `MOVE_REFUSED` | a changed word is accepted |
| S54, S55: Start with one seat held | Start with two |
| S56: a first invitation that names nobody | the same line, with a name that exists |
| S61: a first invitation, the server busy | the same one, sent again |
| S62: a create that starts, the server busy | the same one, sent again |
| U15: a create that starts, with a seat to be answered or one occupied | one with two occupied |
| U11: a create with no seat | a create with one |
| S8: staging while behind | staging once caught up |
| S11: Start with a seat pending | Start once every seat is answered |
| S12: a used link | the same link for the account that accepted it |
| S13: an answer that lost the race | the same page, first to it |
| S14: a seat already taken | a seat still open |
| S70: a change, busy | the same one, sent again |
| S71: a call-off, busy | the same one, sent again |
| S72, U16: a call-off of a game in play | a call-off before the start |
| U17: the creator's abort before the start | an abort in play |
| U18: a change outside a bound, by another player, or after the start | one at the bound, by the creator, before the start |

## 7. Coverage, both ways

| Rule | Scenarios | Rule | Scenarios |
| --- | --- | --- | --- |
| R1 | S3, S4, S7, U1 | R15 | S11, S53, S59 |
| R2 | S2, S3, S17, U2, S23, S26, S27, S29, S34, S35, S36, S38, S39 | R16 | S11, U6, S32, S54, S55, U11 |
| R3 | S1, S2, S3, S9, U3 | R17 | S13, S28, S30, S44, S45, S47, S51 |
| R4 | S4, S5, U3, S19, S20, S21 | R18 | S11, U7 |
| R5 | S4, S10, U6 | R19 | S12, S13, U8, S43, S46, S48, S49, S50, S52 |
| R6 | S5, U6 | R20 | S14 |
| R7 | S4, S8, S9, U5 | R21 | S15, S68, S69, U6, U19, U21, U22 |
| R8 | S8, S9, U4, S18 | R22 | S15 |
| R9 | U4 | R23 | S6, S13, S14, U6, S22, S25, S33, S34, S35, S36 |
| R10 | S7, S8, U4, S18 | R24 | S1, U7 |
| R11 | S8, U6 | R25 | S16 |
| R12 | S8, S9, U5 | R26 | S7, S17, U9 |
| R13 | S10, U2, S24 | R27 | S4, S5, U3 |
| R14 | S10, U7 | R28 | U7 |
| R29 | S31 | R30 | S9, U10 |
| R31 | S37, S40, S41, S42, S45 | R32 | S53, S56, S57, S58, S60, S61, S63, S65, S66, S67, U12 |
| R33 | S53, S58 | R34 | S55, S59, S67, U11 |
| R35 | S54, S62, S63, U12, U15 | R36 | S64, U13, U14 |
| R37 | S68, S69, S70, S75, U18, U20 | R38 | S53, S68 |
| R39 | S71, S72, S75, U6, U16, U17 | R40 | S31, S57, S71, S73 |
| R41 | S73, S75, U22 | R42 | S56, S74 |
| R43 | S73, U17 | R44 | U18 |
| R45 | S53, S54, U12 | | |

| Scenario | Rules | Scenario | Rules |
| --- | --- | --- | --- |
| S1 | R3, R24 | S10 | R5, R13, R14 |
| S2 | R2, R3 | S11 | R15, R16, R18 |
| S3 | R1, R2, R3 | S12 | R19 |
| S4 | R1, R4, R5, R7, R27 | S13 | R17, R19, R23 |
| S5 | R4, R6, R27 | S14 | R20, R23 |
| S6 | R23 | S15 | R21, R22 |
| S7 | R1, R10, R26 | S16 | R25 |
| S8 | R7, R8, R10, R11, R12 | S17 | R2, R26 |
| S9 | R3, R7, R8, R12, R30 | | |

| Scenario | Rules | Scenario | Rules |
| --- | --- | --- | --- |
| S18 | R8, R10 | S26 | R2 |
| S19 | R4 | S27 | R2 |
| S20 | R4 | S28 | R17 |
| S21 | R4 | S29 | R2 |
| S22 | R23 | S30 | R17 |
| S23 | R2 | S31 | R29, R40 |
| S24 | R13 | S32 | R16 |
| S25 | R23 | | |

| Scenario | Rules | Scenario | Rules |
| --- | --- | --- | --- |
| S33 | R23 | S39 | R2 |
| S34 | R2, R23 | S40 | R31 |
| S35 | R2, R23 | S41 | R31 |
| S36 | R2, R23 | S42 | R31 |
| S37 | R31 | S43 | R19 |
| S38 | R2 | S44 | R17 |
| S45 | R17, R31 | S46 | R19 |
| S47 | R17 | S48 | R19 |
| S49 | R19 | S50 | R19 |
| S51 | R17 | S52 | R19 |
| S53 | R15, R32, R33, R38, R45 | S54 | R16, R35, R45 |
| S55 | R16, R34 | S56 | R32, R42 |
| S57 | R32, R40 | S58 | R32, R33 |
| S59 | R15, R34 | S60 | R32 |
| S61 | R32 | S62 | R35 |
| S63 | R32, R35 | S64 | R36 |
| S65 | R32 | S66 | R32 |
| S67 | R32, R34 | S68 | R21, R37, R38 |
| S69 | R21, R37 | S70 | R37 |
| S71 | R39, R40 | S72 | R39 |
| S73 | R40, R41, R43 | S74 | R42 |
| S75 | R37, R39, R41 | | |

S18 to S43 came from the change's review. S44 to S52 came with the emailed
link's own page (owner, 2026-12-23), its review, and the checks of the
test manager and the design authority. S53 to S63, U11 and U12 came with setting
up a game in one panel (owner, 2026-12-28), and the test manager's check of it;
S64, U13 and U14 with naming the version under test, the same day. S68 to S75
and U16 to U22 came with version B-3 (owner, 2026-12-29).

## 8. Approach

- **What runs, and where**: the unit tables run in `crates/ui`. The browser
  scenarios run in Playwright, each on a desktop and a phone form factor,
  locally and in CI against the preview images. S1 and S2 run against the real
  server, S75 in `live.spec.ts` with two players on it, and S64 with only the answer of `/health` changed. So do the specs that
  press the old *Invite*, which change with the panel: `add-seat.spec.ts`,
  `live.spec.ts` and the helper they share, `helpers.ts`. `add-seat.spec.ts` also
  creates a game with one invited seat and none for its creator, and finds it in
  the list after closing the page and opening it (R34), and
  the smoke test that starts a game against a bot, `smoke.spec.ts`, covers R35 with
  the creator and a bot, which it now adds by its row.
- **What is real, and what is stubbed**: the client is the built one, over real
  HTTP and WebSockets. The server is `crates/stub-server`, which says only what
  a test scripts, and builds each state through `game-wire`'s own conversions,
  so a script cannot send a board or a score that disagrees with its moves. A
  request nobody scripted fails the test.
- **How time is manipulated**: it is not. Playback's hold is 600 ms, and a
  scenario records every different picture of the board as it is drawn, then
  asserts the sequence, so nothing depends on looking at the right moment.
- **What state each test starts from**: a *world* of its own in the stub, with
  no accounts, games or links but the ones it makes.

## 9. Test names

**Browser**, in `e2e/tests/`: S1 and S2 in `ui-state.spec.ts`, S3 to S10, S18
to S27, S33, S34 and S36 to S40 in `stub-play.spec.ts`, and S11 to S17, S28 to
S32, S35, S41 to S63, S65 to S67 and S68 to S74 in `stub-seats.spec.ts`. S75 is in
`live.spec.ts`.

| ID | Test |
| --- | --- |
| S1 | `aborting a game clears the move being composed` |
| S2 | `Remove after composing a move leaves nothing behind` |
| S3 | `a half-built word waits in its own game while another is open` |
| S4 | `a word staged while waiting survives other turns and can then be played` |
| S5 | `a staged word is marked when illegal and returned when its cell is taken` |
| S6 | `a refused play keeps the word and is sent once` |
| S7 | `a reconnect shows every missed move at once and ignores a late older state` |
| S8 | `moves arriving together are shown one at a time before staging is allowed` |
| S9 | `a game that ends is played out to its final scores` |
| S10 | `a player with two seats sees both racks and which seat is on turn` |
| S11 | `a creator fills and replaces seats one by one, then starts` |
| S12 | `a used link says so at once, and opens for the account that accepted it` |
| S13 | `a link opens before any login, and accepts on: …` |
| S14 | `an open seat can be taken once and leaves the list` |
| S15 | `chat and a rename reach a finished game whose creator holds no seat` |
| S16 | `the topbar shows the brand mark` |
| S17 | `a deleted game is dropped and not reconnected to` |
| S18 | `the player's own move is held as long as any, whatever was being shown` |
| S19 | `a word started before the last one is answered is kept` |
| S20 | `a pass keeps the word on the board and an exchange ends the choice` |
| S21 | `a word that ended does not come back with the same letters` |
| S22 | `a play stands when the list cannot be read after it` |
| S23 | `a game the server is too busy to send again stays open` |
| S24 | `resigning gives up the seat it was asked for, whatever moves meanwhile` |
| S25 | `Enter presses the button it is on rather than playing the word` |
| S26 | `the next account finds nothing of the last one, nor waits for it` |
| S27 | `the latest game opens though the open seats cannot be read` |
| S28 | `a link is declined with no account named, …` |
| S29 | `an answer that comes after signing out opens nothing` |
| S30 | `an invitation turned down closes its game without a complaint` |
| S31 | `a player who has left a game may take it off their list` |
| S32 | `a game left with too few seats says so and cannot start` |
| S33 | `Enter on the other rack or a blank's letter does that and plays nothing` |
| S34 | `a refusal that comes late is not shown over another game` |
| S35 | `a Start refused late is not shown over another game` |
| S36 | `chat the server refuses is there to send again, in its own game` |
| S37 | `a reset link that could not be asked for is not promised` |
| S38 | `the Resign dialog goes when the game ends` |
| S39 | `a stored session answered late leaves whoever has signed in alone` |
| S40 | `a stored session outlasts a server that is away, then busy` |
| S41 | `a link read while the server is away, then busy, is read again` |
| S42 | `one page reads a waiting link at a time` |
| S43 | `a link to a game that is … says so` |
| S44 | `a link is accepted as another account, once that has signed in` |
| S45 | `a link waits to know who is signed in before it offers an answer` |
| S46 | `a link that names no invitation says so` |
| S47 | `a link is read once, however long the server takes to say it is up` |
| S48 | `the login form says that the invitation has gone meanwhile` |
| S49 | `a link opens the game for the account that accepted it, once started` |
| S50 | `a link opens its game, and not the latest, for the player who accepted it` |
| S51 | `a link whose accept fails … can be accepted again`, `a link whose accept is taken but not answered can be accepted again` |
| S52 | `an accept refused because it was taken before the start opens the game` |
| S53 | `inviting the first player creates the game in the same panel` |
| S54 | `a game of bots exists only once it is started` |
| S55 | `a creator with no seat invites one player and then waits for a second` |
| S56 | `a first invitation that is refused creates nothing and keeps the name` |
| S57 | `a new game nobody is invited to goes on Remove Game, logging out and closing the page` |
| S58 | `a first invitation is sent once, and answered late opens over nothing` |
| S59 | `a declined seat and a withdrawn one are told apart`, `a game whose only invited player declines stays` |
| S60 | `the creator's own name is their own seat` |
| S61 | `a first invitation whose answer is lost is not sent again by itself`, `a first invitation the server was too busy for can be sent again` |
| S62 | `a start that fails saves nothing and can be pressed again`, `a start whose answer is lost is not sent again by itself` |
| S63 | `an open seat or an email can be the first to create the game`, `a bot's name typed as a person's adds its seat and sends nothing` |
| S64 | `a version under test is named, with the server's versions beside the client's`, in `client-version.spec.ts` |
| S65 | `new games stay in the list while their player is logged in`, `a refused first invitation is still there to come back to` |
| S66 | `new games come back after a reload, for the same player only`, `a new game reloaded before its answer may have been saved` |
| S67 | `a player on two browsers has different new games and the same saved ones` |
| S68 | `a creator changes the terms of a saved game by asking for it` |
| S69 | `a joined player sees the terms and each change, and changes none`, `an invitee sees the terms and each change, and changes none` |
| S70 | `a change of terms that is refused or lost shows what the game has`, `a change of terms sent after the game started elsewhere says so` |
| S71 | `a creator calls off a saved game with nobody yet joined, once asked`, `a call-off whose answer is lost is looked up, with nobody yet joined`, both also `with a player who joined`; `a call-off whose answer is lost with the connection closes after the reconnect`, `a call-off whose answer is lost with the connection closes after the list`, `a removed game opened by its link stays open when the connection is back` |
| S72 | `a call-off refused because the game has started shows it in play` |
| S73 | `a game that never started is called off and one played is aborted, to alice`, and `to bob` |
| S74 | `each row that adds a seat keeps its own text and refusal` |
| S75 | `a change of terms and a call-off reach the other player at once` |

S13's thirteen tests are two with that name, one for logging in and one for
registering; `a link is accepted as the player signed in`; four named
`… sends nothing and leaves the link as it was, …`, for each way of closing the
page, signed out and signed in; and, for an answer that is refused, `an
answer refused shows what was said, and then what the link has become`, `an
offer stays when reading it again after a refusal fails too`, `an offer goes
when a refusal shows that its invitation has gone`, `a decline taken while the
link is being read again stays declined`, `a refused answer is not
still shown after going to the login form and back` and `an answer refused after
its page is closed is said on the main screen`. S28 is a test signed out and one signed in, and so is S51's first name.
S43 is a test for each of the two statuses.

**Unit**, in `crates/ui/src/`:

| ID | Covers | File | Tests |
| --- | --- | --- | --- |
| U1 | which state is applied | `state.rs` | `only_a_newer_state_of_the_selected_game_replaces_the_one_held` |
| U2 | the key, and which seat acts | `state.rs` | `the_key_names_the_selected_game_and_the_acting_seat`, `a_player_with_two_seats_acts_for_the_next_one_until_they_pick` |
| U3 | which composition is live | `state.rs` | `a_composition_lives_while_its_game_cells_and_tiles_do`, `each_seat_and_game_keeps_its_own_composition` |
| U4 | the playback step and its cap | `state.rs` | `playback_steps_one_move_at_a_time_within_the_cap`, `a_step_draws_one_move_and_a_rack_adjustment_is_one` |
| U5 | what is drawn | `state.rs` | `the_board_and_scores_are_those_of_the_moves_shown`, `a_seat_leaving_keeps_the_mark_and_an_abort_shows_at_once` |
| U6 | what is offered; and the buttons of 71-07's table, for the creator, seated, with no seat and with a seat that has left, and for a joined player, an invitee and a player whose seat has left, in each of D1 | `state.rs`, `seats.rs` | `a_screen_says_what_the_player_may_do`, `the_start_waits_for_every_seat_and_for_enough_of_them`, `the_buttons_say_what_may_be_done_to_the_game_now`, `a_seat_is_offered_only_what_the_player_may_do_about_it`, `a_player_only_invited_holds_no_seat_and_did_not_make_the_game` |
| U7 | the seat line, and each move in words | `seats.rs` | `a_seat_shows_who_it_is_for_as_far_as_the_viewer_may_know`, `a_seat_in_play_shows_its_score_and_how_many_tiles_it_holds`, `every_kind_of_move_is_said_in_words` |
| U8 | each kind of link | `views/invitation.rs` | `an_offer_names_the_inviter_and_the_invited_address`, `a_link_that_cannot_be_answered_says_why_and_never_who` |
| U9 | each close code | `link.rs` | `a_close_code_says_whether_to_come_back` |
| U10 | which rating change is shown | `views/home.rs` | `a_rating_change_is_this_games_and_says_both_ratings` |
| U12 | what each of the two new-game buttons starts with | `components/games_panel.rs` | `each_new_game_button_sets_its_seats` |
| U14 | the top line, for each of D14 by D15 | `app.rs` | `the_top_line_names_the_version_under_test_and_then_both_halves` |
| U22 | how a game that ended is named, for each of D19 and a finished one, by the seats it has; and the words of each kind of chat entry | `seats.rs` | `a_game_that_never_started_was_called_off_and_one_played_was_aborted`, `a_change_of_terms_is_said_in_words_and_nothing_else_is_the_games_own` |

`terms.rs` holds the tests of a term chosen and not yet sent, or answered:
`a_choice_is_unsent_until_it_is_the_games_own_value` and
`an_answered_choice_shows_the_games_value_and_why_it_was_not_made`.

`compose.rs` holds the composer's own tests: typing, the cursor, dragging,
blanks and the preview.

**Server**, in `crates/server-game/src/`. U11 to U15 are in
`app/tests_lifecycle.rs`. Those of U16 to U20 are in `app/tests_terms.rs`, both
against the real router and database, and in `game_state/terms_changes.rs`,
on the game alone; one of U19's is in `game_state.rs`:

| ID | Covers | Test |
| --- | --- | --- |
| U11 | GAME-3 at creation and at the start | `a_create_with_no_seat_is_refused_and_one_seat_is_enough_until_the_start`, which replaces both tests of the earlier rule: `creating_a_game_with_one_seat_is_rejected` in `tests.rs`, and WP A's at creation. It asserts the new refusal's sentence, which no longer asks for two seats. The `TOO_FEW_SEATS` example in `tests_errors.rs` becomes a create with none |
| U13 | `/health`, for each of D14 | `health_names_the_version_under_test_only_where_one_was_given` |
| U15 | a create that also starts: accepted, refused by each of the start's rules, and not saved. Its log holds the creation and then the start, and with a bot on turn first, the bot plays | `a_create_that_starts_saves_a_started_game_or_none` |
| U16 | a call-off, for each of D1 by D18: what it changes, who still has the game listed, its one log row and its actor, the answers to an invitation afterwards, and a save that fails | `calling_a_game_off_ends_it_and_takes_it_off_the_creators_list_alone`, `a_creator_with_no_seat_calls_a_game_off_their_list`, `a_game_called_off_leaves_its_creators_list_and_its_invitees_and_stays_on_the_players`, `an_emailed_link_to_a_game_called_off_says_so`, `the_creator_alone_changes_the_terms_and_calls_the_game_off`, `a_change_that_is_not_saved_leaves_the_game_and_its_chat_as_they_were` |
| U17 | an abort by the creator, and a force-end, for each of D1 | `a_game_in_play_is_aborted_and_never_called_off`, `an_administrator_ends_a_waiting_game_and_leaves_it_on_the_creators_list`, `a_game_an_administrator_ends_before_its_start_stays_with_its_creator` |
| U18 | each change of terms, for each of D1 by D18 and each of D17: what it changes and leaves, `last_activity_at`, the game compared with one created with the new edition and the same seed, and, once started, a seat timed out at the new limit and not the old | `a_game_changed_to_an_edition_is_the_game_created_in_it`, `a_change_of_terms_leaves_everybody_seated`, `the_same_value_changes_nothing`, `the_time_per_move_keeps_to_its_limits`, `an_edition_not_offered_is_refused`, `the_terms_are_fixed_once_the_game_starts_and_after_it`, `a_started_game_times_a_seat_out_at_the_limit_it_was_changed_to`, `a_change_of_terms_is_saved_logged_and_told_to_every_member`; and U16's last two |
| U19 | the chat entry, for each of D20.1 to D20.4: who reads it, who has it as received, and that a stored one reads back the same | `a_stored_chat_entry_reads_back_with_its_kind_or_as_a_players_message`; and U18's last |
| U20 | a change sent with a start, and with an accept, in each order | `a_change_of_terms_beside_a_start_or_an_accept_is_whole_in_either_order` |

**The wire**, in `crates/game-wire`: U21 is each new message, event and kind of
chat entry through the DTOs and back the same, and an unknown kind read as
`Unknown`. Its tests are `a_view_survives_the_wire` and
`a_frame_survives_the_wire`, in `tests/identity.rs`, and
`a_chat_entry_of_an_unknown_kind_is_read_as_unknown`, in `crates/api`'s `game.rs`.

## 10. Gaps

| Gap | What would make the missing test fail | What it would take to close it | Why it is acceptable for now |
| --- | --- | --- | --- |
| Composing for both seats at once | one seat's word is sent for the other, or is lost on switching | a step in S10 | `each_seat_and_game_keeps_its_own_composition` covers what is held; the browser part is one click |
| A 503 on a play | the word is lost, or sent again in a loop | a scenario beside S6 | S6 covers a refusal, which keeps the word by the same path |
| A real hidden tab, whose timers the browser slows | playback falls more than 10 moves behind | a manual check on Preview | U4 covers the cap itself |
| The mark's sharpness on a 2x display | it looks blurred | the owner's look on Preview | S16 checks that the picture has pixels enough |
