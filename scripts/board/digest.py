"""D54's weekly digest: the brake's two measures, what landed, what was deleted.

#382, the job spec: *"a weekly digest, one issue comment — what landed, what
was deleted, the tooling share, and anything I decided that you might have
decided differently."*

**Derived, so it cannot flatter.** Three of the four parts come from git and
the board, not from memory of the week. A hand-written digest reports what its
author remembers, which is the work they are proud of; this one reports what
the repository actually shows, including a tooling share moving the wrong way.

**The fourth part cannot be derived and is not faked.** *Anything I decided
that you might have decided differently* is a judgement about someone else's
preferences. The tool leaves the section empty and says so, on the same rule as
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
from datetime import date, timedelta
from typing import Sequence

from . import profile, repo
from .model import classify, none_owed as _none_owed, opens_recorded_on, recorded_on, section
from .sources import Snapshot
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
    # Each merged pull request's *Review rounds* section (the programme's
    # docs/1.1), or None when the search did not answer.
    reviews: list[tuple[str, int, str, str]] | None = None
    # Merged pull requests with neither rounds nor `None owed`.
    unrecorded: list[tuple[str, int, str]] | None = None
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


def resolve(since: str, main: str = "origin/main") -> str:
    """A tag, a sha, or a date — a date becomes the last commit before it.

    Resolving to a commit rather than passing `--since` keeps every part of
    the digest on the same range: `git log --since` and `git diff A..B` do not
    agree about boundaries, and two counts of the same week a few lines apart
    is the defect this repository has already hit once, in the behind-main
    count.
    """
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        sha = repo._git("rev-list", "-1", f"--before={since}", main).strip()
        return sha or since
    return since


def window_start(since: str) -> str:
    """The window's first day, as YYYY-MM-DD, whatever `since` was given as."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        return since
    return repo._git("log", "-1", "--format=%cs", since).strip() or since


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


def in_window(open_raw, closed_raw, start: str) -> Window:
    """What was raised and closed in the window beginning `start`, a
    YYYY-MM-DD date, and in the seven days before it.

    Raised whatever state it is in now: an issue raised and closed inside the
    week was still raised. Until 2026-09-27 only the open ones were counted,
    and closed was read from `updated_at`, so a comment on an old closed issue
    listed it as closed this week. Closed is counted beside raised (owner,
    2026-09-27): raised alone says what arrived, not whether it is being
    cleared.
    """
    before = (date.fromisoformat(start) - timedelta(days=7)).isoformat()
    w = Window()
    for raw in list(open_raw) + list(closed_raw):
        created = (raw.created_at or "")[:10]
        if created >= start:
            w.raised.append((raw.number, raw.title))
            w.raised_by_type[kind_of(raw)] += 1
            if kind_of(raw) in OVERHEAD:
                w.overhead.append((raw.number, raw.title))
        elif created >= before:
            w.raised_before[kind_of(raw)] += 1
    for raw in list(open_raw) + list(closed_raw):
        if (raw.created_at or "")[:10] < start and not (raw.closed_at and raw.closed_at[:10] < start):
            w.open_before[kind_of(raw)] += 1
    for raw in closed_raw:
        closed = (raw.closed_at or "")[:10]
        if closed >= start:
            w.closed.append((raw.number, raw.title))
            w.closed_by_type[kind_of(raw)] += 1
        elif closed >= before:
            w.closed_before[kind_of(raw)] += 1
    w.raised.sort(); w.overhead.sort(); w.closed.sort()
    return w


def issue_lessons(closed_raw, start: str) -> list[tuple[int, str, str]]:
    """The *Lessons learnt* section of every issue closed in the window."""
    out = []
    for raw in closed_raw:
        if (raw.closed_at or "")[:10] >= start:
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


