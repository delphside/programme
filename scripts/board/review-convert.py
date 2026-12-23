#!/usr/bin/env python3
"""review-convert.py — the one-off conversion of old-form review records to the model's form.

ONE-OFF: delphside/programme#372 *Review record: one structured form, written by a helper*
cuts over on a Monday, once that week's digest is written (the design's *Migration*):

    1. the Friday before, `review-convert.py --open`, without `--write`, lists every open pull
       request's record as convertible or not, with reasons;
    2. the Monday, once the digest is written and the delivery merged, `review-convert.py --open
       --write` rewrites each convertible record, a pull request recorded on a holder in the same
       run after its holder;
    3. the same day, each record it left untouched is written anew by its thread with the helper,
       `board-review-record.py round ... --replace-old` (or `none-owed`, `recorded-on`), from the
       reviewers' reports where they still exist, or else from reports and judgments rebuilt from
       the old record's lines; the helper prints the old section as it replaces it;
    4. this script and its tests are removed once no open pull request holds an old record.

    review-convert.py --pr OWNER/REPO#N [--write]   convert one pull request
    review-convert.py --open [--write]              convert every open pull request

The upgrade is the second one-off (R12 of the design, a second, independent reviewer): the model is version 2,
a Run having an `ordinal` and a Finding's reviewers being pairs of reviewer and ordinal. `--upgrade`
rewrites a version 1 record as version 2, every Run gaining `ordinal` 1 and each reviewer `r` of
a Finding becoming `[r, 1]`, and nothing else changing:

    review-convert.py --upgrade --pr OWNER/REPO#N [--write]   upgrade one pull request's record
    review-convert.py --upgrade --open [--write]              upgrade every open pull request's
    review-convert.py --upgrade --merged-since YYYY-MM-DD [--write]
                                                              upgrade the records of pull requests merged
                                                              on or after the date, in every repository the
                                                              digest reads
    review-convert.py --upgrade --note PATH [--write]         upgrade each note record in a file

A pull request's section is rewritten through the same path as above, every other byte kept; a
note file is written in place. It reads the version 1 JSON directly, as `review.load` refuses it;
a block that does not then load as version 2 is reported and left untouched. A version 2 record is
left alone, so a second run changes nothing. This script goes with step 5 of the design's
*Migration*, when no open pull request holds an old or version 1 record.

Without `--write` it prints each new section and changes nothing; with it, the body is
replaced through `sources.rest_patch`, every byte outside the section kept. An old record the
old parser cannot fully read (an unread round line, a cost line or `doc:` field it cannot read,
a finding no model field holds) is reported with its reasons and left untouched, never
half-converted. A record that is already in the model's form is left alone, so a run again
converts only what is left. Each pull request's write is its own pivot, and the run stops at the
first write that fails.

It holds a private copy of the digest's old parser, moved here from `digest.py` at 45368b1
(`git show 45368b1:scripts/board/digest.py`), so the digest keeps none. What it builds is
`review.Record`, written by `review.splice_section`.

Exit status: 0 done (a record reported and left untouched is no failure); 2 GitHub refused a
read or a write, or there is no such pull request; 64 a bad flag; 70 unexpected (`profile.run`);
75 GitHub did not answer in time, and a retry may work.
"""

from __future__ import annotations

import argparse
import os
import collections
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import owes, profile, review  # noqa: E402
from board.cli import EX_TEMPFAIL, PR_REF, Parser  # noqa: E402
from board.owes import without_footers  # noqa: E402
from board.owes import owes_no_rounds, owes_none_file as _owes_none_file  # noqa: E402,F401
from board.sources import Unavailable, merged_pull_requests, rest_get, rest_list, rest_patch  # noqa: E402


# ==========================================================================
# The old parser, as `digest.py` had it at 45368b1. Private to this script.
# ==========================================================================

def section(body: str, heading: str) -> str:
    """The text under a markdown heading of any level, up to the next heading
    of the same or a higher level; empty if there is none."""
    lines = (body or "").splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m and m.group(2).lower() == heading.lower():
            level, out = len(m.group(1)), []
            for rest in lines[i + 1:]:
                n = re.match(r"^(#{1,6})\s", rest)
                if n and len(n.group(1)) <= level:
                    break
                out.append(rest)
            return "\n".join(out).strip()
    return ""


