"""D54's weekly digest: the brake's two measures, what landed, what was deleted.

#382, the job spec: *"a weekly digest, one issue comment — what landed, what
was deleted, the tooling share, and anything I decided that you might have
decided differently."*

**Derived, so it cannot flatter.** The companion file's counts and lists come
from git and the board, not from memory of the week. A hand-written digest reports what its
author remembers, which is the work they are proud of; this one reports what
the repository actually shows, including a tooling share moving the wrong way.

**One page for the owner, and a companion file** (owner, 2026-12-23).
`page` starts the page Claude writes; `render` gives the companion file, which
holds everything derived.

**One part cannot be derived and is not faked.** *Anything I decided
that you might have decided differently* is a judgement about someone else's
preferences. It is on the page, which says so when it is not given, on the same rule as
`obligations.py` — something nothing can evidence must not read as *nothing to
report*, because an empty section and an unanswerable question look identical.

**The measure is the programme's docs/1.7's, not the one first proposed.** Owner, 2026-09-21:
*"The test is that we produce fewer issues and that they take less of my
time"*, and 2026-09-27, that the issues he meant are programme overhead,
`tooling` and `documentation`. So the headline is that count beside the week
before, every other type is counted with the programme's docs/1.7's reading of it, and what
GitHub reports as waiting on the owner. The tooling
share stays as an observation: its 45% figure is provisional and its horizon is
#383 finishing, not a date. Until 2026-09-27 this module still reported the
share against a 45% threshold and a 2026-10-17 date, and asked for a
confirmation the owner had already given, because the answer landed in the programme's docs/1.7
and not here.

**Deletions are counted first among equals**, because D54 says so: *"removing
tooling is as much in scope as adding it, and needs no more permission"*, and
the measure of success is the tooling share falling rather than the tooling
backlog being worked efficiently.
"""

from __future__ import annotations

import collections
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Sequence

from . import owes, profile, repo, review
from .model import classify, section
from .sources import Snapshot, earlier, stamp
from .turn import waiting_on_owner
from .vocabulary import (
    CHANGE_BUG, CHANGE_COSMETIC, CHANGE_DOCUMENTATION, CHANGE_FUNCTIONAL,
    CHANGE_NON_FUNCTIONAL, CHANGE_TOOLING, TYPE_DECISION, TYPE_OF_CHANGE,
    TYPE_PROJECT, TYPE_PULL_REQUEST)

# The programme's docs/1.7's brake: programme overhead is these two types of change. Not the
# type called `non-functional`, which is work on the application (owner,
# 2026-09-27).
OVERHEAD = (CHANGE_TOOLING, CHANGE_DOCUMENTATION)

# Every type, in the programme's docs/1.7's order and with its reading in the owner's words
# (2026-09-27), so the digest counts them all rather than only the overhead.
READINGS = (
    (CHANGE_FUNCTIONAL, "constructive"),
    (CHANGE_COSMETIC, "constructive"),
    (CHANGE_NON_FUNCTIONAL, "constructive if an enhancement"),
    (CHANGE_BUG, "poor quality overhead"),
    (CHANGE_TOOLING, "programme overhead"),
    (CHANGE_DOCUMENTATION, "programme overhead"),
    ("decision", "a choice put to you"),
    ("unset", "not categorised"),
)


def kind_of(raw) -> str:
    """An issue's `Type of change`. A Decision carries none (the programme's
    docs/1.2 §2.6), so it is counted as a decision rather than as uncategorised."""
    if kind := (raw.fields or {}).get(TYPE_OF_CHANGE):
        return kind
    return "decision" if raw.issue_type == TYPE_DECISION else "unset"


# The share when D54 was agreed, kept so the observation says where it moved
# from. Not a target.
MEASURED_AT = 55



def report_code(day: date) -> str:
    """The code a weekly digest is filed under for the ISO week `day` falls in:
    `<code>_<yyyy>_W<ww>`. A digest is programme-wide, so the code is the
    programme file's (`records.weekly_digest_code`), not an application's."""
    year, week, _ = day.isocalendar()
    return f"{profile.programme_file().string('records.weekly_digest_code')}_{year}_W{week:02d}"


def _subject_without_stamp(subject: str) -> str:
    """The subject after the commit stamp (the technical profile's
    `versions.stamp`, whose last group is the rest of the subject), or the whole
    subject when it carries none."""
    match = re.match(profile.technical().string("versions.stamp"), subject)
    return match.group(match.lastindex) if match and match.lastindex else subject