def unlessoned_projects(closed_raw, start: str) -> list[tuple[int, str]]:
    """Projects closed in the window with no *Lessons learnt* section and no
    `Delegated to #` statement, which the programme's docs/1.2 accepts instead."""
    return sorted((raw.number, raw.title) for raw in closed_raw
                  if (raw.closed_at or "")[:10] >= start and raw.issue_type == TYPE_PROJECT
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


# Lines a pull request body ends with that are no part of a record: a rule, the
# generator's line, a bare link to the session and the web session's own line.
_FOOTERS = (re.compile(r"---"),
            re.compile(r"🤖 Generated with .*"),
            re.compile(r"https://claude\.ai/code/session_[\w-]*"),
            re.compile(r"_Generated by \[Claude Code\]\(.*\)_"))


def without_footers(text: str) -> str:
    """The text without its footer lines, anywhere outside a code fence; a line
    that only contains one, or only resembles one, stays."""
    out, fenced = [], False
    for line in (text or "").splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        if fenced or not any(f.fullmatch(line.strip()) for f in _FOOTERS):
            out.append(line)
    return "\n".join(out).strip()


def below(text: str) -> str:
    """The record with its own `####` headings one level down, outside a code
    fence, so in the digest they sit under its pull request's heading."""
    out, fenced = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        out.append("#" + line if not fenced and _HEADING4.match(line) else line)
    return "\n".join(out)


def _record(pr) -> str:
    return without_footers(section(pr.body, "Review rounds"))


def _no_record_of_its_own(text: str) -> bool:
    """Whether a record's text says it holds no rounds: `None owed`, or
    `Recorded on owner/repo#N` with no line the digest reads after it, whose
    rounds are counted on that pull request. One opening `Recorded on` and
    followed by such lines is this pull request's own record, its cost lines on
    the named one."""
    return _none_owed(text) or (recorded_on(text) is not None and not readable(text))


def _owes_none_file(path: str, prefixes: Sequence[str], submodule: str) -> bool:
    return path == submodule or (path.startswith(tuple(prefixes)) and "runbook" not in path.lower())


def owes_no_rounds(files: Sequence[str] | None) -> bool:
    """Whether a change to exactly these files owes no review rounds (docs/1.1
    *what owes none*): every file is under one of the programme file's
    `review_record.owes_none_prefixes` and is no runbook, or is the programme
    submodule's own path, an application's pin move. No files, or files not
    known (None), owe rounds."""
    if not files:
        return False
    config = profile.programme_file()
    prefixes = config.strings("review_record.owes_none_prefixes")
    submodule = config.string("programme.submodule")
    return all(_owes_none_file(f, prefixes, submodule) for f in files)


def without_section(pull_requests) -> list:
    """The merged pull requests `unrecorded` asks about: no *Review rounds*
    section or an empty one, and not a bot's."""
    return [pr for pr in pull_requests if not pr.bot and not _record(pr)]


def review_rounds(pull_requests) -> list[tuple[str, int, str, str]]:
    """The *Review rounds* section of each merged pull request that records
    rounds, without its footers; one that says `None owed`, or `Recorded on`
    another pull request, records none of its own."""
    out = []
    for pr in pull_requests:
        text = _record(pr)
        if text and not _no_record_of_its_own(text):
            out.append((pr.repository, pr.number, pr.title, text))
    return out


def unrecorded(pull_requests, files: dict | None = None) -> list[tuple[str, int, str]]:
    """Merged pull requests with no *Review rounds* section or an empty one,
    so a skipped review is told apart from a change that owed none. One a bot
    opened owes none and is left out, and so is one whose changed files owe none
    (`owes_no_rounds`): `files` maps (repository, number) to them, and a pull
    request it has no entry for, its files unread, stays unrecorded."""
    return [(pr.repository, pr.number, pr.title) for pr in without_section(pull_requests)
            if not owes_no_rounds((files or {}).get((pr.repository, pr.number)))]


def unparsed(pull_requests) -> list[tuple[str, int, str]]:
    """Merged pull requests whose *Review rounds* has text and no line the
    digest reads, which would otherwise count as having found none."""
    return [(pr.repository, pr.number, pr.title) for pr in pull_requests
            if not pr.bot and (text := _record(pr)) and not _no_record_of_its_own(text) and not readable(text)]


# `- R1 reader — text`, and with markers before the dash, `- R1 reader (on
# resume) — …`, and a second reviewer, `- R1 reader and R1 truth (on resume) — …`
# (both credited). The docs/1.1 form puts the markers at the end.
_FINDING = re.compile(r"^\s*(?:-\s*)?R\d+\s+(?P<who>\S+)(?:\s+and\s+R\d+\s+(?P<and>\S+))?"
                      r"(?P<marks>(?:\s+\([^)]*\))*)\s+—\s*(?P<text>.*)$")
# `(also truth)`, with more reviewers or words after the first, `(also truth,
# change)`, `(also truth, minor)`: the first word is a reviewer, and so is each
# later word that is one.
_ALSO = re.compile(r"\(also ([^\s,)]+)((?:,[^)]*)?)\)")
# An `also` inside another marker, `(from a fix to R3 reader; also truth)`: read,
# and reported, since 1.1 gives it as a marker of its own.
_ALSO_INSIDE = re.compile(r"\(([^()]*?);\s*also\s+([^\s,;)]+)((?:,[^;)]*)?)\)")
# `(from a fix to R3 truth)`, `(from a fix to R3 reader truth)` for a shared
# finding, or `(from a fix to owner)`; an older record's bare `(from a fix)`
# names no finding.
_FROM_FIX = re.compile(r"\(from a fix(?: to (?:R\d+ )?([^);]+?))?\s*(?:;[^)]*)?\)")
_OWNER = re.compile(r"^\s*(?:-\s*)?owner\s+—\s*(.*)$")
# What the owner's line says when he found nothing, or did not review.
_OWNER_NO_FINDING = re.compile(r"(none|not reviewed|reviewed\s*[,—]\s*none)", re.I)
# `R3 none`, or `R3 — none material` with no reviewer named.
_NONE = re.compile(r"^\s*(?:-\s*)?R(\d+)\s+(?:none\b|—\s*none material\b)")
# A finding line whose text says it found nothing material: `none`, or `none
# material` with a note after it. `none of …` is a finding.
_NO_FINDING = re.compile(r"none(?:\s+material\b.*)?", re.I | re.S)
# A trailing parenthesised note on an owner's line: `not reviewed (rules agreed)`.
_NOTES = re.compile(r"(?:\s*\([^)]*\))+\s*$")
# A no-finding phrase, then a note in any form and a dash: `not reviewed, rule
# agreed — x`. A rule text opening `none` reads so too, and is reported.
_OWNER_NO_FINDING_THEN_NOTE = re.compile(_OWNER_NO_FINDING.pattern + r"\b.*\s—", re.I)
# The owner's finding, `<rule> — <finding>` after `owner —`: only this is counted.
_OWNER_FINDING = re.compile(r"\S.*?\s—\s*\S")
# `minor` on a finding line: a finding line is material, so minor findings stay
# out. An `(also truth, minor)` marker, where only the second reviewer graded
# it minor, is left out of the search.
_MINOR = re.compile(r"\bminor\b", re.I)
# `- doc: docs/1.2.md; type rule; words 16946; …`, the document's inputs.
_DOC = re.compile(r"^\s*(?:-\s+)?doc:(.*)$")
# `(count 5)`: the line is five material findings. Only this form is read; any
# other `(count …)` is text, counted as not read.
_COUNT = re.compile(r"\(count ([1-9]\d*)\)")
_COUNT_ANY = re.compile(r"\(\s*count(?![a-z])[^)]*\)", re.I)
_COST = re.compile(r"^\s*(?:-\s*)?R\d+\s+cost:\s*(.*)$")
_ROUND = re.compile(r"^\s*(?:-\s*)?R(\d+)")
# A line shaped like a round line, whether or not it is read: a bullet opening
# `R<n>`; a line opening `R<n>` with no bullet that has a dash after it or
# after some words (a cost or none line is read before this is asked), so a
# sentence opening `R1 is …` is prose; a table row whose first cell is `R<n>`; or a bare number under a
# round heading.
_ROUND_SHAPED = re.compile(r"^\s*-\s*R\d+\b|^\s*R\d+\s+(?:—|\S+.*\s—(?:\s|$))"
                           r"|^\s*\|\s*R\d+\s*\|")
_NUMBER_ROW = re.compile(r"^\s*\|\s*\d+\s*\|")
_ROUND_HEADING = re.compile(r"^#{1,6}\s+.*\bround", re.I)
_SPENT = re.compile(r"([A-Za-z]+)\s+(\d+(?:\.\d+)?)k\b", re.I)
_TOKENS = re.compile(r"(?<![\w,.])(\d+(?:\.\d+)?)k\b", re.I)
# Anything shaped like a figure in k, read or not, so a malformed one is counted.
_ANY_K = re.compile(r"\d[\d,.]*k\b", re.I)
# The pair whose shared findings are counted: the two document reviewers.
PAIR = ("reader", "truth")
REVIEWERS = {"reader", "truth", "change", "reference", "owner"}


# The line a new draft's *Notes* opens with; it is not a note.
PLACEHOLDER = "Anything noticed during the week, for the review."


def _credited(first: str, rest: str) -> set[str]:
    """The reviewers an `also` marker credits: its first word, whatever it is,
    and each later word that is a reviewer (not the owner)."""
    return {first.lower()} | {w for w in re.split(r"[\s,]+", rest.lower()) if w in REVIEWERS - {"owner"}}


def markers(line: str) -> str:
    """A finding line's markers: those before its dash and the run of
    parenthesised groups that ends its text. A parenthesis inside the text is
    prose; one that ends it is read as markers, so `(stated in 1.2; also 1.4)`
    there is an `also` inside another marker only if the word after `also` is a
    reviewer."""
    m = _FINDING.match(line)
    if not m:
        return line
    tail = _NOTES.search(m["text"].rstrip())
    return m["marks"] + " " + (tail.group(0) if tail else "")


def _also_inside(text: str) -> list:
    """The `also` inside another marker that name a known reviewer (not the
    owner), so prose such as `(stated in 1.2; also 1.4)` is none."""
    return [m for m in _ALSO_INSIDE.finditer(text) if m.group(2).lower() in REVIEWERS - {"owner"}]


def also_reviewers(line: str) -> set[str]:
    """The reviewers a finding line's `(also …)` markers credit, and those of an
    `also` inside another marker."""
    out: set[str] = set()
    line = markers(line)
    for m in _ALSO.finditer(line):
        out |= _credited(m.group(1), m.group(2))
    for m in _also_inside(line):
        out |= _credited(m.group(2), m.group(3))
    return out


def without_also(text: str) -> str:
    """The text without its `also` markers, whole, and the `; also …` of one
    inside another marker."""
    return _ALSO_INSIDE.sub(lambda m: f"({m.group(1)})", _ALSO.sub("", text))


def _reads(line: str) -> bool:
    """Whether this is a line the digest reads."""
    return bool(_FINDING.match(line) or _COST.match(line) or _NONE.match(line)
                or _OWNER.match(line) or _DOC.match(line))


def unread_round_lines(text: str, rounds: bool = False) -> list[str]:
    """The lines that look like round lines and that no pattern reads, outside
    code fences, so what a record leaves unread is counted and shown. A row
    whose first cell is a bare number counts under a heading naming a round,
    or anywhere in a record that is a *Review rounds* section (`rounds`)."""
    out, fenced, under_round = [], False, rounds
    for line in (text or "").splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        elif fenced:
            continue
        elif line.startswith("#"):
            under_round = rounds or bool(_ROUND_HEADING.match(line))
        elif not _reads(line) and (_ROUND_SHAPED.match(line)
                                   or (under_round and _NUMBER_ROW.match(line))):
            out.append(line.strip())
    return out


def note_records(notes: str) -> list[str]:
    """The notes split into records, one per top-level `- ` line other than a
    round, `R<n> none`, cost, owner or `doc:` line, so each record's cost lines pay only for its own
    findings; such a line stays with the record above it."""
    records, current = [], []
    for line in (notes or "").splitlines():
        rounds = (_reads(line) or _ROUND_SHAPED.match(line))
        if line.startswith("- ") and not rounds and current:
            records.append("\n".join(current))
            current = []
        current.append(line)
    if current:
        records.append("\n".join(current))
    return records


def _owner_kind(rest: str) -> str:
    """What an owner line says after `owner —`: `none` (reviewed and found
    nothing, or did not review), `finding` (`<rule> — <finding>`), or `other`,
    a form 1.1 does not give, which is no finding."""
    rest = rest.strip()
    if _OWNER_NO_FINDING.fullmatch(_NOTES.sub("", rest)):
        return "none"
    # `not reviewed — a note`, `reviewed — none — a note`: no finding, with a
    # note in a form 1.1 does not give.
    if _OWNER_NO_FINDING_THEN_NOTE.match(rest):
        return "other"
    # The dash that splits rule from finding is outside brackets: `change agreed
    # (see 1.5 — x)` has none, and `1.5 — (a missing link)` has one.
    return "finding" if _OWNER_FINDING.match(re.sub(r"\([^)]*\)", "(…)", rest)) else "other"


@dataclass
class RoundCount:
    """Material findings in *Review rounds* lines: their form is the programme's
    docs/1.1, and what is counted its docs/1.11.
    A finding marked `(also X)` is credited to both reviewers. A fault from a
    fix is crossed when none of its reviewers made the finding fixed, which its
    marker names: two reviewers pulling the same text different ways. A fix to
    the owner's finding, a bare marker or a name no reviewer has is never
    crossed."""

    by_reviewer: collections.Counter = field(default_factory=collections.Counter)
    findings: int = 0
    both: int = 0
    from_fix: int = 0
    crossed: int = 0
    # Found in a resumed check of its own round, on a fix.
    on_resume: int = 0
    missed: int = 0
    owner: int = 0
    tokens: float = 0
    cost_lines: int = 0
    # Findings in rounds that carry a cost line, so tokens are divided only by
    # the findings they paid for; and the findings in rounds with none.
    costed_findings: int = 0
    uncosted: int = 0
    # Cost figures not read or for no reviewer: a cost line with no figure in
    # k, a figure that cannot be read, or one naming no reviewer, which adds to
    # the totals but to no reviewer.
    unread_costs: int = 0
    # Figures shaped like k that were not read, or a cost line with none.
    unread_figures: int = 0
    # Figures in k read, a 0k one included; with none, no rate can be given.
    figures_read: int = 0
    unread_counts: int = 0
    # Findings in a costed round with a reviewer its cost line gives no figure,
    # so no finding leaves the by-reviewer list unsaid.
    unfigured: int = 0
    # Lines shaped like round lines that were not read, as written.
    unread_lines: list[str] = field(default_factory=list)
    # Bang for buck, from the rounds that carry cost lines: tokens and
    # findings by reviewer and by round number.
    spent: collections.Counter = field(default_factory=collections.Counter)
    found: collections.Counter = field(default_factory=collections.Counter)

    def add(self, text: str, rounds: bool = False) -> "RoundCount":
        lines = (text or "").splitlines()
        # A record opening `Recorded on X` and reading lines of its own: its
        # cost lines are on X, so its findings are costed there.
        costed_elsewhere = rounds and recorded_on(text or "") is not None
        self.unread_lines += unread_round_lines(text, rounds)
        # A record's cost lines first, so each finding is charged to its own round.
        costed: dict[str, set[str]] = {}
        for line in lines:
            if m := _COST.match(line):
                self.cost_lines += 1
                round_ = f"R{int(_ROUND.match(line).group(1))}"
                figures = _TOKENS.findall(m.group(1))
                if figures:
                    costed.setdefault(round_, set())
                    self.spent[round_] += sum(float(t) for t in figures)
                named = _SPENT.findall(m.group(1))
                shaped = len(_ANY_K.findall(m.group(1)))
                self.unread_costs += max(0, shaped - len(named)) if shaped else 1
                self.unread_figures += max(0, shaped - len(figures)) if shaped else 1
                self.tokens += sum(float(t) for t in figures)
                self.figures_read += len(figures)
                for who, k in named:
                    who = who.lower()
                    if who in REVIEWERS:
                        costed[round_].add(who)
                        self.spent[who] += float(k)
                    else:
                        self.unread_costs += 1
        for line in lines:
            if _COST.match(line):
                self.unread_counts += bool(_COUNT_ANY.search(line))
                continue
            if m := _FINDING.match(line):
                if _NO_FINDING.fullmatch(m["text"].strip()):
                    continue
                n = self._weight(m["marks"] + " " + m["text"])
                self.findings += n
                who = {w.lower() for w in {m["who"], m["and"] or m["who"]}} | also_reviewers(line)
                round_ = f"R{int(_ROUND.match(line).group(1))}"
                for reviewer in who:
                    self.by_reviewer[reviewer] += n
                if round_ in costed:
                    self.costed_findings += n
                    self.found[round_] += n
                    for reviewer in who & costed[round_]:
                        self.found[reviewer] += n
                    self.unfigured += n * bool(who - costed[round_])
                elif costed_elsewhere:
                    self.costed_findings += n
                    self.found[round_] += n
                    for reviewer in who:
                        self.found[reviewer] += n
                else:
                    self.uncosted += n
                self.both += n * (set(PAIR) <= who)
                if fix := _FROM_FIX.search(line):
                    self.from_fix += n
                    fixed = set((fix.group(1) or "").lower().split()) & REVIEWERS
                    if fixed and "owner" not in fixed:
                        self.crossed += n * (not (who & fixed))
                self.on_resume += n * ("(on resume)" in line)
                self.missed += n * ("(missed in R" in line)
            elif m := _OWNER.match(line):
                if _owner_kind(m.group(1)) == "finding":
                    self.owner += self._weight(m.group(1))
                else:
                    self.unread_counts += len(_COUNT_ANY.findall(m.group(1)))
            elif _NONE.match(line):
                self.unread_counts += bool(_COUNT_ANY.search(line))
        return self

    def _weight(self, text: str) -> int:
        """How many material findings a line is: N for one `(count N)`, else 1,
        a `(count …)` in any other form being counted as not read."""
        valid, shaped = _COUNT.findall(text), _COUNT_ANY.findall(text)
        if len(valid) == 1 and len(shaped) == 1:
            return int(valid[0])
        self.unread_counts += len(shaped)
        return 1

    def __bool__(self) -> bool:
        return (bool(self.by_reviewer) or bool(self.owner) or bool(self.cost_lines)
                or bool(self.unread_lines))

    def summary(self) -> str:
        found = ", ".join(f"{who} {n}" for who, n in sorted(self.by_reviewer.items())) or "none"
        return (f"material findings: {found}; found by both {PAIR[0]} and {PAIR[1]}: {self.both}; "
                f"from a fix: {self.from_fix}, of them crossed (only other reviewers made the finding fixed): {self.crossed}; found on resume: {self.on_resume}; missed by an earlier round: {self.missed}; "
                f"found by the owner afterwards: {self.owner}; round lines not read: {len(self.unread_lines)}")

    def missed_share(self) -> str:
        """The share of findings a later round proved an earlier one could have
        found: a count, where a capture-recapture estimate assumes reviewers
        alike, which the two lenses are briefed not to be."""
        if not self.findings:
            return "no reviewer findings"
        return (f"{self.missed} of {self.findings} findings missed by an earlier round "
                f"({100 * self.missed / self.findings:.0f}%)")

    def cost(self) -> str:
        gap = f"; {self.uncosted} finding(s) not costed" if self.uncosted else ""
        unread = f"; {self.unread_costs} cost figure(s) not read or for no reviewer" if self.unread_costs else ""
        markers = f"; {self.unread_counts} count marker(s) not read" if self.unread_counts else ""
        if not self.cost_lines:
            return "no cost lines" + gap + markers
        if not self.figures_read:
            return "no cost figure read" + gap + unread + markers
        per = (f", about {self.tokens / self.costed_findings:.0f}k per material finding"
               if self.costed_findings else "")
        return f"{self.tokens:.0f}k tokens{per}{gap}{unread}{markers}"

    def value(self) -> str:
        """Tokens per material finding by reviewer, then by round number, over
        the rounds that carry cost lines: which lens and which round paid for
        itself. A shared finding counts for each of its reviewers."""
        def per(key: str) -> str:
            n = self.found[key]
            return f"{key} {self.spent[key]:.0f}k for {n}" + (f" ({self.spent[key] / n:.0f}k each)" if n else "")
        keys = set(self.spent) | set(self.found)
        reviewers = sorted(k for k in keys if not re.fullmatch(r"R\d+", k))
        rounds = sorted((k for k in keys if re.fullmatch(r"R\d+", k)), key=lambda k: int(k[1:]))
        gap = f". Not costed: {self.uncosted} finding(s)" if self.uncosted else ""
        if not keys:
            return ("No cost figure read" if self.cost_lines else "No cost lines") + gap
        if self.unfigured:
            gap += f". By a reviewer with no cost figure: {self.unfigured} finding(s)"
        by_reviewer = ("By reviewer, a shared finding counting for each: "
                       + "; ".join(per(k) for k in reviewers) + ". " if reviewers else "")
        return by_reviewer + "By round: " + "; ".join(per(k) for k in rounds) + gap


def readable(text: str) -> bool:
    """Whether any line is one the digest reads: a finding, a cost line,
    `R<n> none`, an owner line or a `doc:` line."""
    return any(_reads(line) for line in (text or "").splitlines())


# The docs/1.1 record's `doc:` line: a document's inputs, known before its review.
DOC_TYPES = ("rule", "procedure", "reference", "design", "record", "template", "agent", "skill",
             "readme", "runbook", "code")
DOC_CHANGES = ("correction", "applied", "new-rule", "new-term", "new-procedure", "code")
DOC_KEYS = ("type", "change", "words", "lines", "places", "last review", "terms added")


def _is_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


_DOC_OK = {
    "type": lambda v: v in DOC_TYPES,
    "change": lambda v: v in DOC_CHANGES,
    "words": lambda v: bool(re.fullmatch(r"[1-9]\d*", v)),
    "lines": lambda v: bool(re.fullmatch(r"\d+", v)),
    "places": lambda v: bool(re.fullmatch(r"\d+", v)),
    "terms added": lambda v: bool(re.fullmatch(r"\d+", v)),
    "last review": lambda v: v == "never" or (bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)) and _is_date(v)),
}
_HEADING4 = re.compile(r"^####\s+(.*?)\s*$")