def none_owed(text: str) -> bool:
    """Whether a record's text opens with `None owed`."""
    return text.strip().lstrip("-* ").lower().startswith("none owed")


_RECORDED_ON = re.compile(r"recorded on\s+([\w.-]+/[\w.-]+#[1-9]\d*)\b", re.I)


def recorded_on(text: str) -> str | None:
    """The `owner/repo#N` a record's text opens by naming as holding the
    record, as `Recorded on owner/repo#N`, or None."""
    m = _RECORDED_ON.match(text.strip().lstrip("-* "))
    return m.group(1) if m else None


def opens_recorded_on(text: str) -> bool:
    """Whether a record's text opens with the words `Recorded on`, in the
    form 1.1 gives or not."""
    return text.strip().lstrip("-* ").lower().startswith("recorded on")


def _no_record_of_its_own(text: str) -> bool:
    return none_owed(text) or (recorded_on(text) is not None and not readable(text))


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


# ==========================================================================
# The conversion: an old-form section to a `review.Record`
# ==========================================================================

class Unconvertible(Exception):
    """An old record the old parser cannot fully read, or one the model has no field for."""

    def __init__(self, reasons: Sequence[str]):
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


_COST_PART = re.compile(r"([A-Za-z]+)\s+(\d+(?:\.\d+)?)k(?:,\s*(\d+)%)?(?:,\s*(\d+)\s+runs?)?")
_FIX = re.compile(r"\(from a fix(?: to (?:R(\d+) )?([^);]+?))?\s*(?:;[^)]*)?\)")
_MISSED = re.compile(r"\(missed in R(\d+)\)")
_AFTER_MERGE = re.compile(r"\(after merge, (\d{4}-\d{2}-\d{2})\)")
_TRAILING_MARKER = re.compile(r"\s*\((?:also [^()]*|count \d+|from a fix[^()]*|on resume|missed in R\d+)\)\s*$")
_ANY_AFTER_MERGE = re.compile(r"\(\s*after merge", re.I)
NO_RULE = "not given in the old record"


@dataclass
class _Finding:
    round: int
    reviewers: set
    rule: str
    text: str
    count: int
    fix: tuple | None            # (round or None, the reviewers the marker names)
    on_resume: bool
    missed_in: int | None
    scope: str | None


@dataclass
class _Cost:
    round: int
    scope: str | None
    runs: list                   # (reviewer, tokens, estimate or None, runs)


@dataclass
class _Parsed:
    ref: str
    docs: list = field(default_factory=list)       # (path, fields)
    findings: list = field(default_factory=list)
    costs: list = field(default_factory=list)
    owners: list = field(default_factory=list)     # the text after `owner —`


def _count(text: str, reasons: list[str], line: str) -> int:
    """`(count N)` read as the old digest read it, a malformed one refused here."""
    valid, shaped = _COUNT.findall(text), _COUNT_ANY.findall(text)
    if len(valid) == 1 and len(shaped) == 1:
        return int(valid[0])
    if shaped:
        reasons.append(f"a (count …) marker is not in the form `(count N)`: {line.strip()}")
    return 1


def _blocks(text: str) -> list[tuple[str | None, list[str]]]:
    blocks: list[tuple[str | None, list[str]]] = [(None, [])]
    fenced = False
    for line in (text or "").splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
        if not fenced and (m := _HEADING4.match(line)):
            blocks.append((m.group(1), []))
        else:
            blocks[-1][1].append("" if fenced or line.strip().startswith("```") else line)
    return blocks


def _parse(text: str, ref: str) -> _Parsed:
    """The old record's lines as structure, or `Unconvertible` with every reason the old parser
    leaves a line unread or the model has no field for it."""
    reasons: list[str] = []
    out = _Parsed(ref)
    if opens_recorded_on(text) and recorded_on(text) is None:
        reasons.append("Recorded on names no pull request as owner/repo#N")
    reasons += [f"a line shaped like a round line is not read: {line}"
                for line in unread_round_lines(text, rounds=True)]
    for line in _outside_fences(text.splitlines()):
        if (m := re.match(r"^(#{1,6})\s", line)) and len(m.group(1)) != 4:
            reasons.append(f"a heading of level {len(m.group(1))} is not read as a document's: {line.strip()}")
    blocks = _blocks(text)
    headed = len(blocks) > 1
    for heading, lines in blocks:
        found = []
        for line in lines:
            if m := _DOC.match(line):
                path, fields, _bad = _doc_line(m.group(1))
                if not path:
                    reasons.append(f"a doc: line with no path: {line.strip()}")
                    continue
                missing = [k for k, v in fields.items() if v is None]
                if missing:
                    reasons.append(f"doc: {path}: fields not read: {', '.join(missing)}")
                found.append((path, fields))
        out.docs += found
        own = heading is not None or not headed
        scope = found[0][0] if len(found) == 1 and own else None
        for line in lines:
            _line(line, scope, out, reasons)
    if reasons:
        raise Unconvertible(reasons)
    return out


