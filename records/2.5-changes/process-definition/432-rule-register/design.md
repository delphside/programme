# 432 Rule register: each rule reaches Claude when it applies

The design of
[delphside/programme#432](https://github.com/delphside/programme/issues/432)
*Rule register: each rule reaches Claude when it applies*, whose requirements
R1 to R11, decisions, test approach and deliveries are in its body.

## What is wrong today

- **Rules are forgotten.** Seven forgotten rules were replayed on 2026-12-23
  (`P-13` in [2.7](../../../2.7-improvement-registers.md#the-problem-register)).
  Of the 84 rules in `CLAUDE.md`, 41 rest on Claude recalling them, and 35 of
  those apply only at a particular time.
- **Two places claim to own the rules.** `CLAUDE.md` opens "This page owns the
  rules", from 2026-09-01.
  [1.5 *One fact, one home*](../../../../docs/1.5-writing-documents.md#one-fact-one-home)
  says the numbered documents are complete on their own, and `CLAUDE.md` holds
  only what they also hold.
- **Practice follows neither.** A search on 2026-12-27 for each rule's opening
  words, or a link from the rule to a numbered document, found neither for 34
  of the 84. In the other direction, 1.5 sends its reader to `CLAUDE.md` for
  how an issue is cited.
- **The same rule is written by hand in several places**, so the copies drift.
  Documents that disagree were 32% of the faults that reviews missed.

## The model

**The register is the master, and every other statement of a rule is derived
from it** (owner, 2026-12-27).

```mermaid
flowchart LR
  R["<i>Rules</i><br/>[TOML file, master]<br/>wording · trigger · level"]
  T["<i>Triggers</i><br/>[TOML file, master]<br/>when a rule applies, and<br/>what notices it"]
  G["<i>rules.py</i><br/>[generator and check]"]
  D["<i>Numbered documents</i><br/>[rule blocks]<br/>each rule at its home section"]
  C["<i>CLAUDE.md</i><br/>[rule block]<br/>the rules that always apply"]
  S["<i>Skills</i><br/>[rule blocks]<br/>the rules of a process step"]
  P["<i>Path rules</i><br/>[generated files]<br/>the rules of a kind of file"]
  H["<i>Rule hook</i><br/>[Claude Code hook]<br/>the rules of a tool call"]
  M["<i>Missed rules</i><br/>[CSV record]"]
  R --> G
  T --> G
  G --> D
  G --> C
  G --> S
  G --> P
  R --> H
  T --> H
  M -- "the weekly review moves<br/>a level or a trigger" --> R
```

| Asset | Holds |
| --- | --- |
| `config/rules/rules.toml` | one entry per rule, the master |
| `config/rules/triggers.toml` | one entry per trigger; the only file, with the hook and the generator, that knows Claude Code |
| `scripts/docs/rules.py` | `--check` and `--write`, as `board-vocabulary.py` does for 1.6's table |
| `.claude/hooks/rule-hook.py` | shows a trigger's rules before the tool call that fires it |
| `records/2.9-missed-rules.csv` | one row each time an agreed rule was missed |

### A rule

```toml
[cite-with-title]
rule = "Name an issue or pull request by its number and its title: `owner/repo#N *title*`."
cases = [
  "A commit body writes `#N \"title\"`.",
  "A `Refs #N` trailer takes no title.",
]
when = "name-an-issue"
level = "check"
enforced-by = ["scripts/board/cite.py"]   # an example: no such script exists yet
agreed = 2026-11-16
```

| Field | Rule |
| --- | --- |
| the ID | names what the rule asks; fixed once merged; after the rule is retired, no other rule takes it |
| `rule` | one sentence, the whole of what is asked |
| `cases` | optional: the exceptions and particular forms, one sentence each |
| `when` | the ID of one trigger, or a list where the rule applies at several |
| `level` | its enforcement level, below |
| `enforced-by` | each check or gate, a list of names; present for those two levels only |
| `agreed` | the day the owner agreed the present meaning; left out where it is not recorded |
| `replaces` | optional: the IDs of the rules this one replaces, which the same commit removes (R9) |

*Enforcement level* is the Business Motivation Model's term. The levels are:

| Level | What happens | Used where |
| --- | --- | --- |
| recall | the rule is in `CLAUDE.md`, read at every start | the rule always applies, or nothing notices its trigger |
| reminder | the rule is shown when its trigger fires | judgement is needed to follow it |
| check | a script looks and says what is wrong, and a person or Claude decides | a script can tell, and could be mistaken |
| gate | a script refuses until it is right | a script can tell for certain, or the harm is hard to undo |

### A trigger

**A trigger is noticed by software where software can see it**, and by Claude
only where it cannot. A trigger that is a step of the process is a skill, which
already holds the step's procedure (the owner's comparison, 2026-12-27): its
rules are filled into the skill from the register, beside the procedure. The
skill's `description`, which tells Claude when to use it, is filled from the
trigger's own entry, so the register stays the master of both (owner,
2026-12-27).
Claude decides whether to load a skill, so a skill is forgotten as a rule is;
the hook therefore names the skill when it sees the step begin.

**The hook shows every rule of the trigger that fired, whatever its level.** A
check or a gate looks at the result as well. When a trigger gains a prompt, its
`recall` rules become reminders in the same commit, and `rules.py --check`
refuses a `recall` rule whose trigger has one.

The register's 98 rules fall under 19 triggers:

| Trigger | Rules | What notices it | How the rules are shown |
| --- | --- | --- | --- |
| always | 8 | the start of a session | `CLAUDE.md` |
| ask the owner | 1 | nothing: an ask is written as any message is | `CLAUDE.md` |
| run a programme tool | 2 | the session's start, for a pin that is behind | `CLAUDE.md`, beside the pin's line |
| weekly review | 1 | nothing: it is one activity a week | `CLAUDE.md` |
| write a document | 10 | opening a matching file; `git commit` with a changed one | path rule; hook, naming the change-a-document skill |
| write a test or a check | 3 | the same | the same, with no skill |
| name an issue | 1 | the chat tool, and each way below of writing an issue, a pull request or a comment | hook |
| raise or edit an issue | 6 | `gh issue create` or `edit`, `gh api` writing an issue, the GitHub connector's equivalent | hook, naming the triage skill |
| record a decision | 6 | the same, with the type `Decision` | hook, naming the triage skill |
| plan a project | 11 | the same, with the type `Project` | hook, naming the raise-project skill |
| set a field or a milestone | 8 | `gh api` writing either, a milestone itself included | hook, and `board-check.py` |
| design a project | 3 | the same, with the value `Design and Test Approach` | hook |
| branch or push | 7 | a new branch (`git switch -c`, `git checkout -b`, `git branch`, `git worktree add -b`), `git merge`, `git pull`, `git push` | hook |
| commit | 5 | `git commit` | hook; the git hooks still refuse, where an application has them |
| open or land a pull request | 7 | `gh pr create` or `merge`, `gh api` creating or merging one, `create-pr.sh`, the GitHub connector's equivalent | hook |
| ship a change | 13 | `turpin build`, `turpin deploy`, or the value `Deployment` | hook, naming the ship-a-change skill |
| change or read production | 3 | `turpin deploy production`, `turpin release`, `turpin rollback`, any `ssh` or `scp` | hook |
| launch an agent | 2 | the `Agent` tool | hook |
| finish a thread | 1 | the tool that resolves the thread; locally, nothing | hook |

**A trigger's entry in `triggers.toml` says what fires it**, in two optional
lists:

| Field | Holds |
| --- | --- |
| `fires-on` | the calls that fire it. Each entry is a pattern for a `tool`'s name or a shell `command`'s words, or names another `trigger` that the call fires; with `holds`, the call must also hold a value, in each form it is written: `type=Project`, `--type Project` and `"type": "Project"` |
| `paths` | the files whose opening loads its path rule, and whose change `git commit` looks for |

**A command's words count where the shell would run them**: at the start of a
line, after `;`, `&&`, `|`, `(` or `<(`, and behind a
variable's setting or a word that runs what follows, such as `env`, `sudo`,
`timeout`, `nice`, `xargs` or `bash` with a script's name. Words in quotes, a comment or a heredoc are only
mentioned, and stay silent. A value counts anywhere in the call that fired, and
in the file that its `--input` or `@FILE` names.

**A false alarm costs one repeated call, and a miss costs a forgotten rule**,
so the patterns need not cover every form of shell. Known misses, each let
through in silence: a command inside `bash -c` or a script, a value held in a
variable, a state set by GraphQL (which sends an option's ID, so only the
trigger for setting a field fires) and a change to production by a tool of its
own.

### A rule block

A document, a skill or `CLAUDE.md` holds a rule between two comments, which
GitHub does not show:

```markdown
<!-- rule: cite-with-title -->
**Name an issue or pull request by its number and its title: `owner/repo#N *title*`.**
<!-- /rule -->
```

- **Each rule has one home**: the one numbered document holding its `rule:`
  block. The section is found from the block, so the register holds no link to
  go stale.
- `<!-- rules when: plan-a-project -->` fills in every rule of a trigger, each
  with a link to its home. `CLAUDE.md` and the skills use this form.
- **The text round a block is the document's own**: the procedure, the reason,
  the example. A document stays complete to read, and an edit inside a block is
  refused by the check.

`rules.py --check` runs in `check-docs.sh`, so in CI, and refuses:

- a rule with a missing field, an unknown trigger or level, or no home;
- a rule with two homes, or a block naming an unknown rule;
- a check or gate whose `enforced-by` names nothing the code defines;
- a block or a generated file that differs from the register;
- a rule that would reach Claude nowhere, such as a `recall` rule that
  `CLAUDE.md` does not show, or a skill's trigger whose skill has no block for
  it;
- a `recall` rule whose trigger has a prompt, and a trigger whose pattern
  cannot be read;
- a row of the missed rules with an unknown rule or level, or a value of
  `shown` or a date that is not one;
- a retired ID used again for another rule (a revert restores the same one),
  read from the file's git history, which CI therefore fetches whole; a history
  cut short is refused too;
- a register or triggers file that is missing or cannot be read, and a block
  with no closing comment.

## What Claude sees

**The rule hook refuses once, so the rule is read before the act.** The trial
on 2026-12-23 showed it: a refusal, its added context included, is read
before the call is made again, where other hook text arrives after the call.

1. The hook finds the triggers that the tool call fires. With none, it lets the
   call through and says nothing.
2. Where this agent has not yet been shown one of them, the hook refuses the
   call. The one refusal carries the rules of each trigger not yet shown, names
   its skill and says that the same call will now go through. Claude Code shows
   only the head of a hook's output over about 10,000 characters, so rules
   beyond 8,000 wait for the repeat, which is refused with them.
3. Every later call that fires only triggers already shown goes through in
   silence, whatever its text.
4. After Claude Code summarises the main thread's session, its triggers are due
   again, because the earlier rules may have gone with the summarised text.

An *agent* is the main thread or one subagent, told apart by the session's ID
with the agent's: neither reads what another was shown. A resumed session keeps
what it was shown, and a cleared one starts afresh.

**`git commit` is the second chance for a path rule**, because a file changed
by a shell command loads none, as the trial found. The hook looks at every
changed file in the repository the command names, staged or not, since
`git add` may be in the same command, and at every file the command itself
names, since it may change one before it commits. A session that loaded the
path rule as well sees those rules twice, at most once each.

**Calls made side by side**: at least one is refused with the rules, and the
other may go through. Where `comment-check.sh` refuses the same call, Claude
Code passes on the reason of one hook and the added context of both, so each
hook gives what it has to say as added context.

**The hook judges no text.** A rule missed again though its reminder is shown
moves up to a check, which is designed then for that rule (*Keeping it
current*).

`CLAUDE.md` becomes the rules that always apply, how the prompts work and
*Where the detail is*. The lifecycle and route tables move to
[1.2](../../../../docs/1.2-change-lifecycle.md), whose subject they are.

### Where the prompts run

| Session | Hook | Path rules |
| --- | --- | --- |
| cloud thread | user-level settings, written by `.claude/cloud-environment-setup.sh` | each application's `.claude/rules`, a link into `programme/` |
| local session | the application's `.claude/settings.json` | the same link |

- **The owner pastes the setup script once.** Its new entries send every shell,
  agent and connector call, and the session's start after a summary, to the
  hook, which reads `triggers.toml`, so a later trigger needs no paste.
- **The rules read are those of the application's pin**, as for the other hooks
  ([1.1](../../../../docs/1.1-programme-tooling.md#two-kinds-of-tooling)). A
  rule change plans its pin moves, so it reaches each application the same day.
  A pin older than the hook is silent, as Dark Portal's is until its first
  release: for this hook, the setup script's wrapper does not fall back to
  another application's.
- **A local session of Infrastructure or of the programme** gets a
  `.claude/settings.json` in this delivery, as neither has one.
- Advent of Code and Sudoku have no `programme/` submodule. A cloud thread's
  hook covers them; a local session there has the rules of their own
  `CLAUDE.md`.
- A cloud thread loads `CLAUDE.md` once for each of the three applications that
  import it, and once from the programme's own checkout. At its new size that costs little, and it keeps a local
  session working with no user-level set-up. R7 is reworded to match.

## Keeping it current

**A rule is added or changed only in the register.** The owner agrees the
wording in the chat, and the thread that agreed it opens the pull request in
the same turn (R6). The cases a new rule must answer are still listed first
([1.1 *How a review runs*](../../../../docs/1.1-programme-tooling.md#how-a-review-runs)).

**The weekly review curates it** (owner, 2026-12-23), as a part of the
`weekly-digest` activity:

1. A thread that finds a rule missed notes it in the week's draft, with the
   rule's ID, as
   [1.11](../../../../docs/1.11-continual-improvement.md#rules-that-were-missed)
   asks.
2. The review adds each note to `records/2.9-missed-rules.csv`: the date, the
   rule, its level then, whether it had been shown (`yes`, `no` or `unknown`),
   who noticed and where. The thread that notes the miss says whether it was
   shown, because the hook's state goes with its container. `P-13` links to the
   file.
3. A rule missed twice at its present level is moved. The row records what was
   done, so the count starts again:
   - a recall rule becomes a reminder;
   - a reminder missed though it was shown becomes a check, whose tests go to
     the test manager before it is built; where no script can tell, its wording
     changes instead;
   - a reminder that was not shown gets a better trigger;
   - a gate that was missed is a defect in the gate.
   `rules.py --list` shows the count beside each rule.
4. A rule that no longer earns its place is proposed for retirement.
5. A forgotten rule that has no entry is given one.

Moving a level or a trigger is Claude's; a change of meaning, a new rule and a
retirement are the owner's to agree.

## Moving today's rules

**A rule keeps its meaning when it moves.** For each rule, the wordings in
`CLAUDE.md`, its document and any skill are laid side by side:

- the same meaning: Claude writes one wording and derives the rest;
- a different meaning: Claude reads the history for how they came apart. Where
  it shows which is current, that one is taken. Where it does not, the owner
  decides, in the chat, a few at a time.

Material that is a table or a procedure stays in its document. The rule points
to it by being beside it.

**`CLAUDE.md` is cut last.** It is first generated whole, holding every rule;
a rule leaves it only once its trigger has been seen to work.

## Non-functional design

- **Capacity.** The hook adds about 0.1 s to a tool call, as `comment-check.sh`
  does. `CLAUDE.md` falls from 26 KB, loaded four times in a cloud
  thread, to an expected 5 KB. Each reminder costs one repeated call, once a
  session.
- **Failure.** A hook that fails, or finds no register, lets the call through
  and says so, once for each agent; it says so again only where it cannot write
  its state. It always exits 0 and gives its decision as JSON, because Claude
  Code reads a hook's exit 2 as a refusal. A gate runs in git or CI, where a
  failure refuses.
- **Limits and timeouts.** The hook stops itself after 5 s and lets the call
  through, inside the 10 s that Claude Code allows it. It makes no network call.
- **Secrets and access.** None: it reads the tool call, a file the call names,
  the register and the repository's list of changed files. Its state, a private
  folder for each session outside any repository, holds one empty file for each
  trigger an agent has been shown, and no text from the call. Calls made side by
  side therefore cannot lose each other's mark.

## The later parts

- **R10, facts and procedures.** The review procedure in 1.1 is the first to
  take the form: each step has who, when, what it needs and what happens if it
  fails, and the check refuses a step with a field missing. It follows the
  rules, because it uses the same blocks.
- **R8, the section index.** It is measured first: the tokens, searches and
  right answers for ten process questions, with and without it.

## What was rejected

- **Documents own the wording and the register points to them.** The hooks,
  the skills and `CLAUDE.md` would then hold hand-made copies.
- **Documents cite a rule by its ID alone.** A reader would follow a link to
  learn what the rule says.
- **A check of the call's text in the hook, from the start.** It would need a
  window for a repeated call, a record of each pass-over that outlives the
  thread, and an answer for every right form of a rule. A reminder may be
  enough, and the count of missed rules shows where it is not.
- **Telling the hook which path rules have loaded.** It would save one repeat a
  session, at the cost of a further event to wire and test.
- **One skill for every trigger.** Claude chooses whether to load a skill, so a
  trigger that software can see would lose its certainty.
- **Rules at user level on the owner's machine.** They would load in his work
  outside the programme.