@dataclass
class Document:
    """One row of the digest's table of reviewed documents: the inputs its
    `doc:` line gave (None where not read) and what its review found (None
    where the record cannot say)."""

    where: str
    path: str
    fields: dict
    rounds: int | None = None
    findings: int | None = None
    from_fix: int | None = None
    tokens: float | None = None
    cost_lines: int = 0
    # Some figure of its cost lines was not read, so the tokens are a lower bound.
    partial: bool = False

    def cells(self) -> list[str]:
        def cell(value) -> str:
            return "?" if value is None else str(value)
        if self.findings is None:
            tokens = "?"
        elif not self.cost_lines:
            tokens = "—"
        elif self.tokens is None:
            tokens = "?"
        else:
            tokens = f"{self.tokens:.0f}k" + (" (partial)" if self.partial else "")
        return ([self.where, self.path] + [cell(self.fields[k]) for k in DOC_KEYS]
                + [cell(self.rounds), cell(self.findings), cell(self.from_fix), tokens])


def _doc_line(rest: str):
    """A `doc:` line's path, its fields and how many it leaves unread: one
    missing, repeated, unknown or in a form docs/1.1 does not give."""
    parts = [p.strip() for p in rest.split(";")]
    given, unread = {}, 0
    for part in parts[1:]:
        key = next((k for k in DOC_KEYS if part == k or part.startswith(k + " ")), None)
        if part and (key is None or key in given):
            unread += 1
        elif key:
            given[key] = part[len(key):].strip()
    fields = {k: given[k] if k in given and _DOC_OK[k](given[k]) else None for k in DOC_KEYS}
    return parts[0], fields, unread + sum(v is None for v in fields.values())