def _line(line: str, scope: str | None, out: _Parsed, reasons: list[str]) -> None:
    if m := _COST.match(line):
        n = int(_ROUND.match(line).group(1))
        runs = []
        for part in (p.strip() for p in m.group(1).split(";")):
            if not part:
                continue
            c = _COST_PART.fullmatch(part)
            if not c:
                reasons.append(f"a cost line's figure is not read (`<reviewer> <tokens>k, <estimate>%, <runs> runs`): {line.strip()}")
                continue
            reviewer, k, estimate, count = c.group(1).lower(), float(c.group(2)), c.group(3), c.group(4)
            if reviewer not in review.REVIEWERS:
                reasons.append(f"a cost line names a reviewer the model has no place for ({reviewer}): {line.strip()}")
            elif round(k * 1000) < 1:
                reasons.append(f"a cost line gives no tokens: {line.strip()}")
            elif reviewer != "reference" and estimate is None:
                reasons.append(f"a cost line gives no completeness estimate for {reviewer}: {line.strip()}")
            else:
                runs.append((reviewer, round(k * 1000), None if reviewer == "reference" else int(estimate),
                             int(count) if count else 1))
        if not m.group(1).strip():
            reasons.append(f"a cost line has no figure: {line.strip()}")
        out.costs.append(_Cost(n, scope, runs))
    elif m := _FINDING.match(line):
        text = m["text"].strip()
        if _NO_FINDING.fullmatch(text):
            return
        n = int(_ROUND.match(line).group(1))
        who = {m["who"].lower(), (m["and"] or m["who"]).lower()} | {w.lower() for w in also_reviewers(line)}
        for w in sorted(who - set(review.REVIEWERS)):
            reasons.append(f"a finding names a reviewer the model has no place for ({w}): {line.strip()}")
        count = _count(m["marks"] + " " + m["text"], reasons, line)
        fix = None
        if f := _FIX.search(line):
            fix = (int(f.group(1)) if f.group(1) else None, set((f.group(2) or "").lower().split()) & REVIEWERS)
            if not fix[1]:
                reasons.append(f"a finding is from a fix to no finding the model can name: {line.strip()}")
        missed = None
        if "(missed in R" in line:
            mm = _MISSED.search(line)
            if mm is None:
                reasons.append(f"a `(missed in R…)` marker is not in the form `(missed in R<n>)`: {line.strip()}")
            else:
                missed = int(mm.group(1))
        while (stripped := _TRAILING_MARKER.sub("", text)) != text:
            text = stripped
        rule, sep, rest = text.partition(" — ")
        rule, rest = (rule.strip(), rest.strip()) if sep else (NO_RULE, text.strip())
        if not rest:
            reasons.append(f"a finding has no text: {line.strip()}")
        out.findings.append(_Finding(n, who, rule, rest, count, fix, "(on resume)" in line, missed, scope))
    elif m := _OWNER.match(line):
        out.owners.append(m.group(1))


def _owner(parsed: Sequence[_Parsed], reasons: list[str]) -> review.Owner:
    findings, results = [], []
    for p in parsed:
        for rest in p.owners:
            kind = _owner_kind(rest)
            if kind == "none":
                results.append("not reviewed" if "not reviewed" in rest.lower() else "reviewed, none")
            elif kind == "finding":
                after = None
                if _ANY_AFTER_MERGE.search(rest):
                    m = _AFTER_MERGE.search(rest)
                    if m is None:
                        reasons.append(f"an owner finding's `(after merge, …)` is not `(after merge, YYYY-MM-DD)`: {rest}")
                        continue
                    after = m.group(1)
                count = _count(rest, reasons, rest)
                body = _AFTER_MERGE.sub("", _COUNT.sub("", rest)).strip()
                rule, sep, text = body.partition(" — ")
                findings.append(review.OwnerFinding(rule.strip(), text.strip(), count, after))
            else:
                reasons.append(f"an owner line in neither of 1.1's forms: owner — {rest}")
    if not results and not findings and not reasons:
        reasons.append("there is no owner line")
    if findings:
        return review.Owner("findings", tuple(findings))
    return review.Owner(results[-1] if results else "not reviewed", ())


