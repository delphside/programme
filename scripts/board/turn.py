"""R1: what needs the owner.

Owner's purpose, from `reports.md`: *"The owner never has to scan the board to
find what is waiting on him. Everything else is Claude's to find and move."*

So this answers one question per issue — **is the next move the owner's?** — and
says nothing about anything else. A report that also lists what is going well
is a report that gets skimmed, and then the one line that mattered is missed.

**Whose turn is a derived fact, read from the sources of one table**
(`SOURCES`, in the order `Waiting on` uses; design.md of #303, *The model*):

| source | how it is read |
| --- | --- |
| a decision asked of him | `Decision State` is one the owner holds (`model.DECISION_TURNS`) |
| a pull request awaiting review | `PR State` is `Awaiting review`; shown on each issue it `Refs` or `Delivers` |
| an owner recurrence | its date has come |
| an unticked **owner** box | due by `DUE_AT`, and only once every box before it in its section is ticked |
| an unanswered **owner** row of the post-deployment checks | the row's check starts `**owner:**` and its last cell is empty |
| a state the owner holds | a Ticket state the flow table gives him, or a Requirement at `Triage` with no workstream |
| a comment marked `**For the owner:**` | no comment of his follows it |

Each is read into one `Waiting`, and the sweep, `board-actions.py` and the
digest all read them here. The sweep and `board-actions.py` read all seven. The
digest makes no call per issue, so it reads only what an issue shows by itself:
no post-deployment row (its age is a call), no marked comment, no pull request
naming an issue, and no thread `Hold`.

**The fourth source was underivable until 2026-09-18.** Bodies used `- [ ]` for
work of every kind and nothing distinguished a box the owner must tick from one
Claude must, so R1 printed the gap under every run rather than pretending the
absence of a signal was the absence of work. Owner: *"Label Checkboxes
consistently as Claude or owner so the tools can differentiate."* Now they do,
and what remains reportable is a box with **no** label — which this still
refuses to guess at, on the same rule as `obligations.py`: something nothing can
evidence must not read as *nothing to do*.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Sequence

from .sources import FOOTER
from .model import (
    CLAUDE,
    OWNER,
    RELEASE_CHECK,
    REVIEW_DUE_DAYS,
    ROLE_OWNER,
    TURN,
    TURN_HOLD,
    TURN_OWNER,
    Box,
    Comment,
    Decision,
    Issue,
    ParentProject,
    Recurring,
    PullRequest,
    Requirement,
    StandaloneProject,
    Ticket,
    WorkPackage,
    classify,
    flow_row,
)
from . import repo
from .sources import Snapshot, Unavailable, step_ages, token_days_left
from .vocabulary import (
    WORKSTREAM, TKT_WAITING_ON_SENDER, REQ_TRIAGE,
    DEC_ASKED, PROJ_CLOSEDOWN, PROJ_DEPLOYMENT, PROJ_DESIGN,
    PROJ_POST_DEPLOYMENT, PROJ_USER_TESTING, PR_AWAITING_REVIEW,
    PR_CHANGES_REQUESTED)

DELIVERING = (WorkPackage, StandaloneProject)

# **A box is not waiting until it is due.** Labelling every checkbox made 126
# of them visible, and listing all the owner's at once turned R1 into a list of
# everything that will ever need him -- which is the report that gets skimmed,
# and then the one line that mattered is missed.
#
# So a box counts when its issue has reached a step where the owner acts. A
# Requirement never qualifies: its `What would show it works` boxes describe
# evidence a future delivery will produce, not work waiting on anybody today.
DUE_AT: dict[str, tuple[str, ...]] = {
    ParentProject.__name__: (PROJ_USER_TESTING, PROJ_DEPLOYMENT, PROJ_POST_DEPLOYMENT,
                      PROJ_CLOSEDOWN),
    WorkPackage.__name__: (PROJ_USER_TESTING, PROJ_DEPLOYMENT, PROJ_POST_DEPLOYMENT,
                    PROJ_CLOSEDOWN),
    StandaloneProject.__name__: (PROJ_USER_TESTING, PROJ_DEPLOYMENT, PROJ_POST_DEPLOYMENT,
                          PROJ_CLOSEDOWN),
    Decision.__name__: (DEC_ASKED,),
    PullRequest.__name__: (PR_AWAITING_REVIEW, PR_CHANGES_REQUESTED),
    Requirement.__name__: (),
}


# **One step is due in part, not in whole.** At `Design and Test Approach` most
# of a project's boxes are future evidence -- the test approach describes what a
# delivery will produce, and listing it now is the flood `DUE_AT` exists to
# stop. A box under `Design` is the opposite: a question asked today, of
# somebody who is here today. #291's two design questions were written on
# 2026-09-21 and sat in *not yet due* the moment they were written, which is the
# one place this report must not put a question.
DUE_SECTIONS: dict[str, tuple[str, ...]] = {
    PROJ_DESIGN: ("Design",),
}

# **The mirror case, found 2026-09-23.** `DUE_SECTIONS` makes a box due
# *earlier* than the whole-issue default -- a Design question asked while
# still at Design. A post-deployment check needs the opposite correction: it
# must not be due as *early* as `DUE_AT`'s default says. `DUE_AT` opens at
# `Deployment`, which is right for a test-approach box and wrong for one
# asking whether the benefit arrived in production -- #399 sat at
# `Deployment`, not yet released, and its check *"a database failure tells a
# caller something it can act on"* was already being asked. The owner
# noticed; nothing else would have.
POST_DEPLOYMENT_HEADING = "Post-deployment checks against requirements"
POST_DEPLOYMENT_DUE_AT = (PROJ_POST_DEPLOYMENT, PROJ_CLOSEDOWN)

PROJECTS = (ParentProject.__name__, WorkPackage.__name__, StandaloneProject.__name__)


# **A recurrence is due on its date, whatever phase its issue is in.** #291 R2.
# `DUE_AT` gates *checkboxes*, because a box written at design describes work a
# later step will do. A date does not describe anything -- it is the statement
# that this comes round again, and a review that falls due while its project
# sits at `Design and Test Approach` is due then, not when the project moves.
def due_recurrences(issue: Issue, who: str, today: date) -> list[Recurring]:
    return [r for r in issue.recurrences
            if r.who == who and r.overdue_by(today) >= 0]


def boxes_are_due(issue: Issue) -> bool:
    return issue.step in DUE_AT.get(issue.kind, ())


def _heads(issue: Issue) -> list:
    """The box that heads each section's unticked boxes: a box is due only once
    every earlier box in its section is ticked (design.md of #303, F1), so the
    first unticked box of a section is the only one that can be."""
    seen: set[int] = set()
    out = []
    for placed in issue.placed_boxes():
        if placed.box.ticked or placed.section in seen:
            continue
        seen.add(placed.section)
        out.append(placed)
    return out


def due_boxes(issue: Issue, who: str) -> list[Box]:
    """The boxes of `who`'s that are waiting now rather than eventually.

    Whole-step first, then the part-step above. A step in neither owes
    nothing: that is `DUE_AT`'s judgement and this does not soften it. Within
    a due step a box behind an unticked box of its section is not due (F1).
    """
    heads = [p for p in _heads(issue) if p.box.who == who]
    if boxes_are_due(issue):
        if issue.kind in PROJECTS and issue.step not in POST_DEPLOYMENT_DUE_AT:
            heads = [p for p in heads if not _within(p, POST_DEPLOYMENT_HEADING)]
        return [p.box for p in heads]
    if issue.kind in PROJECTS and issue.step in DUE_SECTIONS:
        return [p.box for p in heads
                if any(_within(p, heading) for heading in DUE_SECTIONS[issue.step])]
    return []


def _within(placed, heading: str) -> bool:
    wanted = heading.strip().lower().rstrip(":")
    for name in placed.path:
        got = name.strip().lower().rstrip(":")
        if got == wanted or got.startswith(wanted + " "):
            return True
    return False

UNLABELLED = (
    "a checkbox with no owner",
    "An unticked box labelled neither **owner** nor **Claude** is waiting on "
    "nobody. It is counted, never assigned: guessing from the heading is the "
    "inference the label exists to replace.",
)


@dataclass(frozen=True)
class Waiting:
    """One thing the owner has to do: the item, the source it comes from, what
    is asked and since when (design.md of #303, *The simple core*)."""

    issue: Issue
    asked: str
    source: str
    days: float | None = None
    dated: bool = False
    # Some work is not owed until it has sat a while. A post-deployment review
    # is due after seven days, not the moment the deploy lands.
    due_after: float = 0.0
    # Since when it has been asked, where the source knows.
    since: datetime | None = None
    # How many other records are due on the same item.
    more: int = 0
    # What a list of actions says where it is not `asked`: a decision's `asked`
    # is its title, which the list already names.
    said: str = ""

    @property
    def shown(self) -> str:
        """What a list says for it: a box's text is cut at `LIST_WIDTH`, which
        `Waiting on` is not."""
        text = self.said or self.asked
        return text[:LIST_WIDTH] if self.source == "checkbox" else text

    @property
    def age(self) -> float:
        return self.days if self.days is not None else (self.issue.quiet_days or 0.0)

    @property
    def line(self) -> str:
        days = self.age
        if days < 1:
            age = "today"
        else:
            # `waiting` is the real thing: the timeline says when the field
            # reached this value. `quiet` is the fallback and a weaker claim --
            # last activity of any kind, which a comment resets. Naming them
            # differently is what stops the weaker one being read as the
            # stronger.
            age = f"{int(days)}d {'waiting' if self.dated else 'quiet'}"
        more = f" (+{self.more} more)" if self.more else ""
        return (f"#{self.issue.number} {self.issue.title}  —  "
                f"{self.shown}{more}  ({age})")


# How much of a box's text a list shows.
LIST_WIDTH = 60
# The longest `Waiting on` may be, its `(+N more)` suffix included. An estimate
# of the view's column at its default width, which #303's UA1 checks.
WAITING_ON_LIMIT = 120
# A post-deployment row is owed this long after the item reached
# `Post-deployment`.
ROW_DUE_DAYS = 7


def _none() -> None:
    return None


def _no() -> bool:
    return False


def _no_numbers() -> Sequence[int]:
    return ()


def _no_comments() -> Sequence[Comment]:
    return ()


@dataclass(frozen=True)
class Facts:
    """What the sources read beyond the issue itself. The reads that cost a
    call are functions, made only where a source needs them, and may raise
    `Unavailable`: the source then fails alone (`waiting_on_owner`)."""

    today: date = field(default_factory=date.today)
    now: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    owner: str = ""
    # When the item reached the state it is in.
    since: Callable[[], datetime | None] = _none
    # A valid `Hold` applies, so the item is not the owner's to move
    # (`flow.judge_issue` works it out; the list asks it of the sweep's judgement).
    held: Callable[[], bool] = _no

    # The numbers of the pull requests awaiting review that name the item.
    pulls: Callable[[], Sequence[int]] = _no_numbers
    comments: Callable[[], Sequence[Comment]] = _no_comments
    # When the release a `Release Check` package waited for closed, else None.
    release_closed: Callable[[], datetime | None] = _none


# --------------------------------------------------------------------------
# the sources, in the order `Waiting on` uses
# --------------------------------------------------------------------------


def _decision(issue: Issue, facts: Facts) -> list[Waiting]:
    if isinstance(issue, Decision) and issue.turn and issue.turn[0] == OWNER:
        return [Waiting(issue, issue.title, "decision", said=issue.turn[1])]
    return []


def _review(issue: Issue, facts: Facts) -> list[Waiting]:
    if isinstance(issue, PullRequest):
        row = flow_row(issue)
        if row is not None and row.role == ROLE_OWNER:
            return [Waiting(issue, f"review PR #{issue.number}", "pull request",
                            said=row.owes)]
        return []
    return [Waiting(issue, f"review PR #{n}", "pull request") for n in facts.pulls()]


def _recurrence(issue: Issue, facts: Facts) -> list[Waiting]:
    due = sorted(due_recurrences(issue, OWNER, facts.today), key=lambda r: r.due)
    return [Waiting(issue, r.text, "recurrence",
                    days=float(r.overdue_by(facts.today)), dated=True) for r in due]


def _box(issue: Issue, facts: Facts) -> list[Waiting]:
    return [Waiting(issue, box.text, "checkbox") for box in due_boxes(issue, OWNER)]


def _row(issue: Issue, facts: Facts) -> list[Waiting]:
    if issue.kind not in PROJECTS or issue.step not in POST_DEPLOYMENT_DUE_AT:
        return []
    rows = issue.owner_rows(POST_DEPLOYMENT_HEADING)
    if not rows:
        return []
    if issue.step == PROJ_POST_DEPLOYMENT:
        if RELEASE_CHECK in issue.labels:
            since = facts.release_closed()
            if since is None or facts.now < since:
                return []
        else:
            since = facts.since()
            if since is None or facts.now < since + timedelta(days=ROW_DUE_DAYS):
                return []
    else:
        # At `Project Closedown` the item passed `Post-deployment` earlier, and
        # a check still unanswered is what stops it closing.
        since = facts.since()
    return [Waiting(issue, f"{requirement}: {check}", "post-deployment", since=since)
            for requirement, check in rows]


def _state(issue: Issue, facts: Facts) -> list[Waiting]:
    waiting = None
    if isinstance(issue, Ticket):
        row = flow_row(issue)
        if row is not None and row.role == ROLE_OWNER and issue.step != TKT_WAITING_ON_SENDER:
            waiting = Waiting(issue, row.owes, "state")
    if (isinstance(issue, Requirement) and issue.step == REQ_TRIAGE
            and not issue.field(WORKSTREAM)):
        waiting = Waiting(issue, "comment first: triage", "state")
    # Asked last: a `Hold` is judged only for an item that would otherwise wait.
    return [waiting] if waiting is not None and not facts.held() else []


MARKER = "**For the owner:**"
_FOOTER = re.compile(FOOTER)


def _comment(issue: Issue, facts: Facts) -> list[Waiting]:
    if isinstance(issue, PullRequest):
        return []
    asked: list[str] = []
    for c in facts.comments():
        # His answer is his login's comment without the cloud session's footer: a
        # session posting through his account is neither his answer nor ignored.
        if c.author.lower() == facts.owner.lower() and not _FOOTER.search(c.body):
            asked.clear()
            continue
        first = c.body.lstrip().split("\n", 1)[0].strip()
        if first.startswith(MARKER):
            asked.append(first[len(MARKER):].strip())
    return [Waiting(issue, text or "see the comment", "comment") for text in asked]


# The order of this table is the order `Waiting on` uses.
SOURCES: tuple[tuple[str, Callable[[Issue, Facts], list[Waiting]]], ...] = (
    ("decision", _decision),
    ("pull request", _review),
    ("recurrence", _recurrence),
    ("checkbox", _box),
    ("post-deployment", _row),
    ("state", _state),
    ("comment", _comment),
)


# The sources' names in the table's order, which `Waiting on` follows.
ORDER = tuple(name for name, _ in SOURCES)


def waiting_on_owner(issue: Issue, facts: Facts | None = None,
                     failed: list[tuple[str, Unavailable]] | None = None) -> list[Waiting]:
    """Every record due on the owner for an issue, in `SOURCES`' order: one
    reading of what waits on him, which the sweep, `board-actions.py` and the
    digest all use (#303, T1).

    A source whose read fails raises `Unavailable` unless `failed` is given;
    then it is appended there as (source, error) and the other sources are
    still read, so the caller can leave what that source covers as it was."""
    facts = facts or Facts()
    found: list[Waiting] = []
    for name, read in SOURCES:
        try:
            found += read(issue, facts)
        except Unavailable as exc:
            if failed is None:
                raise
            failed.append((name, exc))
    # In the table's order, whatever order the sources were read in.
    return sorted(found, key=lambda w: ORDER.index(w.source))


def waiting_text(waits: Sequence[Waiting]) -> str | None:
    """What `Waiting on` says for the records due: the first, then `(+N more)`,
    at most `WAITING_ON_LIMIT` characters with the suffix kept inside the cap."""
    if not waits:
        return None
    suffix = f" (+{len(waits) - 1} more)" if len(waits) > 1 else ""
    text = " ".join(waits[0].asked.split())
    if len(text) + len(suffix) > WAITING_ON_LIMIT:
        text = text[:WAITING_ON_LIMIT - len(suffix) - 1].rstrip() + "…"
    return text + suffix


def waiting_on_claude(issue: Issue) -> Waiting | None:
    """The mirror of `waiting_on_owner`. Same question, other side.

    Whose turn it is has exactly two answers, and a model that can only name
    one of them leaves the other implicit -- which is how `actions.py --claude`
    came to be the only thing that could say what Claude owed, wired into a
    single hook.
    """
    if isinstance(issue, Decision) and issue.turn and issue.turn[0] == CLAUDE:
        return Waiting(issue, issue.turn[1], "decision")

    if isinstance(issue, PullRequest):
        # Every state that is not the owner's is its author's (the flow table).
        row = flow_row(issue)
        if row is not None and row.role is not None and row.role != ROLE_OWNER:
            return Waiting(issue, row.owes, "pull request")
        return None

    if (isinstance(issue, DELIVERING) and issue.step == PROJ_POST_DEPLOYMENT
            and RELEASE_CHECK not in issue.labels):
        return Waiting(issue, "post-deployment review is due — "
                              "programme/docs/templates/post-deployment-review.md",
                       "post-deployment", due_after=REVIEW_DUE_DAYS)

    recurring = due_recurrences(issue, CLAUDE, date.today())
    if recurring:
        first = min(recurring, key=lambda r: r.due)
        return Waiting(issue, first.text, "recurrence",
                       days=float(first.overdue_by(date.today())), dated=True)

    mine = due_boxes(issue, CLAUDE)
    if mine:
        return Waiting(issue, mine[0].text, "checkbox", more=len(mine) - 1)
    return None


def _owner_facts(snapshot: Snapshot, raw, dated: bool, today: date, now: datetime,
                 awaiting: dict[int, list[int]], repository) -> Facts:
    """The facts for one issue of a snapshot, which has no sweep to read them
    from: the comments, milestones and ages are read only where a source asks."""
    from . import flow, sources
    from .model import Observed

    def since() -> datetime | None:
        issue = classify(raw)
        if dated and not isinstance(issue, PullRequest):
            ages = step_ages([(raw.number, issue.step_field, issue.step or "")])
            if raw.number in ages:
                return now - timedelta(days=ages[raw.number])
        return flow.parse_time(raw.updated_at)

    def comments():
        return sources.comments_of(repository(), raw.number)

    def release_closed() -> datetime | None:
        repo = repository()
        ctx = flow.Context([], now)
        state = next((m.state for m in ctx.milestones(repo) if m.title == raw.milestone), None)
        obs = Observed(repo=repo, raw=raw, milestone_state=state)
        return flow.release_closed(obs, classify(raw), ctx, since())

    def held() -> bool:
        # A `Hold` is judged where its reasons are read, once, by the sweep's
        # own judgement of the one item (`flow.Verdict.held`).
        if raw.fields.get(TURN) != TURN_HOLD:
            return False
        sweep = flow.survey(now, only=(repository(), raw.number))
        return any(v.held for v in sweep.verdicts if v.obs.raw.number == raw.number)

    return Facts(today=today, now=now, owner=profile_owner(), since=since, held=held,
                 pulls=lambda: awaiting.get(raw.number, ()), comments=comments,
                 release_closed=release_closed)


def profile_owner() -> str:
    from . import profile
    return profile.programme_file().string("accounts.owner")


def whats_waiting(snapshot: Snapshot, dated: bool = True,
                  who: str = OWNER,
                  failed: list[tuple[str, Unavailable]] | None = None) -> list[Waiting]:
    """Longest-waiting first, because that is the only signal the board gives
    that something is stuck.

    The age comes from the timeline -- when the step field reached the value it
    holds now -- and is asked only for the handful actually waiting, not for
    the whole board. Without it the ordering falls back to last activity, which
    is a floor rather than a measure and says so in the output.

    The owner's list is one `Waiting` per item: the first record due on it,
    counting the rest in `more`. `failed` collects each (item, source) whose
    read failed; without it a failed read raises `Unavailable`.
    """
    if who == OWNER:
        found = _owner_waits(snapshot, dated, failed)
    else:
        found = [w for w in (waiting_on_claude(classify(raw)) for raw in snapshot.issues)
                 if w is not None]
    if dated and found:
        # Pull requests are not issues: `issue(number:)` on a pull request
        # number fails, and its step lives on the board rather than in the
        # issue timeline, so there is nothing to read even if it did not.
        ages = step_ages([(w.issue.number, w.issue.step_field, w.issue.step or "")
                          for w in found
                          if not isinstance(w.issue, PullRequest)])
        found = [replace(w, days=ages.get(w.issue.number), dated=w.issue.number in ages)
                 if w.days is None else w
                 for w in found]
    # Dropped only once the age is known: without a date there is nothing to
    # compare, and guessing "probably old enough" would make the report claim
    # work is owed when nothing says so.
    found = [w for w in found if not (w.due_after and w.dated and w.age < w.due_after)]
    return sorted(found, key=lambda w: (-w.age, w.issue.number))


def _owner_waits(snapshot: Snapshot, dated: bool,
                 failed: list[tuple[str, Unavailable]] | None) -> list[Waiting]:
    from . import refs, sources
    now = datetime.now(timezone.utc)
    today = now.date()
    issues = [classify(raw) for raw in snapshot.issues]
    awaiting: dict[int, list[int]] = {}
    for issue in issues:
        if isinstance(issue, PullRequest) and issue.step == PR_AWAITING_REVIEW:
            for n in refs.pull_names(issue.title, issue.body, issue.raw.head_ref):
                awaiting.setdefault(n, []).append(issue.number)
    repository = lambda: "/".join(sources._repository())
    out = []
    for issue in issues:
        facts = _owner_facts(snapshot, issue.raw, dated, today, now, awaiting, repository)
        problems: list[tuple[str, Unavailable]] = []
        waits = waiting_on_owner(issue, facts, problems if failed is not None else None)
        if failed is not None:
            failed += [(f"#{issue.number} {name}", exc) for name, exc in problems]
        if waits:
            out.append(replace(waits[0], more=len(waits) - 1))
    return out


BOLD, DIM, RESET = "\033[1m", "\033[2m", "\033[0m"


def render(snapshot: Snapshot, colour: bool = True, dated: bool = True,
           who: str = OWNER,
           failed: list[tuple[str, Unavailable]] | None = None) -> tuple[str, int]:
    """The report, and how many things are waiting. A source that could not be
    read is appended to `failed` where it is given."""
    def paint(code: str, text: str) -> str:
        return f"{code}{text}{RESET}" if colour else text

    waiting = whats_waiting(snapshot, dated=dated, who=who, failed=failed)
    subject = "you" if who == OWNER else CLAUDE
    out = []

    if waiting:
        out.append(paint(BOLD, f"{len(waiting)} waiting on {subject}"))
        out.append("")
        for w in waiting:
            out.append("  " + w.line)
    else:
        # Said plainly. Blank space is indistinguishable from a broken report.
        out.append(paint(BOLD, f"Nothing is waiting on {subject}."))
        if who == OWNER:
            out.append(paint(DIM, "  No decision is unanswered, no pull request is "
                                  "awaiting review, and no owner box, row or marked "
                                  "comment is due."))
        else:
            out.append(paint(DIM, "  No pull request is mine to move, no "
                                  "post-deployment review is due, and no checkbox "
                                  "labelled Claude is outstanding."))

    issues = [classify(raw) for raw in snapshot.issues]
    later = sum(len(i.unticked_for(who)) - len(due_boxes(i, who))
                for i in issues if not boxes_are_due(i))
    if later:
        out.append("")
        whose = "yours" if who == OWNER else "Claude's"
        out.append(paint(DIM, f"  {later} box(es) are {whose} but not yet due — "
                              "they belong to work that has not reached a step "
                              "where you act."))

    # The token is the owner's to renew and nothing else warns: GitHub emails
    # about 2FA and says nothing about this, so the first symptom would be a
    # command failing in the middle of something else. #309.
    if dated and who == OWNER:
        left = token_days_left()
        if left is not None:
            out.append("")
            line = f"  the token gh runs on expires in {left} days"
            out.append(line if left > 30 else paint(BOLD, line + " — #309"))

    # **A red main is Claude's, and this is the report that says what is his.**
    # `programme.py` already says so -- "nothing releases from a red main, and
    # it is Claude's to fix rather than the owner's" -- but it says it in the
    # status report. Somebody asking what is waiting on Claude was told nothing
    # was, which was the last of `actions.py`'s extras still outside R1.
    #
    # Still pending is not red: an absent answer must not read as a failure any
    # more than as a pass, which is `ci_red_on_main`'s own rule.
    if dated and who != OWNER:
        red = repo.ci_red_on_main()
        if red:
            out.append("")
            out.append(paint(BOLD, f"  CI is red on main: {red}"))
            out.append(paint(DIM, "  Nothing releases from a red main."))

    orphans = sum(len(i.unlabelled_boxes) for i in issues)
    if orphans:
        out.append("")
        out.append(paint(DIM, f"  not checked: {orphans} × {UNLABELLED[0]}."))
        out.append(paint(DIM, f"  {UNLABELLED[1]}"))
    return "\n".join(out), len(waiting)