def documents(text: str, where: str) -> tuple[list[Document], int, int]:
    """The documents of one record, from its `doc:` lines: the rows, the
    reviewed documents with no `doc:` line, and the fields not read."""
    rows, lacking, unread = _documents(text, where)
    return rows, len(lacking), unread


def _documents(text: str, where: str) -> tuple[list[Document], list[str | None], int]:
    """`documents`, with the reviewed documents that have no `doc:` line named
    by their heading, or None for a record with no heading. Under a
    `####` heading the lines belong to that document; lines before the first
    belong to the record, and a record with no heading is one document, as a
    commit's note is. A row shows its block's rounds, findings and tokens, so
    a block with several `doc:` lines shows them on each; a `doc:` line among
    the record's own lines in a record with headings shows none."""
    blocks: list[tuple[str | None, list[str]]] = [(None, [])]
    fenced = False
    for line in (text or "").splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        if not fenced and (m := _HEADING4.match(line)):
            blocks.append((m.group(1), []))
        else:
            blocks[-1][1].append(("" if fenced or line.strip().startswith("```") else line))
    headed = len(blocks) > 1
    rows, lacking, unread = [], [], 0
    for heading, lines in blocks:
        found = []
        for line in lines:
            if m := _DOC.match(line):
                path, fields, bad = _doc_line(m.group(1))
                unread += bad if path else 1
                if path:
                    found.append((path, fields))
        rounds = [int(_ROUND.match(line).group(1)) for line in lines
                  if _FINDING.match(line) or _NONE.match(line) or _COST.match(line)]
        if not found:
            # A heading is a document, whatever is under it; without one, a record
            # that holds rounds is a single document.
            if heading is not None or (not headed and rounds):
                lacking.append(heading)
            continue
        c = RoundCount().add("\n".join(lines))
        for path, fields in found:
            row = Document(where, path, fields)
            if heading is not None or not headed:
                row.rounds, row.findings, row.from_fix = max(rounds, default=None), c.findings, c.from_fix
                row.cost_lines, row.partial = c.cost_lines, c.unread_figures > 0
                row.tokens = c.tokens if c.figures_read else None
            rows.append(row)
    return rows, lacking, unread