def _section_text(body: str) -> str:
    return without_footers(section(body, "Review rounds"))


def _dependents(ref: str, bodies: dict[str, str]) -> list[str]:
    return sorted(r for r, b in bodies.items() if r != ref and recorded_on(_section_text(b)) == ref)


def _fix_target(f: _Finding, findings: list[_Finding], ids: dict[int, str]) -> str:
    n, fixed = f.fix
    if "owner" in fixed:
        return "owner"
    pool = [g for g in findings if g is not f and g.reviewers == fixed
            and (g.round == n if n is not None else g.round <= f.round)]
    if not pool:
        raise Unconvertible([f"a finding in round {f.round} is from a fix to "
                             f"{'R%d ' % n if n is not None else ''}{' '.join(sorted(fixed))}, "
                             "and no finding of the record is that"])
    return ids[id(pool[0])]


def to_record(ref: str, bodies: dict[str, str]) -> review.Record:
    """The model's record for the pull request `ref`, whose body is `bodies[ref]`: `bodies` also
    holds the open pull requests that may be `Recorded on` it, whose lines are merged in. Raises
    `Unconvertible` with every reason where the old record cannot be read whole, and
    `review.RecordError` where the model refuses what was built."""
    text = _section_text(bodies[ref])
    if not text:
        raise Unconvertible(["there is no Review rounds section, or it is empty"])
    if none_owed(text):
        reason = " ".join(re.sub(r"^\s*[-*]?\s*none owed\s*[:—–-]*\s*", "", text, flags=re.I).split())
        return review.finalize(review.Record(review.VERSION, review.Change(ref, "none", reason or "no reason given"),
                                             None, (ref,), (), (), None))
    holder = recorded_on(text)
    if holder is not None and not readable(text):
        return review.finalize(review.Record(review.VERSION, review.Change(ref, "rounds", None), holder, (), (), (), None))
    if holder is not None:
        raise Unconvertible([f"its lines are merged into the record of {holder}, which holds the cost lines: "
                             f"convert {holder}"])
    deps = _dependents(ref, bodies)
    parsed = [_parse(text, ref)]
    for dep in deps:
        dep_text = _section_text(bodies[dep])
        if readable(dep_text):
            try:
                parsed.append(_parse(dep_text, dep))
            except Unconvertible as exc:
                raise Unconvertible([f"{dep}: {r}" for r in exc.reasons]) from exc
    reasons: list[str] = []
    owner = _owner(parsed, reasons)
    if reasons:
        raise Unconvertible(reasons)
    changes = (ref, *deps)
    documents, paths = [], {}
    for p in parsed:
        for path, f in p.docs:
            change = p.ref
            if cross := re.fullmatch(r"([\w.-]+/[\w.-]+):.+", path):
                where = cross.group(1)
                match = [d for d in deps if d.rsplit("#", 1)[0] == where]
                if len(match) != 1:
                    raise Unconvertible([f"the document {path} is in another repository, "
                                         "and no one pull request there is Recorded on this one"])
                change = match[0]
            documents.append(review.Document(path, change, f["type"], f["change"], int(f["words"]), int(f["lines"]),
                                             int(f["places"]), f["last review"], int(f["terms added"])))
    findings = [f for p in parsed for f in p.findings]
    costs = [c for p in parsed for c in p.costs]
    numbers = sorted({f.round for f in findings} | {c.round for c in costs})
    ids, rounds = {}, []
    for n in numbers:
        for k, f in enumerate((f for f in findings if f.round == n), 1):
            ids[id(f)] = f"R{n}-{k}"
    for n in numbers:
        runs = tuple(review.Run(reviewer, 1, c.scope, tokens, count, estimate)
                     for c in costs if c.round == n for reviewer, tokens, estimate, count in c.runs)
        made = tuple(review.Finding(ids[id(f)], tuple((who, 1) for who in sorted(f.reviewers)), f.rule, f.text, f.scope, f.count,
                                    _fix_target(f, findings, ids) if f.fix else None, f.on_resume, f.missed_in)
                     for f in findings if f.round == n)
        rounds.append(review.Round(n, runs, made))
    record = review.Record(review.VERSION, review.Change(ref, "rounds", None), None, changes, tuple(documents),
                           tuple(rounds), owner)
    return review.finalize(record)


