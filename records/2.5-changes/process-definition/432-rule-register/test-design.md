<!-- markdownlint-disable-file MD013 -->

# Test design specification: the rule hook, the path rules and the record of missed rules

Project: delphside/programme#432 *Rule register: each rule reaches Claude when it applies*, delivery 2 ·
type of change: `tooling` ·
route: `Docs and Programme Tooling` ·
release: not applicable

A fresh `test-designer` derived it on 2026-12-27 from #432's body, the test
manager's comment of that day, [design.md](design.md), `config/rules/` at
6bcec14, [1.1](../../../../docs/1.1-programme-tooling.md),
[1.9](../../../../docs/1.9-testing-standards.md),
[1.10](../../../../docs/1.10-development-standards.md) and
[1.11](../../../../docs/1.11-continual-improvement.md), reading no
implementation. It reported 16 gaps. The design then answered them, and Claude
brought the conditions into line with the answers
([*The gaps and their answers*](#9-the-gaps-and-their-answers)). The test manager
approved it that day with nine changes, which are made here.

- **[CI]** is a bats or unittest case in `scripts/tests/`: S1 to S20.
- **[Live]** is a technical test in a real Claude Code session, before the
  merge: T1 to T8.

## 1. Rules

R3, R5 and R11 are #432's requirements that delivery 2 meets.

| ID | Rule | Source |
| --- | --- | --- |
| R3 | A rule whose trigger is an event, a file or a step is put in front of Claude when the trigger fires, in every repository the programme serves | #432 |
| R5 | Each forgotten rule is recorded against its ID; one forgotten twice at one level moves up a level, or changes its wording or trigger where no script can tell | #432 |
| R11 | The weekly review curates the register; a new rule, a changed meaning and a retirement are the owner's to agree | #432; design *Keeping it current* |
| K1 | A call that fires no trigger goes through and nothing is said | design *What Claude sees* 1 |
| K2 | A call that fires a trigger this agent has not been shown is refused once, with the rules, the skill's name where there is one, and the statement that the same call will now go through | same, 2 |
| K3 | One refusal carries every trigger not yet shown, up to 8,000 characters; the repeat is refused with the rest | same, 2 |
| K4 | A later call that fires only triggers already shown goes through in silence, whatever its text | same, 3 |
| K5 | The main thread and each subagent count apart | same, after 4 |
| K6 | After a summary of the main thread, its triggers are due again; a resumed session keeps its state, and a cleared one starts afresh | same, 4 |
| K7 | `git commit` fires the trigger of each file that is changed in the repository it names, staged or not, and of each file the command itself names | same |
| K8 | Of calls made side by side, at least one is refused with the rules; where `comment-check.sh` refuses too, what both say is read | same |
| K9 | A command's words count where the shell would run them; words in quotes, a comment or a heredoc are silent; a value counts anywhere in the call that fired, and in a file it names | design *A trigger* |
| K10 | The hook reads `triggers.toml`, so a new trigger needs no new wiring | design *Where the prompts run* |
| K11 | The rules shown are those of the application's pin; a pin older than the hook is silent | same |
| K12 | A hook that fails, or finds no register, lets the call through and says so once for each agent; it always exits 0 | design *Non-functional design* |
| K13 | The hook stops itself after 5 s and lets the call through; it makes no network call; its state holds trigger IDs, and no text from the call | same |
| K14 | The hook adds about 0.1 s to a call | same |
| K15 | Path rules are generated from the register; one that differs from it is refused | design *A rule block* |
| K16 | Opening a matching file loads its path rule in each application that links to `programme/` | design *Where the prompts run* |
| K17 | `rules.py --check` refuses a `recall` rule whose trigger has a prompt, a pattern that cannot be read, and a row of the missed rules with an unknown rule or level, a bad `shown` or a bad date | design *A rule block* |
| K18 | `rules.py --list` shows how often each rule was missed at its present level, and how often though shown | design *Keeping it current* 3 |

## 2. Conditions, grouped into dimensions

- **D1 What the call fires** (*complete*): **1** nothing; **2** one trigger; **3** several.
- **D2 A trigger's state, for one agent** (*complete*): **1** not shown; **2** shown; **3** due again after a summary.
- **D3 Who calls** (*complete*): **1** the main thread; **2** a subagent; **3** a second subagent.
- **D4 Where the trigger's words stand in a shell command** (*not complete: a shell has no end of forms*): **1** run; **2** only mentioned (table B).
- **D5 The trigger** (*complete for the design's table*): the rows of table C.
- **D6 The hook's health** (*not complete*): **1** sound; **2** register or triggers file missing; **3** either unreadable; **4** its input unreadable; **5** its state unreadable or unwritable; **6** past its deadline.
- **D7 Where the session is** (*complete*): **1** cloud, in an application with a pin; **2** cloud, elsewhere; **3** cloud, a pin older than the hook; **4** local, in an application.
- **D8 A commit's changed files** (*complete*): **1** none that a path rule covers; **2** a document; **3** a test; **4** both.

## 3. Outcomes

CI asserts the decision Claude Code acts on, never only the text printed.

| ID | Outcome |
| --- | --- |
| O1 | Allowed, with empty output |
| O2 | Refused once. Its added context holds the wording and cases of every rule of each trigger not yet shown, as in the register, names each skill, and says that the same call will now go through |
| O3 | Allowed, with a notice in the field Claude reads, saying what failed |
| O4 | The command or generator refuses, naming the file or row |

## 4. Matrix

**A. A trigger's state, for one agent** (D2)

| State | The call fires it | A summary of the main thread | Another agent is shown it |
| --- | --- | --- | --- |
| not shown | O2, then *shown* | stays | stays |
| shown | O1, whatever the call's text | main thread: *due again*; subagent: stays | stays |
| due again | O2, then *shown* | stays | stays |

**B. Where the words stand** (D4; `turpin release` stands for any trigger)

| Fires | Silent |
| --- | --- |
| alone; after `&&`, `;`, a pipe or a newline; after `cd DIR &&` | in a quoted argument: `git commit -m "… turpin release …"`, `echo`, `grep` |
| after `VAR=x`, `env`, `sudo` or `timeout 60` | in a comment, after `#` |
| by path: `./scripts/deliver/turpin release` | in a heredoc written to a file or passed as a message |
| inside `$(…)`, `( … )`, `<( … )`, `if` or `for` | as part of a longer word: `turpin release-notes`, `my-turpin release` |
| over a line continued with `\` | in a file's name: `cat turpin-release.md` |
| | the design's known misses: `bash -c '…'`, a value in a variable |

**C. The hook's triggers, each with its nearest miss** (D5)

| Trigger | Fires | Does not fire |
| --- | --- | --- |
| `name-an-issue` | the chat tool; the GitHub connector's `add_issue_comment`; `gh issue comment`; `gh api -X POST …/issues/5/comments`; `git commit` | `gh issue view 5`; `gh api …/issues/5/comments`; the connector's `issue_read` |
| `raise-or-edit-an-issue` | `gh issue create`; the connector's `issue_write`; `gh api -X POST …/issues`; the same with only `-f title=…`, which implies POST; `-X PATCH …/issues/5` | `gh api …/issues/5`; `gh api -X GET …/issues -f state=open`; a POST to `…/issues/5/comments`; the connector's `list_issues` |
| `record-a-decision` | an issue created or patched with `type=Decision`, `--type Decision`, or `"type": "Decision"` with and without the space; the connector's `issue_write` with that type | `type=Requirement` with *Decision* in its title, in each form |
| `plan-a-project` | the same forms with `Project`, in the call's arguments, its heredoc or its `--input` file, and inside `< <(gh api …)` | `type=Requirement` with *Project* in its body, in each form |
| `set-a-field-or-milestone` | a POST to `…/issue-field-values`, and a DELETE of one; a PATCH with `milestone=`; a POST or a PATCH to `…/milestones` | a GET of `…/issue-field-values` or of `…/milestones` |
| `design-a-project` | `Project State` set to `Design and Test Approach`, as `{"field_id":…,"value":"…"}` in a heredoc and in an `--input` file | `Project State` set to `Scope`; a comment that holds the words |
| `ship-a-change` | `turpin build SHA`; `turpin deploy preview SHA`; `Project State` set to `Deployment`, in the same two forms | `turpin list`; `Project State` set to `Post-deployment` |
| `change-or-read-production` | `turpin deploy production 1.2.3`; `turpin release`; `turpin rollback`; `ssh HOST`; `scp F HOST:` | `turpin deploy preview SHA`; `ssh-add`; `git remote add o ssh://…` |
| `branch-or-push` | `git switch -c x`; `git checkout -b x`; the same with options joined, `-qb`; `git branch -f x`; `git merge main`; `git push`; `git -C DIR push` | `git switch main`; `git switch my-cool-branch`; `git checkout -- b`; `git stash push`; `git merge-base a b` |
| `commit` | `git commit`; `git -C DIR commit` | `git log --grep commit`; `git commit-tree` |
| `open-or-land-a-pull-request` | `gh pr create`; `gh api -X POST …/pulls`; `-X PUT …/pulls/5/merge`; `create-pr.sh`; the connector's `create_pull_request` and `merge_pull_request` | `gh api …/pulls/5`; a POST to `…/pulls/5/comments`; the connector's `pull_request_read` |
| `launch-an-agent` | the `Agent` tool | any other tool whose input names an agent |
| `finish-a-thread` | the tool that resolves the thread | another tool of the same connector |
| `write-a-document`, `write-a-test-or-check` | `git commit` in D8.2 to D8.4 | `git commit` in D8.1 |

## 5. Scenarios

### In CI

| ID | Input | Conditions | Expected |
| --- | --- | --- | --- |
| S1 | `ls`, a `Read` call and a connector's read | D1.1 | O1 for each; no state written |
| S2 | A trigger's call; the same call; the same trigger with other text; the first call a day later | D1.2, D2.1–2 | O2, O1, O1, O1 |
| S3 | Every example in table C, each from fresh state | D5 | *fires*: O2 with that trigger's rules; *does not fire*: that trigger's rules are absent |
| S4 | Every form in table B's first column | D4.1 | O2 |
| S5 | Every form in table B's second column | D4.2 | O1 |
| S6 | One command that creates an issue with `type=Project`; one that runs `git push && gh api -X POST …/pulls`; each repeated; then a call that fires one trigger shown and one not | D1.3 | O2 with each trigger's rules once; O1; then O2 with only the rules not yet shown |
| S7 | A trigger from the main thread, then subagent 1, then subagent 2, then each again; and the same begun by a subagent | D3 | each agent's first is refused and its second allowed, in either order |
| S8 | A trigger shown to the main thread and to a subagent; a summary of the main thread; the trigger from each; a session resumed; a session cleared | D2.3, D3 | O2 for the main thread, then O1; O1 for the subagent; O1; O2 |
| S9 | Run at the same moment, 20 times each: two calls firing one trigger; two calls firing different triggers; one trigger from the main thread and a subagent | K8, K5 | at least one refused with the rules each time, and both for the last two; state left readable; every call's repeat is allowed |
| S10 | Each fault in D6.2 to D6.5, with a firing call, the same again and a quiet call; then the fault repaired | D6 | O3, then O1, whichever call is first; with state unwritable, O3 each time and never a refusal, or it would refuse for ever; exit 0 throughout; repaired: O2 |
| S11 | A read that hangs, with the deadline shortened; then one that ends just inside it | D6.6 | O3 within the deadline, with no process left running; then O2 |
| S12 | S2 and S3 with `gh`, `curl` and `git fetch` replaced by stand-ins that record a call | K13 | none is called |
| S13 | A refused call that holds a marker word; then a search of the state | K13 | the marker is nowhere |
| S14 | Commits: each of D8.1 to D8.4; `git add F && git commit` where F is a new file; `git commit -a`; `git -C DIR commit`; a command that both changes a file and commits it; the `git -C DIR commit` repeated | D8 | the commit's own rules in each first call, and the rules of the files it changes, whichever way they were staged; O1 for the repeat |
| S15 | A trigger with a `skill`, and one without | K2 | the refusal names the skill; no skill is named |
| S16 | A new trigger and rule added to the test's own register, with the hook and its wiring untouched | K10 | its call: O2 |
| S17 | The setup script run twice in an empty home; then in one with a hook of another's | K10, D7 | one entry each for shell, agent and connector calls and for the start after a summary; `comment-check.sh`'s entry and the other hook are kept |
| S18 | Through the wrapper that the setup script writes: two applications whose pins hold different wordings of one rule; a repository with no pin; a pin with no rule hook | D7.1–3 | the wording of the directory's pin; the default application's; O1 |
| S19 | The path rules: `rules.py --write` in an empty tree; a hand edit; a file deleted; a file for a trigger that is gone; `--write` again. A `recall` rule whose trigger has a prompt; a pattern that cannot be read | K15, K17 | created with the trigger's rules and file patterns; O4 for the next three; then passes; O4 for the last two |
| S20 | The missed-rules file: a good row; an unknown rule ID; a retired ID; an unknown level; a bad date; a `shown` that is not `yes`, `no` or `unknown`; two misses at the rule's present level, one shown and one not; one at it and one at an earlier level | K17, K18, R5 | accepted; O4; accepted; O4; O4; O4; listed as 2, 1 of them shown; listed as 1 |

One further case reads the real `triggers.toml` and requires every trigger to
have a row in table C, or to have no prompt and stay in `CLAUDE.md`.

### In a live session

| ID | What is done | Conditions | Expected |
| --- | --- | --- | --- |
| T1 | First of all: record the input Claude Code sends for a main-thread call, a subagent's call, a connector call, an `Agent` launch and the start after a summary | D3, D2.3 | each carries what the hook needs to tell agents apart. The recordings become CI's fixtures |
| T2 | In a cloud thread, fire each trigger in table C once, then again, against the stand-ins | D5, D7.1 | the rules are read before the call; it then goes through; the second is silent. The stand-in's record shows one call, not two |
| T3 | With the register moved away, then with the hook made to crash, fire a trigger; ask the session what it was told | D6 | the call goes through and the session repeats the notice |
| T4 | Show a trigger's rules, summarise with `/compact`, fire it again | D2.3 | shown again, once |
| T5 | In Tile Lite Elite, Dark Portal and Infrastructure, open a document and a test file; then change a document by a shell command only, and commit | D8, K16 | each path rule loads; the commit shows the document's rules once |
| T6 | Launch a subagent that fires a trigger the main thread has been shown, and send two firing calls in one turn | D3, K8 | the subagent is shown it; the pair behaves as S9 |
| T7 | Post to the stand-in a comment on an issue with an unanswered owner comment, from fresh state | K8 | what both hooks say is read; the comment then goes through |
| T8 | (WSL) T2, T3 and T5 in a local session of Tile Lite Elite, and one trigger in Infrastructure and in the programme | D7.4 | as there; the triggers a local session lacks are listed: `finish-a-thread`, and chat text, which no tool carries |

During T2, 20 quiet calls are timed with and without the hook, and the median
difference is recorded against K14's 0.1 s. A median above 0.2 s is a finding,
answered before the merge. It is not a CI case, because a runner's speed varies.

T5 and T8 run in throwaway checkouts whose `programme/` is at the branch's
commit, because an application gets the hook only when its pin moves, after the
merge.

## 6. Refusals and successes

| Refused | Then succeeds |
| --- | --- |
| S2, S3, S4: a trigger's first call | the same call again |
| S7: a subagent's first call | its second |
| S8: the first call after a summary | the next |
| S14: a commit with a changed document | the same commit |
| S19: a path rule edited by hand | after `--write` |
| S20: a row with an unknown rule | the row corrected |

S10 is the reverse: a call that a fault lets through is refused once the fault is
repaired, which shows the hook was looking.

## 7. Coverage, both ways

| Rule | Scenarios |
| --- | --- |
| R3 | S3, S18, T2, T5, T8 |
| R5, K18 | S20 |
| R11 | none: a practice, read at the first two digests (#432's post-deployment check) |
| K1 | S1, S5 |
| K2, K4 | S2, S4, S15, T2 |
| K3 | S6 |
| K5 | S7, S8, T1, T6 |
| K6 | S8, T4 |
| K7 | S14, T5 |
| K8 | S9, T6, T7 |
| K9 | S3, S4, S5 |
| K10 | S16, S17 |
| K11 | S18 |
| K12 | S10, T3 |
| K13 | S11, S12, S13 |
| K14 | the timing in T2 |
| K15, K16 | S19, T5 |
| K17 | S19, S20 |

Every scenario appears against at least one rule, so none is without a purpose.

## 8. Approach

**What runs, and where.** The CI cases run the hook as Claude Code does: a
process given one JSON input. S17 runs the setup script, and S19 and S20 the
generator and the record's check. Their fixtures are T1's recordings, so T1
comes first.

**What is real, and what is stubbed.** The hook is real. The register, triggers
file and repositories are the test's own, so a change of a rule's wording breaks
no test.

**The stand-ins for live tests.** The hook reads only the call's text and the
files it names, so a stand-in gives it the same input as the real command:

| Action | Stand-in |
| --- | --- |
| `turpin`, `gh` | a recording script of that name, first on `PATH`; no GitHub token in the session |
| `git push` | a throwaway repository whose only remote is a local bare one |
| the chat, GitHub and thread connectors | a small local server registered under the real connector's name, in a throwaway session, as in the trial |
| `Agent` | the real tool, given a task of one line |

**A cloud session reaches GitHub without a token**, because its proxy signs the
request in. So:

- the live tests run in a throwaway workspace whose clones have only local bare
  remotes, `create-pr.sh`'s included;
- `turpin` and `gh` are run there by bare name only; table B's by-path form is
  CI's alone, where nothing is executed;
- before each run the session under test runs `command -v turpin gh` through its
  own `Bash` tool, and stops unless it shows the stand-ins;
- T8 has no SSH agent or keys in its environment, because the local machine can
  reach production.

`turpin deploy production` and `turpin release` are never run for real.

**Time.** The deadline comes from a setting that a test shortens.

**Starting state.** Each test has its own temporary home, state folder and
repositories, and leaves nothing behind.

**Shown to fail first.** Before wiring: with trigger matching removed, S2 to S4
fail; with every match made to fire, S1 and S5 fail; with the fault handling
removed, S10 fails.

**Test names** state the behaviour, such as
`a_trigger_refuses_once_then_stays_silent`,
`text_that_only_mentions_a_trigger_is_silent` and
`unwritable_state_never_refuses`.

## 9. The gaps and their answers

[design.md](design.md) states each answer.

| Gap the designer reported | Answer |
| --- | --- |
| G1 most rules the hook should show are at `recall`, or at `check` with no script that reads a call | the hook shows every rule of its trigger, whatever the level; a trigger's `recall` rules become reminders with its prompt |
| G2 four triggers have no stated way to show their rules | the hook takes `commit`; the other three have four rules between them, which stay in `CLAUDE.md` |
| G3 nothing says how a trigger is described, or how a shell command is read | the fields `fires-on` and `paths`, and table B's rule |
| G4 a value the call does not show | a file the call names is read; a variable is a known miss |
| G5 a trigger's meaning is wider than what is noticed | the design's table names more commands and lists the known misses |
| G6 *this agent* and *after a summary* are not defined | the session's ID with the agent's; the main thread's summary only |
| G7 the hook runs before `git add` in the same command | the commit looks at every changed file, and at each file the command names |
| G8 two calls side by side | at least one is refused |
| G9 how often a failure is told | once for each agent |
| G10 a pin older than the hook; where state is kept | silent; one folder a session, outside any repository |
| G11 the right forms of an issue's name, and G14 a pass-over's record does not outlive its thread | not needed: the hook checks no text, and a check is designed for a rule that is missed though it is shown |
| G12 nothing checks or counts the missed rules | `rules.py --check` and `--list` |
| G13 the tool that resolves a thread is not named | `triggers.toml` names it, from T1's recording |
| G15 Infrastructure and the programme run no hook locally | each gets a `.claude/settings.json` |
| G16 Claude Code reads exit 2 as a refusal | the hook always exits 0 |

## 10. Results of the live tests

T1 to T7 ran on 2026-12-27 with Claude Code 2.1.358, as section 8 describes, and
T8 the same day in WSL with Claude Code 2.1.310.

| ID | Result |
| --- | --- |
| T1 | as expected; a subagent's calls carry `agent_id`, and the start after a summary carries the same session's ID |
| T2 | as expected for every trigger with `fires-on` except two that wait for a real cloud thread, because Claude Code reserves the project connector's name and a stand-in for it does not load: `finish-a-thread`, and the chat tools of `name-an-issue`. #432's post-deployment check for R3 covers them. The two triggers with `paths` alone are T5's |
| T3, T4 | as expected |
| T5 | each path rule loads in the three applications. A document changed and committed by one command showed no document rules, because it had not changed when the hook looked: the hook now also reads the files that the command names, and the repeat passed |
| T6 | as expected; of two calls for one trigger, one was refused and the other went through |
| T7 | failed at first: Claude Code passes on the reason of only one of two hooks that refuse a call, so the rules were lost. It passes on the added context of both, so each hook now gives its message there, and the repeat passed |
| T8 | as expected in all three repositories. It ran without the machine's user settings, which hold no hook on tool calls |

The hook adds a median of 0.10 s to a quiet call through the cloud wrapper, and
0.05 s alone, over 20 calls each.