def _outside_fences(lines: list[str]) -> list[str]:
    """The lines outside code fences, without the fence lines themselves."""
    out, fenced = [], False
    for line in lines:
        if line.strip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            out.append(line)
    return out


def _uncosted(lines: list[str]) -> list[str]:
    """The rounds a record or a document gives no cost line for (docs/1.1):
    with no `####` headings, over the record; with them, under each document's
    heading, a round's cost line under the heading or among the record's own
    lines before the first heading, where a code file's goes, counting for it."""
    def rounds(block, pattern):
        return {int(_ROUND.match(line).group(1)) for line in block if pattern(line)}

    def said(block):
        return {int(_ROUND.match(line).group(1)) for line in block
                if _FINDING.match(line) or _NONE.match(line)}

    blocks: list[tuple[str | None, list[str]]] = [(None, [])]
    for line in _outside_fences(lines):
        if m := _HEADING4.match(line):
            blocks.append((m.group(1), []))
        else:
            blocks[-1][1].append(line)
    every = [line for _, block in blocks for line in block]
    if said(every) and not rounds(every, _COST.match):
        return ["the record has rounds and no cost line"]
    # A heading with no `doc:` line is no document (that is reported on its
    # own), so its lines count as the record's.
    documented = [(h, b) for h, b in blocks[1:] if any(_DOC.match(line) for line in b)]
    record_lines = blocks[0][1] + [line for h, b in blocks[1:] if (h, b) not in documented for line in b]
    own = rounds(record_lines, _COST.match)
    out = []
    # A round the record's own lines only call none, as 1.1 lets a round over the
    # whole change be, is costed by any cost line for it, such as a document's.
    found = rounds(record_lines, _FINDING.match)
    none_only = rounds(record_lines, _NONE.match) - found
    if missing := said(record_lines) - own - (none_only & rounds(every, _COST.match)):
        out.append("no cost line for round " + ", ".join(f"R{n}" for n in sorted(missing)))
    for heading, block in documented:
        missing = said(block) - own - rounds(block, _COST.match)
        if missing:
            out.append(f"no cost line under {heading} for round "
                       + ", ".join(f"R{n}" for n in sorted(missing)))
    return out