# ==========================================================================
# What it does to pull requests
# ==========================================================================

@dataclass
class Outcome:
    ref: str
    status: str                       # "converted", "already", "none" (no section) or "untouched"
    record: review.Record | None = None
    reasons: list[str] = field(default_factory=list)
    body: str | None = None           # the new body, for a converted one


def convert_one(ref: str, bodies: dict[str, str]) -> Outcome:
    body = bodies[ref]
    text = _section_text(body)
    if not text:
        return Outcome(ref, "none")
    if not review.problems(body):
        return Outcome(ref, "already")
    if "<!-- review-record" in text:
        return Outcome(ref, "untouched", reasons=["it holds a data block that does not read: " + review.problems(body)[0]])
    if review.section(body) is None or without_footers(review.section(body)) != text:
        return Outcome(ref, "untouched", reasons=["the section is not under a `## Review rounds` heading the model reads"])
    try:
        record = to_record(ref, bodies)
        new = review.splice_section(body, record)
    except Unconvertible as exc:
        return Outcome(ref, "untouched", reasons=exc.reasons)
    except review.RecordError as exc:
        return Outcome(ref, "untouched", reasons=[f"the model refuses the result: {exc}"])
    return Outcome(ref, "converted", record, body=new)


def convert_all(bodies: dict[str, str]) -> list[Outcome]:
    """Every pull request of `bodies` (the open ones). A pull request `Recorded on` another that is
    being converted waits for it: it is converted only where its holder was, so no pair is left
    half in each form."""
    outcomes = {ref: convert_one(ref, bodies) for ref in bodies}
    for ref, outcome in outcomes.items():
        holder = recorded_on(_section_text(bodies[ref]))
        if outcome.status == "untouched" and holder in outcomes and outcomes[ref].reasons and \
                outcomes[ref].reasons[0].startswith("its lines are merged into"):
            if outcomes[holder].status == "converted":
                outcomes[ref] = _as_holder(ref, bodies, holder)
            else:
                outcomes[ref].reasons = [f"its holder {holder} is left untouched: "
                                         + "; ".join(outcomes[holder].reasons)]
        elif outcome.status == "converted" and holder in outcomes and outcomes[holder].status == "untouched":
            outcomes[ref] = Outcome(ref, "untouched", reasons=[f"its holder {holder} is left untouched: "
                                                               + "; ".join(outcomes[holder].reasons)])
    return list(outcomes.values())


def _as_holder(ref: str, bodies: dict[str, str], holder: str) -> Outcome:
    record = review.finalize(review.Record(review.VERSION, review.Change(ref, "rounds", None), holder, (), (), (), None))
    return Outcome(ref, "converted", record, body=review.splice_section(bodies[ref], record))


# --------------------------------------------------------------------------
# R12: version 1 records upgraded to version 2
# --------------------------------------------------------------------------

def upgrade_json(json_text: str) -> review.Record | None:
    """The version 2 record a version 1 record's JSON upgrades to, or None where it is version 2
    already. Refused (`review.RecordError`) where it is neither, or the upgrade does not load."""
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise review.RecordError(f"the data block is not JSON: {exc.msg}") from exc
    if not isinstance(data, dict) or type(data.get("version")) is not int:
        raise review.RecordError("the data block has no version")
    if data["version"] == review.VERSION:
        return None
    if data["version"] != 1:
        raise review.RecordError(f"it is version {data['version']}, not 1")
    try:
        data["version"] = review.VERSION
        for rnd in data["rounds"]:
            for run in rnd["runs"]:
                run["ordinal"] = 1
            for f in rnd["findings"]:
                f["reviewers"] = [[who, 1] for who in f["reviewers"]]
    except (KeyError, TypeError) as exc:
        raise review.RecordError(f"it is not the version 1 model: {exc!r}") from exc
    return review.load(json.dumps(data))


def _block_json(text: str) -> str | None:
    """The JSON of the one `<!-- review-record {json} -->` block in a section's text, or None."""
    text = owes.without_trailing_footers(text)
    start = text.find(review.BLOCK_OPEN)
    end = text.find(review.BLOCK_CLOSE, start)
    if start < 0 or end < 0 or text.count("<!-- review-record") != 1 or text[:start].strip():
        return None
    return text[start + len(review.BLOCK_OPEN):end]