@dataclass
class Digest:
    since: str
    until: str
    # Where it stopped reading, stated in the report for the next one to start from.
    stops: "ReadTo | None" = None
    # The last report's text: a register row it does not list is new.
    last: str = ""
    landed: list[tuple[str, str]] = field(default_factory=list)
    files_deleted: list[str] = field(default_factory=list)
    lines_added: int = 0
    lines_removed: int = 0
    tooling: int = 0
    total: int = 0
    by_type: collections.Counter = field(default_factory=collections.Counter)
    closed: list[tuple[int, str]] = field(default_factory=list)
    raised: list[tuple[int, str]] = field(default_factory=list)
    window: "Window" = field(default_factory=lambda: Window())
    # The review half (the programme's docs/1.11, owner 2026-09-27): lessons collated, and the
    # two registers tracked. None means not available, which is not "none".
    lessons: list[tuple[int, str, str]] = field(default_factory=list)
    # Projects closed in the window with neither lessons nor a delegation: the
    # closedown obligation is checked only while an issue is open.
    unlessoned: list[tuple[int, str]] = field(default_factory=list)
    # Each merged pull request that holds a review (`review.py`'s record), or None
    # when the search did not answer.
    reviews: list["Reviewed"] | None = None
    # Every public merged pull request, `owner/repo#N`: a note naming one of these adds nothing.
    merged_refs: list[str] = field(default_factory=list)
    # Merged pull requests with neither rounds nor `None owed`.
    unrecorded: list[tuple[str, int, str]] | None = None
    # Merged pull requests whose section is no record `review.py` reads, with the first reason.
    unparsed: list = field(default_factory=list)
    # Merged pull requests outside the running application's repository, or None
    # when the search did not answer, and the files they removed (the pull
    # requests whose files could not be read are in `removed_unread`).
    elsewhere: list | None = field(default_factory=list)
    # Repositories whose merged pull requests could not be read.
    unread_repositories: list = field(default_factory=list)
    # Merged pull requests in private repositories, left out of the review record.
    private_unread: int = 0
    removed: dict = field(default_factory=dict)
    removed_unread: list = field(default_factory=list)
    # Merged pull requests with no record whose changed files could not be read.
    changed_unread: list = field(default_factory=list)
    problems: list[dict] = field(default_factory=list)
    initiatives: list[dict] = field(default_factory=list)

    @property
    def overhead(self) -> list[tuple[int, str]]:
        return self.window.overhead

    @property
    def overhead_before(self) -> int:
        return sum(self.window.raised_before[t] for t in OVERHEAD)
    # (reference, title, what is asked). The reference is an issue number in this
    # application's repository and `owner/name#N` in any other.
    waiting: list[tuple[int | str, str, str]] = field(default_factory=list)
    # Repositories whose pull requests could not be read: said, never read as none.
    waiting_unread: list[str] = field(default_factory=list)
    # Open pull requests waiting on the owner in a private repository, by
    # repository: counted, their titles left out of a public report.
    waiting_private: dict[str, int] = field(default_factory=dict)

    @property
    def share(self) -> int:
        return (self.tooling * 100 // self.total) if self.total else 0


_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_MOMENT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def understood(since: str) -> str:
    """A `--since` in the form the digest reads: a day, a commit's name (a tag
    or sha git knows), or a time as `stamp` writes it, UTC where it names no
    zone. "" where it is none of these."""
    if not re.match(_DAY.pattern + "($|[T ])", since):
        return since if repo._git("rev-parse", "--verify", "--quiet", f"{since}^{{commit}}").strip() else ""
    try:
        at = datetime.fromisoformat(since.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return since if _DAY.fullmatch(since) else stamp(at if at.tzinfo else at.replace(tzinfo=timezone.utc))


def resolve(since: str, main: str = "origin/main") -> str:
    """A tag, a sha, a day or a moment: either of the last two becomes the last
    commit before it, or "" where this checkout holds none.

    Resolving to a commit rather than passing `--since` keeps every part of
    the digest on the same range: `git log --since` and `git diff A..B` do not
    agree about boundaries, and two counts of the same week a few lines apart
    is the defect this repository has already hit once, in the behind-main
    count.

    Git is always given a time: it reads a day alone as that day at the current
    time of day, which moved the range with the hour of the run (#416).
    """
    if _DAY.fullmatch(since) or _MOMENT.fullmatch(since):
        last = earlier(window_start(since), seconds=1)
        return repo._git("rev-list", "-1", f"--before={last}", main).strip()
    return since


def window_start(since: str) -> str:
    """The moment the window starts, whatever `since` was given as: a day's is
    its midnight, UTC, and a tag's or sha's its commit's time."""
    if _DAY.fullmatch(since):
        return f"{since}T00:00:00Z"
    if _MOMENT.fullmatch(since):
        return since
    at = repo._git("log", "-1", "--format=%cI", since).strip()
    return stamp(datetime.fromisoformat(at.replace("Z", "+00:00"))) if at else since


@dataclass(frozen=True)
class ReadTo:
    """Where a digest stopped reading, and so where the next one starts: the
    moment, for issues and pull requests, and the running application's
    commit, for its commits. The commit is kept because one can reach `main`
    after the moment with an earlier date."""

    moment: str
    repository: str
    commit: str

    def line(self) -> str:
        return f"Read to {self.moment}, with {self.repository} at `{self.commit}`."


_READ_TO = re.compile(r"^Read to (\S+Z), with (\S+) at `([0-9a-f]+)`\.$", re.MULTILINE)


def read_to(text: str) -> ReadTo | None:
    """Where the report `text` says it stopped reading, or None where it does
    not say. Only its opening is read, so a copied line further down is not."""
    found = _READ_TO.search(text.split("\n## ", 1)[0])
    return ReadTo(*found.groups()) if found and _MOMENT.fullmatch(found[1]) else None


def report_before(reports: Path, code: str) -> Path | None:
    """The last report written before the one filed under `code`, or None. A
    draft is no report yet, and the week's own report is left out so that
    regenerating it starts where it first did."""
    family = code.rsplit("_", 2)[0]
    named = re.compile(re.escape(family) + r"_\d{4}_W\d\d")  # not the owner's page, `<code>_PAGE`
    earlier_ones = [p for p in sorted(reports.glob(f"{family}_*.md"))
                    if named.fullmatch(p.stem) and p.stem < code and DRAFT not in p.read_text()]
    return earlier_ones[-1] if earlier_ones else None


def within(at: str | None, start: str, end: str = "") -> bool:
    """Whether `at`, a GitHub time, is in the window from `start` up to but not
    including `end`; with no `end`, the window is open."""
    return (at or "") >= start and not (end and (at or "") >= end)


@dataclass
class Window:
    """Issues raised and closed in the window and the seven days before it,
    counted by `kind_of`."""

    raised: list[tuple[int, str]] = field(default_factory=list)
    overhead: list[tuple[int, str]] = field(default_factory=list)
    closed: list[tuple[int, str]] = field(default_factory=list)
    raised_by_type: collections.Counter = field(default_factory=collections.Counter)
    closed_by_type: collections.Counter = field(default_factory=collections.Counter)
    raised_before: collections.Counter = field(default_factory=collections.Counter)
    closed_before: collections.Counter = field(default_factory=collections.Counter)
    # Open at the end of the week before: raised before the window and not
    # closed by its start. Derived from the two dates, since the board only
    # says what is open now.
    open_before: collections.Counter = field(default_factory=collections.Counter)


def in_window(open_raw, closed_raw, start: str, end: str = "") -> Window:
    """What was raised and closed in the window from `start` up to `end`
    (`within`), and in the seven days before it.

    Raised whatever state it is in now: an issue raised and closed inside the
    week was still raised. Until 2026-09-27 only the open ones were counted,
    and closed was read from `updated_at`, so a comment on an old closed issue
    listed it as closed this week. Closed is counted beside raised (owner,
    2026-09-27): raised alone says what arrived, not whether it is being
    cleared.
    """
    before = earlier(start, days=7)
    w = Window()
    for raw in list(open_raw) + list(closed_raw):
        if within(raw.created_at, start, end):
            w.raised.append((raw.number, raw.title))
            w.raised_by_type[kind_of(raw)] += 1
            if kind_of(raw) in OVERHEAD:
                w.overhead.append((raw.number, raw.title))
        elif within(raw.created_at, before, start):
            w.raised_before[kind_of(raw)] += 1
    for raw in list(open_raw) + list(closed_raw):
        if (raw.created_at or "") < start and not (raw.closed_at and raw.closed_at < start):
            w.open_before[kind_of(raw)] += 1
    for raw in closed_raw:
        if within(raw.closed_at, start, end):
            w.closed.append((raw.number, raw.title))
            w.closed_by_type[kind_of(raw)] += 1
        elif within(raw.closed_at, before, start):
            w.closed_before[kind_of(raw)] += 1
    w.raised.sort(); w.overhead.sort(); w.closed.sort()
    return w


def issue_lessons(closed_raw, start: str, end: str = "") -> list[tuple[int, str, str]]:
    """The *Lessons learnt* section of every issue closed in the window."""
    out = []
    for raw in closed_raw:
        if within(raw.closed_at, start, end):
            text = section(raw.body, "Lessons learnt")
            if text:
                out.append((raw.number, raw.title, text))
    return sorted(out)


def register_rows(markdown: str, heading: str) -> list[dict]:
    """The rows of the first table under `heading`, as dicts keyed by its header
    cells in lower case, so a header's capital does not matter. The programme's
    improvement registers (records/2.7) are read this way."""
    rows, header = [], None
    for line in section(markdown, heading).splitlines():
        if not line.startswith("|"):
            if header:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
        elif not set(line.replace("|", "").strip()) <= set("-: "):
            rows.append(dict(zip(header, cells)))
    return rows


def unlessoned_projects(closed_raw, start: str, end: str = "") -> list[tuple[int, str]]:
    """Projects closed in the window with no *Lessons learnt* section and no
    `Delegated to #` statement, which the programme's docs/1.2 accepts instead."""
    return sorted((raw.number, raw.title) for raw in closed_raw
                  if within(raw.closed_at, start, end) and raw.issue_type == TYPE_PROJECT
                  and not section(raw.body, "Lessons learnt") and "Delegated to #" not in (raw.body or ""))


_SUBJECT = re.compile(r"(?:(?P<repo>[\w.-]+/[\w.-]+)|(?P<word>[A-Za-z][\w-]*)\s)?#(?P<n>\d+)(?!\d)")
_MISSING = re.compile(r"unwritten|missing|no lessons|without lessons|not written", re.IGNORECASE)


def _repositories() -> tuple[str, list[str]]:
    """This repository as `owner/name`, and the other watched repositories' names."""
    try:
        own = profile.repository_name()
        return own, [r.split("/")[-1] for r in profile.watched_repositories() if r != own]
    except (profile.ProfileError, SystemExit, KeyError):
        return "", []


def lessons_in_notes(notes: str, numbers, repository: str, others=()) -> set[int]:
    """Those of `numbers` (issues of `repository`, `owner/name`) whose lessons are
    in the week's notes (docs/1.11). A record of `note_records` is about the
    first issue its first line names: `#N` or `repository#N`, not
    `owner/other#N` and not `<other repository's name> #N` (`others` lists those
    names). It is that issue's lessons when "lesson" is in the record or in the
    heading above it, and its opening sentence does not say they are missing
    (`unwritten`, `missing`, `no lessons`, `without lessons`, `not written`): W45's
    "#407 and #427 sat ... with their lessons unwritten" is not a lesson. An issue
    named only further down is not the subject: W44's note on #520 says "since
    #516"."""
    others = {o.lower() for o in others}
    found, sections, current, head = set(), [], [], ""
    for line in (notes or "").splitlines():
        if line.startswith("#"):
            sections.append((head, "\n".join(current)))
            current, head = [], line
        else:
            current.append(line)
    sections.append((head, "\n".join(current)))
    for head, body in sections:
        for record in note_records(body):
            if "lesson" not in (head + "\n" + record).lower():
                continue
            first = (record.strip().splitlines() or [""])[0]
            subject = _SUBJECT.search(first)
            if not subject:
                continue
            if subject["repo"] and subject["repo"] != repository:
                continue
            if not subject["repo"] and (subject["word"] or "").lower() in others:
                continue
            opening = re.split(r"(?<=[.!?])\s+(?=[A-Z*])", " ".join(record.split()), maxsplit=1)[0]
            if not _MISSING.search(opening) and int(subject["n"]) in numbers:
                found.add(int(subject["n"]))
        for n in numbers:
            first = head
            subject = _SUBJECT.search(first)
            if (subject and int(subject["n"]) == n and "lesson" in (head + "\n" + body).lower()
                    and (subject["repo"] in (None, repository))
                    and (subject["word"] or "").lower() not in others
                    and not _MISSING.search(head)):
                found.add(n)
    return found


_HEADING4 = re.compile(r"^####\s+(.*?)\s*$")


def below(text: str) -> str:
    """The record with its own `####` headings one level down, outside a code
    fence, so in the digest they sit under its pull request's heading."""
    out, fenced = [], False
    for line in text.splitlines():
        if owes.FENCE.match(line):
            fenced = not fenced
        out.append("#" + line if not fenced and _HEADING4.match(line) else line)
    return "\n".join(out)


def without_section(pull_requests) -> list:
    """The merged pull requests `unrecorded` asks about: no *Review rounds*
    section or an empty one, and not a bot's."""
    return [pr for pr in pull_requests if not pr.bot and not review.holds_section(pr.body)]


@dataclass(frozen=True)
class Reviewed:
    """A merged pull request that holds a review: its record, as `review.py` reads it."""
    repository: str
    number: int
    title: str
    record: review.Record


def review_rounds(pull_requests) -> list[Reviewed]:
    """Each merged pull request whose *Review rounds* is a record that holds rounds. A review is
    counted once, from its holder: one that owes none, or is `recorded on` another pull request,
    adds nothing, and a section that is no record is `unparsed`."""
    out = []
    for pr in pull_requests:
        if not review.holds_section(pr.body):
            continue
        try:
            record = review.read(pr.body)
        except review.RecordError:
            continue
        if not review.belongs_to(record, f"{pr.repository}#{pr.number}"):
            continue        # a record written for another change: `unparsed` lists it
        if review.holds_rounds(record):
            out.append(Reviewed(pr.repository, pr.number, pr.title, record))
    return out


def unrecorded(pull_requests, files: dict | None = None) -> list[tuple[str, int, str]]:
    """Merged pull requests with no *Review rounds* section or an empty one,
    so a skipped review is told apart from a change that owed none. One a bot
    opened owes none and is left out, and so is one whose changed files owe none
    (`owes.owes_no_rounds`): `files` maps (repository, number) to them, and a pull
    request it has no entry for, its files unread, stays unrecorded."""
    return [(pr.repository, pr.number, pr.title) for pr in without_section(pull_requests)
            if not owes.owes_no_rounds((files or {}).get((pr.repository, pr.number)))]


def unparsed(pull_requests) -> list[tuple[str, int, str, str]]:
    """Merged pull requests whose *Review rounds* has text that is no record `review.py` reads
    (another `version`, no data block, a view edited by hand): (repository, number, title, the
    first reason `review.problems` gives), so they are not counted as having found none."""
    out = []
    for pr in pull_requests:
        if not pr.bot and review.holds_section(pr.body):
            if reasons := review.problems(pr.body, None, f"{pr.repository}#{pr.number}"):
                out.append((pr.repository, pr.number, pr.title, reasons[0]))
    return out


# The pair whose shared findings are counted: the two document reviewers.
PAIR = ("reader", "truth")

# The line a new draft's *Notes* opens with; it is not a note.
PLACEHOLDER = "Anything noticed during the week, for the review."



def note_records(notes: str) -> list[str]:
    """The notes split into records, one per top-level `- ` line, each with the lines under it."""
    records, current = [], []
    for line in (notes or "").splitlines():
        if line.startswith("- ") and current:
            records.append("\n".join(current))
            current = []
        current.append(line)
    if current:
        records.append("\n".join(current))
    return records


def _k(tokens: float) -> str:
    return f"{tokens / 1000:.0f}k"


@dataclass
class Counts:
    """What docs/1.11 counts from review records: each Finding counts for each of its reviewers,
    weighted by its `count`. A fault from a fix is *crossed* when `caused_by` names a finding none
    of whose reviewers, each a reviewer and its ordinal, is among this one's, so a second change
    reviewer is another reviewer; a fix to the owner's finding is never crossed."""

    by_reviewer: collections.Counter = field(default_factory=collections.Counter)
    findings: int = 0
    both: int = 0
    from_fix: int = 0
    crossed: int = 0
    on_resume: int = 0
    missed: int = 0
    owner: int = 0
    tokens: int = 0
    # Tokens spent and findings made, by reviewer as the view writes it (`reader`, `change 2`) and by
    # round number (`R1`).
    spent: collections.Counter = field(default_factory=collections.Counter)
    found: collections.Counter = field(default_factory=collections.Counter)

    def add(self, record: review.Record, owner_between: tuple[str, str] | None = None,
            last_day: str | None = None) -> "Counts":
        """The record's counts added. A record that holds no rounds adds nothing. With
        `owner_between` (first and last day), only the owner's findings made after the merge on
        a day in it are counted: a pull request merged in an earlier week. Otherwise the
        owner's findings count unless `last_day` is given and they were made after it, so a
        finding added after the week is left to its own week's count."""
        if not review.holds_rounds(record):
            return self
        if owner_between is None:
            self._rounds(record)
        first, last = owner_between or ("", "9999-12-31")
        for f in record.owner.findings:
            if owner_between is not None:
                counted = f.after_merge is not None and first <= f.after_merge <= last
            else:
                counted = f.after_merge is None or last_day is None or f.after_merge <= last_day
            if counted:
                self.owner += f.count
        return self

    def _rounds(self, record: review.Record) -> None:
        by_id = {f.id: f for rnd in record.rounds for f in rnd.findings}
        for rnd in record.rounds:
            key = f"R{rnd.n}"
            self.spent[key] += 0
            self.found[key] += 0
            for run in rnd.runs:
                self.tokens += run.tokens
                self.spent[review.label(run.reviewer, run.ordinal)] += run.tokens
                self.spent[key] += run.tokens
            for f in rnd.findings:
                who, n = set(f.reviewers), f.count
                self.findings += n
                self.found[key] += n
                for reviewer in who:
                    name = review.label(*reviewer)
                    self.by_reviewer[name] += n
                    self.found[name] += n
                self.both += n * (set(PAIR) <= {kind for kind, _ in who})
                if f.caused_by is not None:
                    self.from_fix += n
                    if f.caused_by != "owner":
                        self.crossed += n * (not (who & set(by_id[f.caused_by].reviewers)))
                self.on_resume += n * f.on_resume
                self.missed += n * (f.missed_in is not None)

    def __bool__(self) -> bool:
        return bool(self.findings or self.owner or self.tokens)

    def summary(self) -> str:
        found = ", ".join(f"{who} {n}" for who, n in sorted(self.by_reviewer.items())) or "none"
        return (f"material findings: {found}; found by both {PAIR[0]} and {PAIR[1]}: {self.both}; "
                f"from a fix: {self.from_fix}, of them crossed (only other reviewers made the finding fixed): {self.crossed}; "
                f"found on resume: {self.on_resume}; missed by an earlier round: {self.missed}; "
                f"found by the owner afterwards: {self.owner}")

    def missed_share(self) -> str:
        """The share of findings a later round proved an earlier one could have
        found: a count, where a capture-recapture estimate assumes reviewers
        alike, which the two lenses are briefed not to be."""
        if not self.findings:
            return "no reviewer findings"
        return (f"{self.missed} of {self.findings} findings missed by an earlier round "
                f"({100 * self.missed / self.findings:.0f}%)")

    def cost(self) -> str:
        per = f", about {_k(self.tokens / self.findings)} per material finding" if self.findings else ""
        return f"{_k(self.tokens)} tokens{per}"

    def value(self) -> str:
        """Tokens per material finding by reviewer, then by round number: which lens and which
        round paid for itself. A shared finding counts for each of its reviewers; a reviewer or
        round with tokens and no finding shows them against 0."""
        def per(key: str) -> str:
            n = self.found[key]
            return f"{key} {_k(self.spent[key])} for {n}" + (f" ({_k(self.spent[key] / n)} each)" if n else "")
        keys = set(self.spent) | set(self.found)
        reviewers = sorted(k for k in keys if not re.fullmatch(r"R\d+", k))
        rounds = sorted((k for k in keys if re.fullmatch(r"R\d+", k)), key=lambda k: int(k[1:]))
        by_reviewer = ("By reviewer, a shared finding counting for each: "
                       + "; ".join(per(k) for k in reviewers) + ". " if reviewers else "")
        return by_reviewer + "By round: " + "; ".join(per(k) for k in rounds)


def short_ref(ref: str) -> str:
    """A change's ref for a table: a commit's sha cut to seven characters."""
    return re.sub(r"@([0-9a-f]{7})[0-9a-f]{33}$", r"@\1", ref)


@dataclass(frozen=True)
class Row:
    """One row of the digest's table of reviewed documents (docs/1.11): the Document's inputs, and
    what its review made: the highest round with a finding or a run whose `document` or `scope` is
    its path (None where none names it, shown `?`), the findings and those from a fix made on it,
    and the tokens of the runs scoped to it (None where no run has its scope, shown `—`)."""
    document: review.Document
    rounds: int | None
    findings: int
    from_fix: int
    tokens: int | None

    def cells(self) -> list[str]:
        d = self.document
        return [short_ref(d.change), d.path, d.type, d.kind, str(d.words), str(d.lines), str(d.places),
                d.last_review, str(d.terms_added), "?" if self.rounds is None else str(self.rounds),
                str(self.findings), str(self.from_fix), "—" if self.tokens is None else _k(self.tokens)]


def document_rows(record: review.Record) -> list[Row]:
    """The record's table rows, one for each Document; none where it holds no rounds."""
    if not review.holds_rounds(record):
        return []
    rows = []
    for d in record.documents:
        scoped = [(rnd.n, run) for rnd in record.rounds for run in rnd.runs if run.scope == d.path]
        made = [(rnd.n, f) for rnd in record.rounds for f in rnd.findings if f.document == d.path]
        named = [n for n, _ in scoped] + [n for n, _ in made]
        rows.append(Row(d, max(named, default=None), sum(f.count for _, f in made),
                        sum(f.count for _, f in made if f.caused_by is not None),
                        sum(run.tokens for _, run in scoped) if scoped else None))
    return rows


@dataclass
class NoteRecords:
    """The review records in the week's draft notes."""
    commits: list[tuple[str, review.Record]] = field(default_factory=list)
    later: list[tuple[str, review.Record]] = field(default_factory=list)
    unparsed: list[tuple[str, str]] = field(default_factory=list)


def note_reviews(notes: str, merged: Sequence[str] = ()) -> NoteRecords:
    """The records the notes hold under top-level `- OWNER/REPO@SHA` bullets (a change committed
    straight to `main`) and `- OWNER/REPO#N` bullets (a pull request merged in an earlier week, of
    which only the owner's findings after the merge count). A pull request in `merged`, counted
    in full from its holder, is not read again. A bullet whose record cannot be read is reported."""
    out = NoteRecords()
    seen = []
    for line in (notes or "").splitlines():
        if (ref := review.note_ref(line)) and ref not in seen:
            seen.append(ref)
    for ref in seen:
        if "@" not in ref and ref in merged:
            continue
        try:
            record = review.current_note(notes, ref)
        except review.RecordError as exc:
            out.unparsed.append((ref, str(exc)))
            continue
        if record is not None and not review.belongs_to(record, ref):
            out.unparsed.append((ref, review.not_for(record, ref)))
            continue
        if record is not None:
            (out.commits if "@" in ref else out.later).append((ref, record))
    return out


def elsewhere(prs) -> list:
    """The merged pull requests outside the running application's repository."""
    own = profile.repository_name()
    return [p for p in prs if p.repository != own]


def build(open_snapshot: Snapshot, closed_snapshot: Snapshot | None,
          since: str, until: str = "HEAD", registers: str = "",
          merged_prs=None, other_prs: dict[str, Sequence] | None = None,
          unread: Sequence[str] = (), removed: dict | None = None,
          removed_unread: Sequence[tuple[str, int]] = (),
          private_repositories: Sequence[str] = (),
          unread_repositories: Sequence[str] = (),
          changed: dict | None = None,
          changed_unread: Sequence[tuple[str, int]] = (),
          base: str = "", stops: ReadTo | None = None, last: str = "") -> Digest:
    """`base` is the commit the application's commits start after. `stops` is
    where this digest stops reading: its commit is then the last one read, not
    `until`. `last` is the last report's text."""
    d = Digest(since=since, until=until, stops=stops, last=last)
    start, end = window_start(since), stops.moment if stops else ""

    rev = f"{base}..{stops.commit if stops else until}"
    log = repo._git("log", "--no-merges", "--format=%H%x1f%s", rev)
    for line in log.splitlines():
        if "\x1f" not in line:
            continue
        sha, subject = line.split("\x1f", 1)
        d.landed.append((sha[:7], _subject_without_stamp(subject)))

    d.files_deleted = [f for f in repo._git(
        "log", "--diff-filter=D", "--name-only", "--format=", rev).split() if f]

    stat = repo._git("diff", "--shortstat", rev)
    if add := re.search(r"(\d+) insertion", stat):
        d.lines_added = int(add.group(1))
    if rm := re.search(r"(\d+) deletion", stat):
        d.lines_removed = int(rm.group(1))

    everything = [classify(r) for r in open_snapshot.issues]
    issues = [i for i in everything if i.raw.issue_type != TYPE_PULL_REQUEST]
    d.total = len(issues)
    d.by_type = collections.Counter(kind_of(i.raw) for i in issues)
    d.tooling = d.by_type.get(CHANGE_TOOLING, 0)

    # Pull requests are in the snapshot for this: a review waiting is his. The
    # digest reads only the sources an issue shows by itself (`turn.py`'s
    # header): it makes no call per issue, so a post-deployment row, a marked
    # comment, a pull request naming an issue and a thread's `Hold` are not read.
    for issue in everything:
        found = waiting_on_owner(issue)
        if found:
            d.waiting.append((issue.number, issue.title, found[0].shown))

    # The other repositories' open pull requests: the programme's own are the
    # owner's to review too, and a list that left them out said nothing waited
    # while two did.
    for repository, found in (other_prs or {}).items():
        for raw in found:
            waits = waiting_on_owner(classify(raw))
            if waits and repository in private_repositories:
                d.waiting_private[repository] = d.waiting_private.get(repository, 0) + 1
            elif waits:
                d.waiting.append((f"{repository}#{raw.number}", raw.title,
                                  waits[0].shown))
    d.waiting_unread = list(unread)

    closed_raw = list(closed_snapshot.issues) if closed_snapshot else []
    d.window = in_window([i.raw for i in issues], closed_raw, start, end)
    d.raised, d.closed = d.window.raised, d.window.closed
    d.lessons = issue_lessons(closed_raw, start, end)
    d.unlessoned = unlessoned_projects(closed_raw, start, end)
    d.elsewhere = elsewhere(merged_prs) if merged_prs is not None else None
    d.unread_repositories = list(unread_repositories)
    d.removed, d.removed_unread = dict(removed or {}), list(removed_unread)
    d.changed_unread = list(changed_unread)
    # A private repository's pull requests are counted, not read into the digest.
    public = [p for p in merged_prs if not p.private] if merged_prs is not None else None
    d.reviews = review_rounds(public) if public is not None else None
    d.unrecorded = unrecorded(public, changed) if public is not None else None
    d.unparsed = unparsed(public) if public is not None else []
    d.merged_refs = [f"{p.repository}#{p.number}" for p in public] if public is not None else []
    d.private_unread = len(merged_prs) - len(public) if public is not None else 0
    d.problems = register_rows(registers, "The problem register")
    d.initiatives = register_rows(registers, "The continual improvement register")
    return d


DRAFT = "<!-- draft: notes only, until board-digest.py --write fills it in -->"

# Left by the digest after every lesson and note, and replaced at Claude's
# weekly review by its conclusion (the programme's docs/1.11, owner 2026-09-27). The four named
# are examples: "that list may not be comprehensive".
CONCLUDE = ("*Conclusion, at the weekly review: for example an initiative (which `CI-`), "
            "monitoring (which `P-` or measure), a process change (what, where), or no action "
            "(why).*")


def with_conclusions(notes: str) -> str:
    """The week's notes, each bulleted record of `note_records` followed by its
    conclusion to decide. Text before the first bullet is a preamble and takes
    none; text with no bullets at all is one note."""
    if not notes:
        return notes
    records = note_records(notes)
    if not any(record.startswith("- ") for record in records):
        return f"{notes}\n\n{CONCLUDE}"
    # A bullet that only names a change, `- OWNER/REPO@SHA`, holds a review record, not a note.
    return "\n".join(f"{record}\n  - {CONCLUDE}" if record.startswith("- ") and not review.note_ref(record.splitlines()[0])
                     else record for record in records)


def draft(code: str, first_day: str) -> str:
    """Next week's companion file, before it is written: only a Notes section, for
    whatever occurs to either of us during the week (the programme's docs/1.11)."""
    return (f"# Weekly digest, from {first_day}\n\n`{code}`\n\n{DRAFT}\n\n"
            f"## Notes\n\n{PLACEHOLDER}\n")


def notes_of(text: str) -> str:
    """What a draft collected: all that follows its Notes heading, whatever
    headings a note holds, without the placeholder line."""
    parts = re.split(r"(?mi)^#{1,6}[ \t]+Notes[ \t]*$", text, maxsplit=1)
    notes = parts[1].strip() if len(parts) == 2 else ""
    if notes.startswith(PLACEHOLDER):
        notes = notes[len(PLACEHOLDER):].strip()
    return notes


def notes_for_write(existing: str | None) -> str | None:
    """What writing a week's report may do, given the file already there: the
    notes to keep, "" for no file, or None to refuse. A draft's notes are kept;
    a written report is refused, since one still in review is regenerated by
    undoing it first, a deliberate act, and a reviewed one never."""
    if existing is None:
        return ""
    return notes_of(existing) if DRAFT in existing else None


def _code(text: str) -> str:
    """`text` as an inline code span, whatever backticks it holds."""
    fence = "``" if "`" in text else "`"
    return f"{fence} {text} {fence}" if fence == "``" else f"`{text}`"


def _relink(text: str) -> str:
    """The markdown links in a register row made relative to this report's
    folder: the registers are in `records/`, the digests one folder down."""
    return re.sub(r"(\]\()(?!https?:|#|/|mailto:)([^)\s]+)", r"\1../\2", text)


def _by_repository(prs) -> dict[str, list]:
    out: dict[str, list] = {}
    for p in sorted(prs, key=lambda p: (p.repository, p.number)):
        out.setdefault(p.repository, []).append(p)
    return out


def _landed(d: Digest) -> list[str]:
    """*What landed*: the application's own commits, then every other
    repository's merged pull requests by repository, a private repository's
    by count only. A repository that could not be read is under *Not read*."""
    count = (f"{len(d.elsewhere)} pull requests elsewhere" if d.elsewhere is not None
             else "pull requests elsewhere not read")
    out = [f"## What landed — {len(d.landed)} commits, {count}", ""]
    for sha, subject in d.landed[:40]:
        out.append(f"- `{sha}` {subject}")
    if len(d.landed) > 40:
        out.append(f"- …and {len(d.landed) - 40} more")
    if d.elsewhere:
        out += ["", "Merged pull requests in the other repositories:", ""]
        for repository, prs in _by_repository(d.elsewhere).items():
            if prs[0].private:
                out.append(f"- {repository}: {len(prs)} pull request(s) in a private repository, not listed")
            else:
                out += [f"- {repository}#{p.number} {p.title}" for p in prs]
    unread = []
    if d.elsewhere is None:
        unread.append("the merged pull requests of the other repositories, because the search "
                      "for them did not answer")
    if d.unread_repositories:
        unread.append("the merged pull requests of " + ", ".join(d.unread_repositories))
    if unread:
        out += ["", "*Not read:* " + "; ".join(unread) + "."]
    return out


def _deleted(d: Digest) -> list[str]:
    """*What was deleted*: the application's files removed, and those the
    other repositories' merged pull requests removed, as `owner/name#N: path`.
    What could not be read is under *Not read*, never read as removing
    nothing."""
    out = ["## What was deleted", ""]
    for path in d.files_deleted:
        out.append(f"- `{path}`")
    unread = []
    if d.elsewhere is None:
        unread.append("the pull requests merged in the other repositories, so what they removed")
    else:
        private = {p.repository for p in d.elsewhere if p.private}
        removed_any = bool(d.files_deleted)
        for repository, prs in _by_repository(d.elsewhere).items():
            if prs[0].private:
                count = sum(len(d.removed.get((repository, p.number), ())) for p in prs)
                if count:
                    out.append(f"- {repository}: {count} file(s) removed in a private repository, not listed")
                    removed_any = True
                continue
            for p in prs:
                for path in d.removed.get((repository, p.number), ()):
                    out.append(f"- {repository}#{p.number}: `{path}`")
                    removed_any = True
        public_unread = [f"{r}#{n}" for r, n in d.removed_unread if r not in private]
        private_unread = sum(r in private for r, _ in d.removed_unread)
        if public_unread:
            unread.append("the files removed by " + ", ".join(public_unread))
        if private_unread:
            unread.append(f"the files removed by {private_unread} pull request(s) in private repositories")
        if d.unread_repositories:
            unread.append("the pull requests of " + ", ".join(d.unread_repositories)
                          + ", so what they removed")
        if not removed_any and not unread:
            out.append("Nothing was removed this week.")
    if unread:
        if len(out) > 2:
            out.append("")
        out.append("*Not read:* " + "; ".join(unread) + ".")
    out.append("")
    out.append(f"{d.lines_added} lines added, {d.lines_removed} removed. "
               "D54: *removing tooling is as much in scope as adding it.*")
    return out


# The owner's page asks these (the programme's docs/1.11, *The five questions*, gives each its measure).
QUESTIONS = ("Are we delivering?", "Is the effort in the right place?", "Can we afford it?",
             "Are agreed rules followed?", "Do reviews pay?")

TO_WRITE = "*To be written.*"


def _last_day(d: Digest) -> str:
    return (d.stops.moment[:10] if d.stops
            else date.today().isoformat() if d.until == "HEAD" else d.until[:10])


def page_code(code: str) -> str:
    """The code of the owner's page of the report filed under `code`."""
    return f"{code}_PAGE"


def page(d: Digest, code: str, judgements: list[str] | None = None) -> str:
    """The owner's page of the report `code`, for Claude to fill in: its five
    parts, and nothing the companion file holds. Only the judgements given are
    known here; every other part says it is to be written, so an unfinished
    page cannot read as a quiet week."""
    out = [f"# Weekly digest, {window_start(d.since)[:10]} to {_last_day(d)}", "",
           f"`{page_code(code)}`, with its evidence in the [companion file]({code}.md).", "",
           "## The week in one line", "", TO_WRITE, "",
           "## Themes", "", TO_WRITE, "",
           "## How our measures are working", "",
           "| Question | This week | Is the measure working? |", "| --- | --- | --- |"]
    out += [f"| {question} | {TO_WRITE} | {TO_WRITE} |" for question in QUESTIONS]
    out += ["", "## Does an area need a rethink?", "", TO_WRITE, "",
            "## What I decided that you might have decided differently", ""]
    # Not derivable, and not to be reported as "nothing".
    out += [f"- {j}" for j in judgements] if judgements else [
        "*Not written. This is a judgement about what you would have wanted, which nothing in git "
        "or the board can answer; it does not mean there was nothing.*"]
    return "\n".join(out)


def unfilled(text: str, *started: str) -> bool:
    """Whether the page `text` is as `page` started it: the same as one of
    `started` below the heading, whose dates a later run changes."""
    def body(page_text: str) -> str:
        return page_text.partition("\n")[2].strip()
    return body(text) in {body(s) for s in started}


def render(d: Digest, notes: str = "") -> str:
    """The companion file: the week's evidence, which the page draws on."""
    until = _last_day(d)
    out = [f"# Weekly digest companion file, {window_start(d.since)[:10]} to {until}", ""]
    if d.stops:
        out += [d.stops.line(), ""]

    # the programme's docs/1.7's brake, limit 1: fewer non-functional issues, and less of the
    # owner's time. Both counted, neither argued.
    out.append("## The brake: less programme overhead, less of your time")
    out.append("")
    w = d.window
    closed_now = sum(w.closed_by_type[t] for t in OVERHEAD)
    closed_then = sum(w.closed_before[t] for t in OVERHEAD)
    out.append(f"**{len(d.overhead)}** programme overhead issues raised (`tooling` or "
               f"`documentation`) and **{closed_now}** closed, against **{d.overhead_before}** "
               f"raised and **{closed_then}** closed in the seven days before.")
    if d.overhead:
        out.append("")
    for number, title in d.overhead:
        out.append(f"- #{number} {title}")
    out.append("")
    # Every type, because each says something different about the owner's
    # time (the programme's docs/1.7). A type with nothing either week still gets its row, so
    # a quiet week for bugs is visible rather than absent.
    # Raised, closed and open by type: what arrived, what was cleared, and
    # what stands (owner, 2026-09-27). Every type in the programme's docs/1.7's order, a quiet
    # one included, so a week with no bugs is visible rather than absent.
    # Grouped by week, owner 2026-09-27: raised, closed and open for this
    # week, then the same for last week. Markdown has one header row, so the
    # week names the first column of each group.
    out.append("| type of change | this week: raised | closed | open | last week: raised | closed | open "
               f"| use of {profile.owner_name()}'s time |")
    out.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    known = {kind for kind, _ in READINGS}
    others = sorted((set(w.raised_by_type) | set(w.closed_by_type) | set(w.raised_before)
                     | set(w.closed_before) | set(w.open_before) | set(d.by_type)) - known)
    for kind, reading in list(READINGS) + [(k, "not in the programme's docs/1.7") for k in others]:
        out.append(f"| `{kind}` | {w.raised_by_type[kind]} | {w.closed_by_type[kind]} | {d.by_type[kind]} | "
                   f"{w.raised_before[kind]} | {w.closed_before[kind]} | {w.open_before[kind]} | {reading} |")
    out.append("")
    waiting = len(d.waiting) + sum(d.waiting_private.values())
    if waiting:
        things = "thing" if waiting == 1 else "things"
        out.append(f"**{waiting}** {things} GitHub reports as waiting on you:")
        out.append("")
        for number, title, action in d.waiting:
            ref = f"#{number}" if isinstance(number, int) else number
            out.append(f"- {ref} {title}: {action}")
        for repository, count in sorted(d.waiting_private.items()):
            out.append(f"- {repository}: {count} pull request(s) in a private repository, not listed")
    else:
        out.append("**Nothing** GitHub reports as waiting on you.")
    if d.waiting_unread:
        out.append("")
        out.append("*Not read, so not counted:* open pull requests in "
                   + ", ".join(d.waiting_unread) + ".")
    out.append("")
    # An observation, not the target (the programme's docs/1.7). Always name the starting
    # point, so a one-point move cannot read like a ten-point one.
    out.append(f"*The tooling share, as an observation:* {d.tooling} of {d.total} open "
               f"issues are `tooling`, **{d.share}%**, against {MEASURED_AT}% when D54 "
               "was agreed. Not the target: the 45% figure is provisional until "
               "#383's model has replaced the tooling it is replacing.")
    out.append("")
    out += _landed(d)
    out += _deleted(d)

    if d.raised or d.closed:
        out.append("")
        out.append("## Issues")
        out.append("")
        if d.raised:
            out.append(f"### Raised ({len(d.raised)})")
            out.append("")
            for number, title in d.raised:
                out.append(f"- #{number} {title}")
        if d.closed:
            if d.raised:
                out.append("")
            out.append(f"### Closed ({len(d.closed)})")
            out.append("")
            for number, title in d.closed:
                out.append(f"- #{number} {title}")

    out.append("")
    start = window_start(d.since)[:10]
    out.append("## Lessons learnt")
    out.append("")
    out.append("### From the issues closed this week")
    out.append("")
    if d.lessons:
        for number, title, text in d.lessons:
            # A title may already carry its number: "#214 MAIN PROJECT: ...".
            name = title if title.startswith(f"#{number} ") else f"#{number} {title}"
            out.append(f"#### {name}")
            out.append("")
            out.append(text)
            out.append("")
            out.append(CONCLUDE)
            out.append("")
    else:
        out.append("No issue closed this week recorded a lesson.")
        out.append("")
    noted = lessons_in_notes(notes, [n for n, _ in d.unlessoned], *_repositories())
    missing = [n for n, _ in d.unlessoned if n not in noted]
    if missing:
        out.append("Projects closed this week with no lessons learnt and no delegation: "
                   + ", ".join(f"#{n}" for n in missing) + ".")
        out.append("")
    out.append("### Document reviews")
    out.append("")
    total = Counts()
    rows: list[Row] = []
    if d.reviews is None:
        out.append("*Not available: the search for merged pull requests did not answer.*")
        out.append("")
    elif not d.reviews:
        out.append("No pull request merged this week recorded review rounds; one that owed none is not listed.")
        out.append("")
    for reviewed in d.reviews or []:
        out.append(f"#### {reviewed.repository}#{reviewed.number} {reviewed.title}")
        out.append("")
        out.append(below(review.render(reviewed.record)))
        out.append("")
        out.append(Counts().add(reviewed.record, last_day=until).summary() + ".")
        out.append("")
        total.add(reviewed.record, last_day=until)
        rows += document_rows(reviewed.record)
    for repository, number, title, reason in d.unparsed:
        out.append(f"#### {repository}#{number} {title}")
        out.append("")
        out.append(f"The record was not read, so it is counted as nothing: {reason}.")
        out.append("")
    if d.unread_repositories:
        out.append("*Not read:* the review records of " + ", ".join(d.unread_repositories)
                   + ", so this week's counts are not complete.")
        out.append("")
    if d.private_unread:
        out.append(f"{d.private_unread} merged pull request(s) in private repositories are not read here: "
                   "their titles and records stay out of a report committed to a public repository.")
        out.append("")
    if d.unrecorded:
        out.append("Merged with neither *Review rounds* nor `None owed`, and with files that owe a record "
                   "or are unread: " + ", ".join(f"{r}#{n}" for r, n, _ in d.unrecorded) + ".")
        out.append("")
    if d.changed_unread:
        out.append("*Not read:* the changed files of " + ", ".join(f"{r}#{n}" for r, n in d.changed_unread)
                   + ", which stay on the line above even where they owe no record.")
        out.append("")
    # A change committed straight to main records its rounds in the notes, and the owner's findings
    # after a merge in an earlier week are under that pull request's bullet.
    held = note_reviews(notes, d.merged_refs)
    unreadable = [(f"{r}#{n}", reason) for r, n, _, reason in d.unparsed] + held.unparsed
    if unreadable:
        out.append("Unparsed, so counted as nothing: "
                   + "; ".join(f"{where} ({reason})" for where, reason in unreadable) + ".")
        out.append("")
    in_notes = Counts()
    for _, record in held.commits:
        in_notes.add(record, last_day=until)
        rows += document_rows(record)
    for _, record in held.later:
        in_notes.add(record, (start, until))
    if in_notes:
        out.append(f"From the notes below (changes with no pull request, and findings after a merge): {in_notes.summary()}.")
        out.append("")
        for _, record in held.commits:
            total.add(record, last_day=until)
        for _, record in held.later:
            total.add(record, (start, until))
    if rows:
        out.append("**Reviewed documents, by their inputs and what their review found:**")
        out.append("")
        out.append("| pull request | document | type | kind | words | lines | places | last review | terms added "
                   "| rounds | material findings | from a fix | tokens |")
        out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        out += ["| " + " | ".join(row.cells()) + " |" for row in rows]
        out.append("")
    if total:
        out.append(f"**This week:** {total.summary()}. Missed: {total.missed_share()}. "
                   f"Cost: {total.cost()}.")
        out.append("")
        out.append(f"**Bang for buck.** {total.value()}.")
        out.append("")
    # The programme's docs/1.11: a Fable agent reads the week's rounds and counts
    # beside last week's digest; its report is written in here.
    out.append("### Review of the reviews")
    out.append("")
    out.append("*To be written at the weekly review, as the programme's docs/1.11 says.*")
    out.append("")
    # The registers are the programme's records/2.7; the digest reports them, new ones marked.
    for title, rows, what in (("Recurring problems", d.problems, "problem"),
                              ("Improvement initiatives", d.initiatives, "initiative")):
        out.append(f"## {title}")
        out.append("")
        live = [r for r in rows if not r.get("state", "").lower().startswith(("done", "dropped"))]
        if not live:
            out.append(f"No open {what} in the programme's records/2.7 register.")
        for r in live:
            new = "" if f"\n- {r.get('id', '')} " in d.last else " **new this week**"
            detail = r.get("initiative") if what == "problem" else r.get("state")
            out.append(_relink(f"- {r.get('id', '')} {r.get(what, '')}: {detail}{new}"))
        out.append("")

    out.append("## Notes from the week")
    out.append("")
    out.append(with_conclusions(notes) or "None were added to this week's draft.")
    out.append("")

    # the programme's docs/1.11: Claude reviews weekly, the owner monthly; the report is fixed
    # once the owner's review has covered it.
    out.append("## Review")
    out.append("")
    out.append("- [ ] **Claude** — weekly review: the review of the reviews written; lessons, notes, problems and initiatives assessed, "
               "the registers updated, each section and measure checked for use, and the page written")
    out.append("- [ ] **owner** — monthly review (`improvement-review`): Claude ticks this when the "
               "owner says it is done; the report is fixed once ticked")
    return "\n".join(out)