def _repeated_costs(lines: list[str]) -> list[str]:
    """A cost line with a figure in k written the same, figure for figure, in
    two blocks of a record (its own lines and a `####` heading's, or two
    headings'), which the digest counts twice."""
    seen: dict[str, list[str]] = {}
    block = "the record's own lines"
    for line in lines:
        if m := _HEADING4.match(line):
            block = m.group(1)
        elif (c := _COST.match(line)) and _TOKENS.search(c.group(1)):
            key = " ".join(line.strip().lstrip("- ").split())
            if block not in seen.setdefault(key, []):
                seen[key].append(block)
    return [f"a cost line is written twice, under {' and '.join(blocks)}, and the digest counts it twice; "
            f"a run over several documents is written once, before the first heading: {key}"
            for key, blocks in seen.items() if len(blocks) > 1]


def record_problems(body: str, files: Sequence[str] | None = None) -> list[str]:
    """What a pull request body's *Review rounds* section leaves the digest
    unable to read or count, one sentence each; empty when it is fine. A check
    run to report (`board-review-record.py`), built on the parser the digest
    reads with, so what it reports is what the digest would miss.

    A section opening `None owed`, or `Recorded on <owner>/<repo>#<N>` for a
    review recorded in full on that pull request, has nothing to read. `files`
    are the paths the pull request changes, where known: with none of them
    owing a record (`owes_no_rounds`) a missing section is no finding, and one
    that is a finding names up to three that owe a record."""
    text = without_footers(section(body, "Review rounds"))
    if not text:
        if files is None:
            return ["there is no Review rounds section, or it is empty"]
        if owes_no_rounds(files):
            return []
        config = profile.programme_file()
        prefixes, submodule = config.strings("review_record.owes_none_prefixes"), config.string("programme.submodule")
        owing = [f for f in files if not _owes_none_file(f, prefixes, submodule)][:3]
        return ["there is no Review rounds section, or it is empty"
                + (f", and these changed files owe a record: {', '.join(owing)}" if owing else "")]
    if _no_record_of_its_own(text):
        return []
    problems = []
    if opens_recorded_on(text) and recorded_on(text) is None:
        problems.append("Recorded on names no pull request as owner/repo#N, so the digest reads the section "
                        "as a record of its own: " + text.strip().splitlines()[0].strip())
    count = RoundCount().add(text, rounds=True)
    if not readable(text):
        problems.append("no line of the record is one the digest reads")
    problems += [f"a line shaped like a round line is not read: {line}" for line in count.unread_lines]
    for line in _outside_fences(text.splitlines()):
        if (m := re.match(r"^(#{1,6})\s", line)) and len(m.group(1)) != 4:
            problems.append(f"a heading of level {len(m.group(1))} is not read as a document's "
                            f"(only #### is): {line.strip()}")
    _, lacking, unread = _documents(text, "record")
    for heading in lacking:
        problems.append(f"the document under the heading {heading} has no doc: line" if heading is not None
                        else "the record has rounds and no heading and no doc: line")
    if unread:
        problems.append(f"doc: fields not read: {unread}")
    lines = text.splitlines()
    # A record whose cost lines are on another pull request owes none of its own.
    if not recorded_on(text):
        problems += _uncosted(lines)
    for line in lines:
        if (m := _FINDING.match(line)) and not _NO_FINDING.fullmatch(m["text"].strip()):
            named = {m["who"], m["and"] or m["who"]} | also_reviewers(line)
            unknown = sorted({w.lower() for w in named} - REVIEWERS)
            if unknown:
                problems.append(f"a finding names a reviewer the digest does not know ({', '.join(unknown)}; "
                                f"it knows {', '.join(sorted(REVIEWERS - {'owner'}))}): {line.strip()}")
    unfenced = _outside_fences(lines)
    if (docs := sum(bool(_DOC.match(line)) for line in unfenced)) > 1 and not any(_HEADING4.match(line) for line in unfenced):
        problems.append(f"{docs} doc: lines and no #### heading, so each document is given the whole record's rounds")
    if not any(_OWNER.match(line) for line in lines):
        problems.append("there is no owner line")
    for line in unfenced:
        if (m := _OWNER.match(line)) and _owner_kind(m.group(1)) == "other":
            problems.append("an owner line in neither of 1.1's forms (`reviewed, none` or `not reviewed`, "
                            f"or `<rule> — <finding>`) is not counted: {line.strip()}")
    for line in unfenced:
        if (m := _FINDING.match(line)) and not _NO_FINDING.fullmatch(m["text"].strip()) \
                and _MINOR.search(without_also(m["marks"] + " " + m["text"])):
            problems.append("a finding line says minor, but every finding line counts as material, "
                            f"so minor findings stay out of the record: {line.strip()}")
    for line in unfenced:
        if (m := _FINDING.match(line)) and not _NO_FINDING.fullmatch(m["text"].strip()) and _also_inside(markers(line)):
            problems.append("an `also` inside another marker is not 1.1's form; "
                            f"write it as its own `(also …)` marker: {line.strip()}")
    if (named_pr := recorded_on(text)) and any(_COST.match(line) for line in unfenced):
        problems.append(f"a record whose cost is recorded on {named_pr} has a cost line of its own, "
                        "which the digest would count twice")
    problems += _repeated_costs(unfenced)
    if count.unfigured:
        problems.append(f"findings by a reviewer their round's cost line gives no figure for: {count.unfigured}")
    if count.unread_costs:
        problems.append(f"cost figures not read or for no reviewer: {count.unread_costs}")
    if count.unread_counts:
        problems.append(f"(count …) markers not read: {count.unread_counts}")
    return problems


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
          changed_unread: Sequence[tuple[str, int]] = ()) -> Digest:
    d = Digest(since=since, until=until)
    start = window_start(since)

    rev = f"{resolve(since)}..{until}"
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
    d.window = in_window([i.raw for i in issues], closed_raw, start)
    d.raised, d.closed = d.window.raised, d.window.closed
    d.lessons = issue_lessons(closed_raw, start)
    d.unlessoned = unlessoned_projects(closed_raw, start)
    d.elsewhere = elsewhere(merged_prs) if merged_prs is not None else None
    d.unread_repositories = list(unread_repositories)
    d.removed, d.removed_unread = dict(removed or {}), list(removed_unread)
    d.changed_unread = list(changed_unread)
    # A private repository's pull requests are counted, not read into the digest.
    public = [p for p in merged_prs if not p.private] if merged_prs is not None else None
    d.reviews = review_rounds(public) if public is not None else None
    d.unrecorded = unrecorded(public, changed) if public is not None else None
    d.unparsed = unparsed(public) if public is not None else []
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
    return "\n".join(f"{record}\n  - {CONCLUDE}" if record.startswith("- ") else record
                     for record in records)