def _swap_json(text: str, at: int, record: review.Record) -> str:
    """`text` with the JSON of the data block found from offset `at` replaced by the record's, every other
    byte kept."""
    start = text.index(review.BLOCK_OPEN, at) + len(review.BLOCK_OPEN)
    end = text.index(review.BLOCK_CLOSE, start)
    return text[:start] + review.dump(record) + " " + text[end:]


def upgrade_one(ref: str, body: str) -> Outcome:
    """The pull request body's record upgraded: "converted" with the new body, "already" where it is
    version 2, "none" with no section, or "untouched" with the reasons. Only the record's JSON changes;
    the new body must read as the upgraded record, its view the one already there."""
    text = review.section(body)
    if text is None or not without_footers(text):
        return Outcome(ref, "none")
    block = _block_json(text)
    if block is None:
        return Outcome(ref, "untouched", reasons=["the section holds no single review-record data block"])
    try:
        record = upgrade_json(block)
        if record is None:
            return Outcome(ref, "already")
        lines = review._split_keep(body)
        span = review._section_span(lines)
        new = _swap_json(body, sum(len(line) for line in lines[:span[0]]), record)
        if review.problems(new) or review.read(new) != record:
            raise review.RecordError("the view after the data block is not the one the record renders as, "
                                     "or the body does not read back as the record")
        return Outcome(ref, "converted", record, body=new)
    except review.RecordError as exc:
        return Outcome(ref, "untouched", reasons=[f"it does not upgrade to version {review.VERSION}: {exc}"])


def upgrade_note(text: str) -> tuple[str, list[Outcome]]:
    """The note file's text with each record upgraded, and an outcome for each record bullet. Only each
    record's JSON changes."""
    outcomes = []
    for line in text.replace("\r\n", "\n").split("\n"):
        ref = review.note_ref(line)
        if ref is None:
            continue
        try:
            inner = review.note_section(text, ref)
            block = None if inner is None else _block_json(inner)
            if block is None:
                outcomes.append(Outcome(ref, "untouched", reasons=["the entry holds no single review-record data block"]))
                continue
            record = upgrade_json(block)
            if record is None:
                outcomes.append(Outcome(ref, "already"))
                continue
            offset, at = 0, None
            for raw in text.split("\n"):
                if review.note_ref(raw.rstrip("\r")) == ref:
                    at = offset
                    break
                offset += len(raw) + 1
            new = _swap_json(text, at, record)
            if review.current_note(new, ref) != record:
                raise review.RecordError("the view after the data block is not the one the record renders as, "
                                         "or the note does not read back as the record")
            text = new
            outcomes.append(Outcome(ref, "converted", record))
        except review.RecordError as exc:
            outcomes.append(Outcome(ref, "untouched", reasons=[f"it does not upgrade to version {review.VERSION}: {exc}"]))
    return text, outcomes


def open_bodies() -> dict[str, str]:
    """The body of every open pull request of the repositories the digest reads."""
    out = {}
    for repository in dict.fromkeys([profile.repository_name(), *profile.watched_repositories()]):
        for raw in rest_list(f"repos/{repository}/pulls?state=open"):
            out[f"{repository}#{raw['number']}"] = raw.get("body") or ""
    return out


def merged_bodies(since: str) -> tuple[dict[str, str], tuple[str, ...]]:
    """The body of every pull request merged on or after `since` into any base, in the repositories the
    digest reads (the digest's own source for the week's merged pull requests), and the repositories
    that could not be read."""
    found = merged_pull_requests(since)
    return {f"{p.repository}#{p.number}": p.body for p in found}, tuple(getattr(found, "unread", ()))


def report(outcome: Outcome, write: bool, bodies: dict[str, str], patch: bool = True, upgrade: bool = False) -> None:
    ref = outcome.ref
    if outcome.status == "converted":
        print(f"== {ref}: {'converted' if write else 'would convert'}")
        print(review.compose(outcome.record))
        if write and patch:
            owner, name, number = PR_REF.fullmatch(ref).groups()
            rest_patch(f"repos/{owner}/{name}/pulls/{number}", {"body": outcome.body})
    elif outcome.status == "untouched":
        print(f"== {ref}: left untouched" + ("" if upgrade else ", not fully readable"))
        for reason in outcome.reasons:
            print(f"   - {reason}")
    elif outcome.status == "already":
        print(f"== {ref}: already in the model's form")
    else:
        print(f"== {ref}: no Review rounds section")