def draft(code: str, first_day: str) -> str:
    """Next week's report, before it is written: only a Notes section, for
    whatever occurs to either of us during the week (the programme's docs/1.11)."""
    return (f"# Weekly digest, from {first_day}\n\n`{code}`\n\n{DRAFT}\n\n"
            f"## Notes\n\n{PLACEHOLDER}\n")


def notes_of(text: str) -> str:
    """The Notes section a draft collected, without its placeholder line."""
    notes = section(text, "Notes")
    if notes.startswith(PLACEHOLDER):
        notes = notes[len(PLACEHOLDER):].strip()
    return notes


def notes_for_write(existing: str | None) -> str | None:
    """What writing a week's report may do, given the file already there: the
    notes to keep, "" for no file, or None to refuse. A draft's notes are kept;
    a written report is refused, since one still in review is regenerated by
    deleting it first, a deliberate act, and a reviewed one never."""
    if existing is None:
        return ""
    return notes_of(existing) if DRAFT in existing else None


def _code(text: str) -> str:
    """`text` as an inline code span, whatever backticks it holds."""
    fence = "``" if "`" in text else "`"
    return f"{fence} {text} {fence}" if fence == "``" else f"`{text}`"


def _unread_list(count: "RoundCount", limit: int = 10) -> list[str]:
    """The round lines a record left unread, quoted, so the reviewer sees what
    was skipped; empty when none was."""
    if not count.unread_lines:
        return []
    out = [f"*Round lines not read ({len(count.unread_lines)}):*", ""]
    out += [f"- {_code(line)}" for line in count.unread_lines[:limit]]
    if len(count.unread_lines) > limit:
        out.append(f"- …and {len(count.unread_lines) - limit} more")
    return out + [""]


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


def render(d: Digest, judgements: list[str] | None = None, notes: str = "") -> str:
    until = date.today().isoformat() if d.until == "HEAD" else d.until[:10]
    out = [f"# Weekly digest, {window_start(d.since)} to {until}", ""]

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
    start = window_start(d.since)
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
    total = RoundCount()
    rows, without, unread = [], 0, 0
    if d.reviews is None:
        out.append("*Not available: the search for merged pull requests did not answer.*")
        out.append("")
    elif not d.reviews:
        out.append("No pull request merged this week recorded review rounds; one that owed none is not listed.")
        out.append("")
    for repository, number, title, text in d.reviews or []:
        out.append(f"#### {repository}#{number} {title}")
        out.append("")
        out.append(below(text))
        out.append("")
        record = RoundCount().add(text, rounds=True)
        out.append(record.summary() + "." if readable(text) else
                   "No line of this record is one the digest reads, so it counts no findings.")
        out.append("")
        out += _unread_list(record)
        total.add(text, rounds=True)
        found, missing, bad = documents(text, f"{repository}#{number}")
        rows += found
        without += missing
        unread += bad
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
    if d.unparsed:
        out.append("Unparsed, with *Review rounds* text but no line the digest reads, so counted as nothing: "
                   + ", ".join(f"{r}#{n}" for r, n, _ in d.unparsed) + ".")
        out.append("")
    # A change committed straight to main records its rounds in the notes.
    entries = note_records(notes)
    in_notes = RoundCount()
    for entry in entries:
        in_notes.add(entry)
    if in_notes:
        out.append(f"From the notes below (changes with no pull request, and findings after a merge): {in_notes.summary()}.")
        out.append("")
        out += _unread_list(in_notes)
        for entry in entries:
            total.add(entry)
    for entry in entries:
        if entry.startswith("- "):
            where = entry.splitlines()[0][2:].strip().rstrip(":")
            found, missing, bad = documents(entry, where)
            rows += found
            without += missing
            unread += bad
    if rows:
        out.append("**Reviewed documents, by their inputs and what their review found:**")
        out.append("")
        out.append("| pull request | document | type | change | words | lines | places | last review | terms added "
                   "| rounds | material findings | from a fix | tokens |")
        out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        out += ["| " + " | ".join(row.cells()) + " |" for row in rows]
        out.append("")
    if unread:
        out.append(f"{unread} `doc:` field(s) not read.")
        out.append("")
    if without:
        out.append(f"Reviewed documents with no `doc:` line: {without}.")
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
        live = [r for r in rows if not r.get("state", "").lower().startswith("done")]
        if not live:
            out.append(f"No open {what} in the programme's records/2.7 register.")
        for r in live:
            new = " **new this week**" if r.get("raised", "") >= start else ""
            detail = r.get("initiative") if what == "problem" else r.get("state")
            out.append(_relink(f"- {r.get('id', '')} {r.get(what, '')}: {detail}{new}"))
        out.append("")

    out.append("## Notes from the week")
    out.append("")
    out.append(with_conclusions(notes) or "None were added to this week's draft.")
    out.append("")

    out.append("## What I decided that you might have decided differently")
    out.append("")
    if judgements:
        out += [f"- {j}" for j in judgements]
    else:
        # Not derivable, and not to be reported as "nothing".
        out.append("*Not filled in. This section is a judgement about what you "
                   "would have wanted, which nothing in git or the board can "
                   "answer — an empty one here means it was not written, not "
                   "that there was nothing.*")

    # the programme's docs/1.11: Claude reviews weekly, the owner monthly; the report is fixed
    # once the owner's review has covered it.
    out.append("")
    out.append("## Review")
    out.append("")
    out.append("- [ ] **Claude** — weekly review: the review of the reviews written; lessons, notes, problems and initiatives assessed, "
               "the registers updated, and each section and measure checked for use")
    out.append("- [ ] **owner** — monthly review (`improvement-review`): Claude ticks this when the "
               "owner says it is done; the report is fixed once ticked")
    return "\n".join(out)