def upgrade_main(args) -> int:
    try:
        if args.note is not None:
            path = Path(args.note)
            try:
                old = path.read_text()
            except OSError as exc:
                print(f"review-convert.py: cannot read {args.note}: {exc.strerror}", file=sys.stderr)
                return 2
            new, outcomes = upgrade_note(old)
            for outcome in outcomes:
                report(outcome, args.write, {}, patch=False, upgrade=True)
            if args.write and new != old:
                spare = path.with_name(path.name + ".upgrade-tmp")
                spare.write_text(new)
                os.replace(spare, path)      # the file is the old text or the new, never half of it
            return 0
        unread: tuple[str, ...] = ()
        if args.open:
            bodies = open_bodies()
        elif args.merged_since is not None:
            bodies, unread = merged_bodies(args.merged_since)
        else:
            owner, name, number = PR_REF.fullmatch(args.pr).groups()
            data = rest_get(f"repos/{owner}/{name}/pulls/{number}")
            if data is None:
                print(f"review-convert.py: there is no pull request {args.pr}", file=sys.stderr)
                return 2
            bodies = {args.pr: data.get("body") or ""}
        for ref, body in bodies.items():
            outcome = upgrade_one(ref, body)
            report(outcome, args.write, bodies, upgrade=True)
        if unread:
            print(f"review-convert.py: could not read every merged pull request: {', '.join(map(str, unread))}; "
                  "run it again", file=sys.stderr)
            return 2
    except Unavailable as exc:
        print(f"review-convert.py: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2
    return 0


def main(argv=None) -> int:
    ap = Parser(prog="review-convert.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--pr", metavar="OWNER/REPO#N", help="convert this pull request")
    which.add_argument("--open", action="store_true", help="convert every open pull request")
    which.add_argument("--merged-since", metavar="YYYY-MM-DD", help="with --upgrade, upgrade the pull requests "
                       "merged on or after this date")
    which.add_argument("--note", metavar="PATH", help="with --upgrade, upgrade each note record in this file")
    ap.add_argument("--upgrade", action="store_true", help="upgrade version 1 records to version 2 (R12), not old forms")
    ap.add_argument("--write", action="store_true", help="write the new body through REST (the file for --note); "
                                                          "without it, print only")
    args = ap.parse_args(argv)
    if (args.note is not None or args.merged_since is not None) and not args.upgrade:
        ap.error("--note and --merged-since take --upgrade")
    if args.merged_since is not None:
        try:
            date.fromisoformat(args.merged_since)
        except ValueError:
            ap.error(f"--merged-since takes a date YYYY-MM-DD, not {args.merged_since!r}")
    if args.pr is not None and not PR_REF.fullmatch(args.pr):
        ap.error(f"--pr takes OWNER/REPO#N, not {args.pr!r}")
    if args.upgrade:
        return upgrade_main(args)
    try:
        if args.open:
            bodies = open_bodies()
            outcomes = convert_all(bodies)
        else:
            owner, name, number = PR_REF.fullmatch(args.pr).groups()
            data = rest_get(f"repos/{owner}/{name}/pulls/{number}")
            if data is None:
                print(f"review-convert.py: there is no pull request {args.pr}", file=sys.stderr)
                return 2
            bodies = {**open_bodies(), args.pr: data.get("body") or ""}
            outcomes = [o for o in convert_all(bodies) if o.ref == args.pr]
        # a pull request recorded on a holder is written after its holder, whose new body it then finds
        for outcome in sorted(outcomes, key=lambda o: o.status == "converted" and o.record.holder is not None):
            if (args.write and outcome.status == "converted" and outcome.record.holder in bodies
                    and review.problems(bodies[outcome.record.holder])):
                outcome = Outcome(outcome.ref, "untouched", reasons=[
                    f"it is Recorded on {outcome.record.holder}, still in the old form: convert that one first"])
            report(outcome, args.write, bodies)
            if args.write and outcome.status == "converted":
                bodies[outcome.ref] = outcome.body
    except Unavailable as exc:
        print(f"review-convert.py: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2
    return 0


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
