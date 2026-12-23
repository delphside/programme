"""The review model: one record of one review, in one module.

Designed in `programme/records/2.5-changes/programme-tooling/372-review-record/`.
A review record is this model written down: in a pull request body's `## Review
rounds` section it is a hidden data block, `<!-- review-record {json} -->`, first
in the section, then a blank line, then the view `render` writes from it. The
data is the record; the view is for a person to read, and no reader parses it.
`read` refuses a view that differs from `render` of its data, so a hand edit is
refused and every change goes through the one writer.

    load(json_text) -> Record     the data, refused with one `RecordError` unless it is exactly the model
    dump(record) -> str           one line of JSON, sorted keys, no `-->` in it
    render(record) -> str         the view
    section(body) -> str | None   the text under `## Review rounds`
    read(body) -> Record          the block in the section, and its view checked
    problems(body, files)         what `board-review-record.py` reports; empty when the record is good

The helper's write commands build on the same data, still with no I/O (the script
reads and writes, measures and runs git):

    parse_report(text) -> Report          a reviewer agent's report: its last `review-findings` block
    parse_judgments(data) -> Judgments    Claude's judgments for a round, strictly read
    measure_targets(record, judgments, change)  the (path, change) pairs whose size is to be measured
    add_round(...) -> Record              the record with one more Round
    set_owner, add_owner_finding, none_owed, recorded_on, add_change   the other commands' records
    splice_section(body, record) -> str   the body with the section replaced or added, every other byte kept
    current(body) -> Record | None        the record held, or None for no section or an empty one
    current_note / splice_note            the same for a commit's bullet in a note file

Only `version` 2 is read. No I/O happens here.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Any, Mapping, Sequence

from . import owes
from .cli import PR_REF, REPO

VERSION = 2
HEADING = "Review rounds"
BLOCK_OPEN = "<!-- review-record "
BLOCK_CLOSE = "-->"

OWES = ("rounds", "none")
TYPES = ("rule", "procedure", "reference", "design", "record", "template", "agent", "skill", "readme",
         "runbook", "code")
KINDS = ("correction", "applied", "new-rule", "new-term", "new-procedure", "code")
REVIEWERS = ("reader", "truth", "change", "reference")
RESULTS = ("not reviewed", "reviewed, none", "findings")

_SHA = "[0-9a-f]{40}"
_REF = re.compile(rf"{REPO}(?:#[1-9]\d*|@{_SHA})")
# A commit straight to `main`, `OWNER/REPO@SHA`: group 1 the repository, group 2 the SHA.
COMMIT_REF = re.compile(rf"({REPO})@({_SHA})")
# A note's top-level bullet that holds a record: `- OWNER/REPO@SHA` or `- OWNER/REPO#N`.
_NOTE_BULLET = re.compile(rf"- ({_REF.pattern})\s*")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_FINDING_ID = re.compile(r"R(\d+)-([1-9]\d*)")


class RecordError(ValueError):
    """The record cannot be read, with a plain reason."""


# --------------------------------------------------------------------------
# the model
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Change:
    ref: str                  # owner/repo#N, or owner/repo@<40-hex sha> for a commit straight to main
    owes: str                 # "rounds" or "none"
    reason: str | None        # non-empty when `owes` is "none", else None


@dataclass(frozen=True)
class Document:
    path: str
    change: str               # one of the record's `changes`
    type: str
    kind: str
    words: int
    lines: int
    places: int
    last_review: str          # YYYY-MM-DD or "never"
    terms_added: int


@dataclass(frozen=True)
class Run:
    reviewer: str
    ordinal: int              # 1 for the first reviewer of its kind and scope in a round, 2 for a second, independent one
    scope: str | None         # a document's path, or None for the whole review
    tokens: int
    runs: int
    estimate: int | None      # 0 to 100; None for the reference reviewer


@dataclass(frozen=True)
class Finding:
    id: str                   # R<n>-<k>
    reviewers: tuple[tuple[str, int], ...]  # a set of (reviewer, ordinal), each naming a Run of the round, stored sorted
    rule: str
    text: str
    document: str | None
    count: int
    caused_by: str | None     # another finding's id, "owner", or None
    on_resume: bool
    missed_in: int | None     # a round number lower than this finding's, or None


@dataclass(frozen=True)
class Round:
    n: int
    runs: tuple[Run, ...]
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class OwnerFinding:
    rule: str
    text: str
    count: int
    after_merge: str | None   # a date, or None


@dataclass(frozen=True)
class Owner:
    result: str               # "not reviewed", "reviewed, none" or "findings"
    findings: tuple[OwnerFinding, ...]


@dataclass(frozen=True)
class Record:
    version: int
    change: Change
    holder: str | None        # the owner/repo#N holding the review, or None when this change does
    changes: tuple[str, ...]  # every change the review covers, this one's own ref first
    documents: tuple[Document, ...]
    rounds: tuple[Round, ...]
    owner: Owner | None


# --------------------------------------------------------------------------
# load: strict reading of the data
# --------------------------------------------------------------------------

def _fail(where: str, why: str):
    raise RecordError(f"{where}: {why}")


def _keys(data: Any, keys: Sequence[str], where: str) -> Mapping[str, Any]:
    if not isinstance(data, dict):
        _fail(where, f"must be an object, not {type(data).__name__}")
    unknown, missing = sorted(set(data) - set(keys)), [k for k in keys if k not in data]
    if unknown:
        _fail(where, f"unknown key {', '.join(unknown)}")
    if missing:
        _fail(where, f"missing key {', '.join(missing)}")
    return data


def _str(value: Any, where: str, *, null: bool = False, pattern: re.Pattern | None = None,
         choices: Sequence[str] | None = None) -> str | None:
    if value is None and null:
        return None
    if not isinstance(value, str):
        _fail(where, f"must be a string{' or null' if null else ''}, not {_show(value)}")
    if not value.strip():
        _fail(where, "must not be empty")
    if choices is not None and value not in choices:
        _fail(where, f"must be one of {', '.join(choices)}, not {value!r}")
    if pattern is not None and not pattern.fullmatch(value):
        _fail(where, f"is not in the form expected, {value!r}")
    return value


def _int(value: Any, where: str, *, low: int, high: int | None = None, null: bool = False) -> int | None:
    if value is None and null:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        _fail(where, f"must be a whole number{' or null' if null else ''}, not {_show(value)}")
    if value < low or (high is not None and value > high):
        _fail(where, f"must be {low} to {high}, not {value}" if high is not None else f"must be at least {low}, not {value}")
    return value


def _bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        _fail(where, f"must be true or false, not {_show(value)}")
    return value


def _list(value: Any, where: str) -> list:
    if not isinstance(value, list):
        _fail(where, f"must be a list, not {_show(value)}")
    return value


def _date(value: Any, where: str, *, never: bool = False, null: bool = False) -> str | None:
    if value is None and null:
        return None
    if never and value == "never":
        return value
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        _fail(where, f"must be a date YYYY-MM-DD{', or never' if never else ''}{', or null' if null else ''}, "
                     f"not {_show(value)}")
    try:
        date.fromisoformat(value)
    except ValueError:
        _fail(where, f"is not a real date: {value}")
    return value


def _show(value: Any) -> str:
    text = json.dumps(value) if isinstance(value, (str, int, float, bool, type(None), list, dict)) else repr(value)
    return text if len(text) <= 40 else text[:37] + "..."


def _no_repeats(_pairs):
    keys = [k for k, _ in _pairs]
    repeated = sorted({k for k in keys if keys.count(k) > 1})
    if repeated:
        raise RecordError(f"a key is given twice: {', '.join(repeated)}")
    return dict(_pairs)


def load(json_text: str) -> Record:
    """The record the JSON holds, or one `RecordError` saying why it is not one."""
    try:
        data = json.loads(json_text, object_pairs_hook=_no_repeats)
    except json.JSONDecodeError as exc:
        raise RecordError(f"the data block is not JSON: {exc.msg} (at character {exc.pos})") from exc
    if not isinstance(data, dict):
        _fail("record", "must be an object")
    if "version" in data and (type(data["version"]) is not int or data["version"] != VERSION):
        _fail("version", f"is {_show(data['version'])}; only version {VERSION} is read")
    top = _keys(data, ("version", "change", "holder", "changes", "documents", "rounds", "owner"), "record")
    c = _keys(top["change"], ("ref", "owes", "reason"), "change")
    change = Change(_str(c["ref"], "change.ref", pattern=_REF), _str(c["owes"], "change.owes", choices=OWES),
                    _str(c["reason"], "change.reason", null=True))
    holder = _str(top["holder"], "holder", null=True, pattern=PR_REF)
    changes = tuple(_str(r, f"changes[{i}]", pattern=_REF) for i, r in enumerate(_list(top["changes"], "changes")))
    documents = tuple(_document(d, i) for i, d in enumerate(_list(top["documents"], "documents")))
    rounds = tuple(_round(r, i) for i, r in enumerate(_list(top["rounds"], "rounds")))
    owner = None if top["owner"] is None else _owner(top["owner"])
    record = Record(VERSION, change, holder, changes, documents, rounds, owner)
    _check(record)
    return record


def _document(data: Any, i: int) -> Document:
    where = f"documents[{i}]"
    d = _keys(data, ("path", "change", "type", "kind", "words", "lines", "places", "last_review", "terms_added"), where)
    return Document(_str(d["path"], f"{where}.path"), _str(d["change"], f"{where}.change", pattern=_REF),
                    _str(d["type"], f"{where}.type", choices=TYPES), _str(d["kind"], f"{where}.kind", choices=KINDS),
                    _int(d["words"], f"{where}.words", low=0), _int(d["lines"], f"{where}.lines", low=0),
                    _int(d["places"], f"{where}.places", low=0),
                    _date(d["last_review"], f"{where}.last_review", never=True),
                    _int(d["terms_added"], f"{where}.terms_added", low=0))


def _round(data: Any, i: int) -> Round:
    where = f"rounds[{i}]"
    d = _keys(data, ("n", "runs", "findings"), where)
    n = _int(d["n"], f"{where}.n", low=0)
    runs = tuple(_run(r, f"{where}.runs[{j}]") for j, r in enumerate(_list(d["runs"], f"{where}.runs")))
    findings = tuple(_finding(f, f"{where}.findings[{j}]") for j, f in enumerate(_list(d["findings"], f"{where}.findings")))
    return Round(n, runs, findings)


def _run(data: Any, where: str) -> Run:
    d = _keys(data, ("reviewer", "ordinal", "scope", "tokens", "runs", "estimate"), where)
    return Run(_str(d["reviewer"], f"{where}.reviewer", choices=REVIEWERS), _int(d["ordinal"], f"{where}.ordinal", low=1),
               _str(d["scope"], f"{where}.scope", null=True),
               _int(d["tokens"], f"{where}.tokens", low=1), _int(d["runs"], f"{where}.runs", low=1),
               _int(d["estimate"], f"{where}.estimate", low=0, high=100, null=True))


def _finding(data: Any, where: str) -> Finding:
    d = _keys(data, ("id", "reviewers", "rule", "text", "document", "count", "caused_by", "on_resume", "missed_in"), where)
    reviewers = tuple(_pair(r, f"{where}.reviewers[{j}]") for j, r in enumerate(_list(d["reviewers"], f"{where}.reviewers")))
    return Finding(_str(d["id"], f"{where}.id", pattern=_FINDING_ID), reviewers, _str(d["rule"], f"{where}.rule"),
                   _str(d["text"], f"{where}.text"), _str(d["document"], f"{where}.document", null=True),
                   _int(d["count"], f"{where}.count", low=1), _str(d["caused_by"], f"{where}.caused_by", null=True),
                   _bool(d["on_resume"], f"{where}.on_resume"), _int(d["missed_in"], f"{where}.missed_in", low=0, null=True))


def _pair(data: Any, where: str) -> tuple[str, int]:
    if not isinstance(data, list) or len(data) != 2:
        _fail(where, f"must be [reviewer, ordinal], not {_show(data)}")
    return (_str(data[0], f"{where} reviewer", choices=REVIEWERS), _int(data[1], f"{where} ordinal", low=1))


def _owner(data: Any) -> Owner:
    d = _keys(data, ("result", "findings"), "owner")
    findings = []
    for j, f in enumerate(_list(d["findings"], "owner.findings")):
        where = f"owner.findings[{j}]"
        f = _keys(f, ("rule", "text", "count", "after_merge"), where)
        findings.append(OwnerFinding(_str(f["rule"], f"{where}.rule"), _str(f["text"], f"{where}.text"),
                                     _int(f["count"], f"{where}.count", low=1),
                                     _date(f["after_merge"], f"{where}.after_merge", null=True)))
    return Owner(_str(d["result"], "owner.result", choices=RESULTS), tuple(findings))


# --------------------------------------------------------------------------
# the rules between the fields
# --------------------------------------------------------------------------

def _check(r: Record) -> None:
    ref = r.change.ref
    if (r.change.owes == "none") != (r.change.reason is not None):
        _fail("change.reason", "must be given when `owes` is none, and null otherwise")
    if r.holder is not None:
        if r.holder == ref:
            _fail("holder", "is this change's own ref")
        if r.change.owes == "none":
            _fail("holder", "a change owing none has no review to be recorded on another")
        if r.changes or r.documents or r.rounds or r.owner is not None:
            _fail("holder", "a record held by another change has no changes, documents, rounds or owner of its own")
        return
    if not r.changes or r.changes[0] != ref:
        _fail("changes", "must list this change's own ref first")
    if len(set(r.changes)) != len(r.changes):
        _fail("changes", "names a change twice")
    if r.change.owes == "none":
        if r.changes != (ref,) or r.documents or r.rounds or r.owner is not None:
            _fail("change", "a change owing none has only its own ref in changes, and no documents, rounds or owner")
        return
    if r.owner is None:
        _fail("owner", "a review held by this change needs the owner's result")
    if not r.documents:
        _fail("documents", "a review of rounds needs at least one document")
    if not r.rounds:
        _fail("rounds", "a review of rounds needs at least one round")
    paths = [d.path for d in r.documents]
    if len(set(paths)) != len(paths):
        _fail("documents", "names a path twice")
    for d in r.documents:
        if d.change not in r.changes:
            _fail(f"documents {d.path}", f"belongs to {d.change}, which is not one of the changes")
    _check_rounds(r, set(paths))
    _check_owner(r.owner)


def _check_rounds(r: Record, paths: set[str]) -> None:
    previous, ids, order = -1, {}, {}
    for rnd in r.rounds:
        where = f"round {rnd.n}"
        if rnd.n <= previous:
            _fail("rounds", f"must be in order of n with none twice, and round {rnd.n} is not")
        previous = rnd.n
        if not rnd.runs:
            _fail(where, "has no run")
        seen = set()
        for run in rnd.runs:
            if run.scope is not None and run.scope not in paths:
                _fail(where, f"a run's scope {run.scope} is not one of the documents")
            if (run.reviewer, run.scope, run.ordinal) in seen:
                _fail(where, f"{label(run.reviewer, run.ordinal)} has two runs for the same scope; a run is written "
                             f"once for its reviewer, scope and ordinal")
            seen.add((run.reviewer, run.scope, run.ordinal))
            if rnd.n == 0 and (run.reviewer != "reference" or run.ordinal != 1):
                _fail(where, f"round 0 is the reference reviewer's, ordinal 1, not {label(run.reviewer, run.ordinal)}'s")
            if run.reviewer == "reference" and run.estimate is not None:
                _fail(where, "the reference reviewer's run has no estimate")
            if run.reviewer != "reference" and run.estimate is None:
                _fail(where, f"{run.reviewer}'s run needs an estimate")
        ordinals: dict[tuple[str, str | None], set[int]] = {}
        for run in rnd.runs:
            ordinals.setdefault((run.reviewer, run.scope), set()).add(run.ordinal)
        for (who, scope), got in ordinals.items():
            if got != set(range(1, len(got) + 1)):
                _fail(where, f"the ordinals of {who}'s runs for {'the whole review' if scope is None else scope} are "
                             f"{', '.join(map(str, sorted(got)))}; they run 1 to {len(got)} with no gap")
        ran = {(run.reviewer, run.ordinal) for run in rnd.runs}
        for f in rnd.findings:
            m = _FINDING_ID.fullmatch(f.id)
            if int(m.group(1)) != rnd.n:
                _fail(f.id, f"is in round {rnd.n}")
            if f.id in ids:
                _fail(f.id, "is used twice")
            ids[f.id], order[f.id] = rnd.n, f
            if not f.reviewers or list(f.reviewers) != sorted(set(f.reviewers)):
                _fail(f.id, "reviewers must be a non-empty set of [reviewer, ordinal], written sorted")
            if rnd.n == 0 and set(f.reviewers) != {("reference", 1)}:
                _fail(f.id, "round 0 has only the reference reviewer's findings")
            for who in f.reviewers:
                if who not in ran:
                    _fail(f.id, f"{label(*who)} has no run in round {rnd.n}")
            if f.document is not None and f.document not in paths:
                _fail(f.id, f"document {f.document} is not one of the documents")
            if f.missed_in is not None and f.missed_in >= rnd.n:
                _fail(f.id, f"missed_in must be a round before {rnd.n}")
    for f in order.values():
        _check_cause(f, ids, order)


def _check_cause(f: Finding, ids: Mapping[str, int], order: Mapping[str, Finding]) -> None:
    seen, cur = {f.id}, f
    while cur.caused_by not in (None, "owner"):
        target = cur.caused_by
        if target not in ids:
            _fail(cur.id, f"caused_by names {target}, which is no finding")
        if target in seen:
            _fail(cur.id, "caused_by leads back to itself")
        if ids[target] > ids[cur.id]:
            _fail(cur.id, f"caused_by names {target}, from a later round")
        seen.add(target)
        cur = order[target]


def _check_owner(o: Owner) -> None:
    if (o.result == "findings") != bool(o.findings):
        _fail("owner", "findings are given when, and only when, the result is `findings`")


# --------------------------------------------------------------------------
# dump
# --------------------------------------------------------------------------

def dump(record: Record) -> str:
    """The record as one line of JSON with sorted keys, refused (`RecordError`) if it
    is no valid record. `-->` (and `--!>`) in a string is written `--\\u003e`, and `<!--`
    `\\u003c!--`, the same string in JSON, so an HTML comment holding the line cannot end
    early and the block's own opening is the only one."""
    _check(record)
    text = json.dumps(asdict(record), sort_keys=True, separators=(",", ":"))
    return re.sub(r"--(!?)>", r"--\1\\u003e", text).replace("<!--", "\\u003c!--")


# --------------------------------------------------------------------------
# render: the view
# --------------------------------------------------------------------------

def _plain(text: str) -> str:
    """Text for the view: on one line, with nothing in it the data block's syntax."""
    text = " ".join(text.split())
    for old, new in (("<!--", "< !--"), ("-->", "-- >"), ("{", "("), ("}", ")")):
        text = text.replace(old, new)
    return text


def _k(tokens: int) -> str:
    text = f"{tokens / 1000:.1f}"
    return (text[:-2] if text.endswith(".0") else text) + "k"


def label(reviewer: str, ordinal: int) -> str:
    """How the view writes a reviewer: its name for ordinal 1, else the name and ordinal (`change 2`)."""
    return reviewer if ordinal == 1 else f"{reviewer} {ordinal}"


def _cost(runs: Sequence[Run]) -> str:
    parts = []
    for run in runs:
        part = f"{label(run.reviewer, run.ordinal)} {_k(run.tokens)}"
        if run.estimate is not None:
            part += f", {run.estimate}%"
        if run.runs > 1:
            part += f", {run.runs} runs"
        parts.append(part)
    return "; ".join(parts)


def _finding_line(f: Finding, rnd: int, by_id: Mapping[str, tuple[int, Finding]]) -> str:
    line = f"- R{rnd} {label(*f.reviewers[0])} — {_plain(f.rule)} — {_plain(f.text)}"
    if len(f.reviewers) > 1:
        line += f" (also {', '.join(label(*w) for w in f.reviewers[1:])})"
    if f.count > 1:
        line += f" (count {f.count})"
    if f.caused_by == "owner":
        line += " (from a fix to owner)"
    elif f.caused_by is not None:
        n, cause = by_id[f.caused_by]
        line += f" (from a fix to R{n} {', '.join(label(*w) for w in cause.reviewers)})"
    if f.on_resume:
        line += " (on resume)"
    if f.missed_in is not None:
        line += f" (missed in R{f.missed_in})"
    return line


def _doc_line(d: Document, several_changes: bool) -> str:
    line = (f"- doc: {_plain(d.path)}; type {d.type}; words {d.words}; change {d.kind}; lines {d.lines}; "
            f"places {d.places}; last review {d.last_review}; terms added {d.terms_added}")
    return line + (f"; in {d.change}" if several_changes else "")


def render(record: Record) -> str:
    """The view of the record, plain text, the same text for the same data. It holds
    no data block syntax: `{`, `}` and `<!--` in the data are written otherwise."""
    if record.holder is not None:
        return f"Recorded on {record.holder}"
    if record.change.owes == "none":
        return f"None owed: {_plain(record.change.reason or '')}"
    by_id = {f.id: (rnd.n, f) for rnd in record.rounds for f in rnd.findings}

    def lines(scope: str | None) -> list[str]:
        """Each round's lines for the whole review (scope None) or for one document."""
        out = []
        for rnd in record.rounds:
            runs = [r for r in rnd.runs if r.scope == scope]
            found = [f for f in rnd.findings if f.document == scope]
            if not runs and not found:
                continue
            out += [_finding_line(f, rnd.n, by_id) for f in found]
            if runs and not (rnd.findings if scope is None else found):
                out.append(f"- R{rnd.n} none")
            if runs:
                out.append(f"- R{rnd.n} cost: {_cost(runs)}")
        return out

    out = lines(None)
    several = len(record.documents) > 1
    for d in record.documents:
        if several:
            out += ["", f"#### {_plain(d.path)}"]
        out += [_doc_line(d, len(record.changes) > 1), *lines(d.path)]
    owner = record.owner
    if several:
        out.append("")
    if owner.result != "findings":
        out.append(f"- owner — {owner.result}")
    for f in owner.findings:
        line = f"- owner — {_plain(f.rule)} — {_plain(f.text)}"
        if f.count > 1:
            line += f" (count {f.count})"
        if f.after_merge is not None:
            line += f" (after merge, {f.after_merge})"
        out.append(line)
    return "\n".join(out).lstrip("\n")      # no whole-review line before the first document's heading leaves it first


# --------------------------------------------------------------------------
# reading a pull request body
# --------------------------------------------------------------------------

_HEADING = re.compile(r"^(#{1,2})\s+(.*?)\s*$")
_FENCE = owes.FENCE


def section(body: str | None) -> str | None:
    """The text under the `## Review rounds` heading, up to the next heading of level
    1 or 2 outside a code fence, or None where the body has no such heading. Line
    endings are `\\n`."""
    lines = (body or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    inside, out, fenced = False, [], False
    for line in lines:
        if _FENCE.match(line):
            fenced = not fenced
        m = None if fenced else _HEADING.match(line)
        if inside:
            if m:
                break
            out.append(line)
        elif m and len(m.group(1)) == 2 and m.group(2).lower() == HEADING.lower():
            inside = True
    return "\n".join(out).strip() if inside else None


def holds_section(body: str | None) -> bool:
    """Whether the body has a `## Review rounds` section with something in it besides the
    footer lines a body ends with: the one test for an empty section."""
    text = section(body)
    return text is not None and bool(owes.without_footers(text))


def read(body: str | None, *, view: bool = True) -> Record:
    """The record in the body's `## Review rounds` section: its one data block, loaded,
    with the visible text after it the same as `render` of the data. Refused with a
    `RecordError` where there is no section, no block or two, text before the block,
    data that is not the model, or a view that differs. With `view` false the view is not
    compared: only `repair` reads so, to write the view again from data it can read."""
    text = section(body)
    if text is None:
        raise RecordError("there is no Review rounds section")
    text = owes.without_trailing_footers(text)
    if not text:
        raise RecordError("the Review rounds section is empty")
    opens = text.count("<!-- review-record")
    if opens == 0:
        raise RecordError("the section has no review-record data block (`<!-- review-record {...} -->`), "
                          "so it is not a record the digest can read; a helper write command takes "
                          "--replace-old to replace an old-form section with one")
    if opens > 1:
        raise RecordError(f"the section has {opens} review-record data blocks; it takes one")
    start = text.index("<!-- review-record")
    if text[:start].strip():
        raise RecordError("the section has text before its data block; the block comes first")
    if not text.startswith(BLOCK_OPEN, start):
        raise RecordError("the data block is not written `<!-- review-record {json} -->`")
    end = text.find(BLOCK_CLOSE, start)
    if end < 0:
        raise RecordError("the data block has no closing `-->`")
    record = load(text[start + len(BLOCK_OPEN):end])
    visible = text[end + len(BLOCK_CLOSE):].strip("\n").rstrip()
    if view and visible != render(record):
        raise RecordError("the text after the data block is not what the data renders as, so it was edited by hand; "
                          "change the record with the helper, which writes both")
    return record


def compose(record: Record) -> str:
    """The section's text for the record: the data block, a blank line, the view."""
    return f"{BLOCK_OPEN}{dump(record)} {BLOCK_CLOSE}\n\n{render(record)}"


def problems(body: str | None, files: Sequence[str] | None = None, ref: str | None = None) -> list[str]:
    """What the body leaves the record unreadable by, one sentence each; empty when it
    is good. A body with no section, or an empty one, is judged by the files it changes
    where they are known: where all of them owe no rounds (`owes.owes_no_rounds`) it
    is no finding. A section is judged only by `read`, and, where `ref` (the pull request
    the body belongs to, `OWNER/REPO#N`) is given, by whether the record is that change's."""
    if not holds_section(body):
        if files is None:
            return ["there is no Review rounds section, or it is empty"]
        if owes.owes_no_rounds(files):
            return []
        owing = owes.owing(files)[:3]
        return ["there is no Review rounds section, or it is empty"
                + (f", and these changed files owe a record: {', '.join(owing)}" if owing else "")]
    try:
        record = read(body)
    except RecordError as exc:
        return [str(exc)]
    if ref is not None and not belongs_to(record, ref):
        return [not_for(record, ref)]
    return []


def belongs_to(record: Record, ref: str) -> bool:
    """Whether the record is `ref`'s own (`OWNER/REPO#N` or `OWNER/REPO@SHA`, as GitHub spells it,
    so without regard to case): the one test of a record on a change, for the check, the digest and
    `repair`."""
    return record.change.ref.casefold() == ref.casefold()


def not_for(record: Record, ref: str) -> str:
    """The sentence for a record that is not `ref`'s."""
    return (f"the record is for {record.change.ref}, not for this change, {ref}; "
            "a record is written for the change it is on")


# --------------------------------------------------------------------------
# the helper's write commands: building the new record
# --------------------------------------------------------------------------

MAX_BODY = 65536          # GitHub's limit on a pull request body, in characters
GRADES = ("material", "minor")
EVIDENCE = ("verified", "inferred")


def finalize(record: Record) -> Record:
    """The record, written and read back: refused with a `RecordError` unless `load` accepts what
    `dump` writes of it, so no field is taken on trust."""
    return load(dump(record))


@dataclass(frozen=True)
class ReportFinding:
    id: str
    document: str | None
    rule: str
    text: str
    grade: str
    evidence: str


@dataclass(frozen=True)
class Report:
    reviewer: str
    estimate: int | None      # None for the reference reviewer, whatever it gave
    findings: Mapping[str, ReportFinding]
    name: str = ""            # the report file's basename, which names it where a reviewer has several


_OPEN_FINDINGS = re.compile(r"^\s*```json review-findings\s*$")
_CLOSE_FENCE = re.compile(r"^\s*```\s*$")


def parse_report(text: str) -> Report:
    """A reviewer agent's report: the last fenced block opened with ```` ```json review-findings ````,
    `{"reviewer", "estimate", "findings": [{"id", "document", "rule", "text", "grade", "evidence"}]}`.
    Refused with a `RecordError` where there is none, it is not closed, or it is not that."""
    lines = text.replace("\r\n", "\n").split("\n")
    opens = [i for i, line in enumerate(lines) if _OPEN_FINDINGS.match(line)]
    if not opens:
        raise RecordError("the report has no findings block (a fenced block opened with ```json review-findings)")
    rest = lines[opens[-1] + 1:]
    close = next((i for i, line in enumerate(rest) if _CLOSE_FENCE.match(line)), None)
    if close is None:
        raise RecordError("the report's findings block is not closed")
    try:
        data = json.loads("\n".join(rest[:close]), object_pairs_hook=_no_repeats)
    except json.JSONDecodeError as exc:
        raise RecordError(f"the report's findings block is not JSON: {exc.msg} (at character {exc.pos})") from exc
    d = _keys(data, ("reviewer", "estimate", "findings"), "findings block")
    reviewer = _str(d["reviewer"], "findings block reviewer", choices=REVIEWERS)
    estimate = _int(d["estimate"], "findings block estimate", low=0, high=100, null=True)
    if estimate is None and reviewer != "reference":
        raise RecordError(f"findings block estimate: the {reviewer} reviewer gives one, 0 to 100, not null")
    found: dict[str, ReportFinding] = {}
    for i, raw in enumerate(_list(d["findings"], "findings block findings")):
        where = f"findings block findings[{i}]"
        f = _keys(raw, ("id", "document", "rule", "text", "grade", "evidence"), where)
        fid = _str(f["id"], f"{where}.id")
        if fid in found:
            raise RecordError(f"{where}.id: {fid!r} is used twice in the report")
        found[fid] = ReportFinding(fid, _str(f["document"], f"{where}.document", null=True),
                                   _str(f["rule"], f"{where}.rule"), _str(f["text"], f"{where}.text"),
                                   _str(f["grade"], f"{where}.grade", choices=GRADES),
                                   _str(f["evidence"], f"{where}.evidence", choices=EVIDENCE))
    return Report(reviewer, None if reviewer == "reference" else estimate, found)


@dataclass(frozen=True)
class JDocument:
    path: str
    change: str
    type: str
    kind: str
    last_review: str
    terms_added: int


@dataclass(frozen=True)
class JRun:
    reviewer: str
    scope: str | None
    tokens: int
    runs: int
    ordinal: int = 1
    reports: tuple[str, ...] = ()   # the basenames of its reports: the first's estimate is the run's, the rest are resumed checks


@dataclass(frozen=True)
class JFinding:
    sources: tuple[tuple[str, str], ...]     # (reviewer, id in that reviewer's report)
    overrides: Mapping[str, Any]             # any of rule, text, document, as given
    count: int
    caused_by: str | None                    # an id, "owner", "#<index>" or None
    on_resume: bool
    missed_in: int | None


@dataclass(frozen=True)
class Judgments:
    documents: tuple[JDocument, ...]
    runs: tuple[JRun, ...]
    findings: tuple[JFinding, ...]


def parse_judgments(data: Any) -> Judgments:
    """Claude's judgments, strictly: an unknown or missing key, or a figure that is not a whole
    number (`"1,200k"`, `1.2`), is refused."""
    d = _keys(data, ("documents", "runs", "findings"), "judgments")
    documents = []
    for i, raw in enumerate(_list(d["documents"], "judgments documents")):
        where = f"judgments documents[{i}]"
        x = _keys(raw, ("path", "change", "type", "kind", "last_review", "terms_added"), where)
        documents.append(JDocument(_str(x["path"], f"{where}.path"), _str(x["change"], f"{where}.change", pattern=_REF),
                                   _str(x["type"], f"{where}.type", choices=TYPES),
                                   _str(x["kind"], f"{where}.kind", choices=KINDS),
                                   _date(x["last_review"], f"{where}.last_review", never=True),
                                   _int(x["terms_added"], f"{where}.terms_added", low=0)))
    runs = []
    for i, raw in enumerate(_list(d["runs"], "judgments runs")):
        where = f"judgments runs[{i}]"
        optional_keys = tuple(k for k in ("report", "ordinal") if isinstance(raw, dict) and k in raw)
        x = _keys(raw, ("reviewer", "scope", "tokens", "runs", *optional_keys), where)
        named = x.get("report")
        if isinstance(named, list):
            names = tuple(_str(n, f"{where}.report[{k}]") for k, n in enumerate(named))
            if not names:
                _fail(f"{where}.report", "must name at least one report where it is a list")
            if len(set(names)) != len(names):
                _fail(f"{where}.report", "names a report twice")
        else:
            names = () if named is None else (_str(named, f"{where}.report"),)
        runs.append(JRun(_str(x["reviewer"], f"{where}.reviewer", choices=REVIEWERS),
                         _str(x["scope"], f"{where}.scope", null=True),
                         _int(x["tokens"], f"{where}.tokens (whole tokens)", low=1),
                         _int(x["runs"], f"{where}.runs", low=len(names) or 1),
                         _int(x.get("ordinal", 1), f"{where}.ordinal", low=1), names))
    findings = []
    optional = ("rule", "text", "document", "count", "caused_by", "on_resume", "missed_in")
    for i, raw in enumerate(_list(d["findings"], "judgments findings")):
        where = f"judgments findings[{i}]"
        if not isinstance(raw, dict):
            _fail(where, "must be an object")
        unknown = sorted(set(raw) - {"from", *optional})
        if unknown:
            _fail(where, f"unknown key {', '.join(unknown)}")
        if "from" not in raw:
            _fail(where, "missing key from")
        pairs = []
        for j, pair in enumerate(_list(raw["from"], f"{where}.from")):
            if not isinstance(pair, list) or len(pair) != 2:
                _fail(f"{where}.from[{j}]", "must be [reviewer, finding id]")
            pairs.append((_str(pair[0], f"{where}.from[{j}] reviewer", choices=REVIEWERS),
                          _str(pair[1], f"{where}.from[{j}] id")))
        if not pairs:
            _fail(f"{where}.from", "must name at least one report finding")
        over = {}
        for key in ("rule", "text"):
            if key in raw:
                over[key] = _str(raw[key], f"{where}.{key}")
        if "document" in raw:
            over["document"] = _str(raw["document"], f"{where}.document", null=True)
        findings.append(JFinding(tuple(pairs), over, _int(raw.get("count", 1), f"{where}.count", low=1),
                                 _str(raw.get("caused_by"), f"{where}.caused_by", null=True),
                                 _bool(raw.get("on_resume", False), f"{where}.on_resume"),
                                 _int(raw.get("missed_in"), f"{where}.missed_in", low=0, null=True)))
    return Judgments(tuple(documents), tuple(runs), tuple(findings))


def holds_rounds(record: Record | None) -> bool:
    """Whether the record is a review held on this change, with rounds."""
    return record is not None and record.holder is None and record.change.owes == "rounds" and bool(record.rounds)


def measure_targets(record: Record | None, judgments: Judgments) -> list[tuple[str, str]]:
    """The (path, change) of each document to measure: those the record holds, again, and those
    the judgments bring for the first time."""
    held = list(record.documents) if holds_rounds(record) else []
    seen = {d.path for d in held}
    return [(d.path, d.change) for d in held] + [(d.path, d.change) for d in judgments.documents if d.path not in seen]


def _starting(record: Record | None, change: str) -> Record:
    """The record to add to: the one held, or a new one where the section is absent or owes none."""
    if record is not None and record.holder is not None:
        raise RecordError(f"this change's review is recorded on {record.holder}; add its rounds there")
    if record is not None and record.change.ref != change:
        raise RecordError(f"the record is for {record.change.ref}, not {change}")
    if holds_rounds(record):
        return record
    return Record(VERSION, Change(change, "rounds", None), None, (change,), (), (), Owner("not reviewed", ()))


def check_open_to_rounds(record: Record | None, change: str) -> None:
    """Refuse, before anything is measured, where `change` cannot take a round: its review is
    recorded on another change, or it is not this change's record."""
    _starting(record, change)


def add_round(record: Record | None, change: str, n: int, reports: Sequence[Report], judgments: Judgments,
              measures: Mapping[str, tuple[int, int, int]]) -> Record:
    """The record with Round `n` added from the reports and the judgments, `measures` giving
    (words, lines, places) for each of `measure_targets`. Round numbers are only added, never
    rewritten; a finding is recorded only where the judgments list it."""
    base = _starting(record, change)
    if any(r.n == n for r in base.rounds):
        raise RecordError(f"round {n} is already in the record; rounds are added, never rewritten")
    by_reviewer: dict[str, list[Report]] = {}
    names = [rep.name for rep in reports]
    for rep in reports:
        by_reviewer.setdefault(rep.reviewer, []).append(rep)
    if len(set(names)) != len(names):
        dup = sorted({x for x in names if names.count(x) > 1})
        raise RecordError(f"two reports have the file name {', '.join(map(repr, dup))}; a report is named by its file name")

    def size(path: str) -> tuple[int, int, int]:
        if path not in measures:
            raise RecordError(f"{path} was not measured")
        return measures[path]

    documents = [replace(d, **dict(zip(("words", "lines", "places"), size(d.path)))) for d in base.documents]
    held = {d.path for d in documents}
    for j in judgments.documents:
        if j.path not in held:
            words, lines, places = size(j.path)
            documents.append(Document(j.path, j.change, j.type, j.kind, words, lines, places, j.last_review, j.terms_added))
            held.add(j.path)
    runs = []
    named: set[tuple[str, str]] = set()
    ordinal_of: dict[tuple[str, str], int] = {}     # (reviewer, report name) -> the ordinal of the run naming it
    unnamed: list[tuple[str, int]] = []             # runs naming no report
    for j in judgments.runs:
        mine = by_reviewer.get(j.reviewer)
        if not mine:
            raise RecordError(f"a run is given for the {j.reviewer} reviewer, who has no report")
        if j.reports:
            chosen = []
            for name in j.reports:
                hit = [r for r in mine if r.name == name]
                if not hit:
                    raise RecordError(f"a {j.reviewer} run names the report {name!r}, which is none of that reviewer's")
                chosen.append(hit[0])
            report = chosen[0]
        elif len(mine) > 1:
            raise RecordError(f"the {j.reviewer} reviewer has {len(mine)} reports; a run says which with \"report\": "
                              f"{', '.join(repr(r.name) for r in mine)}")
        else:
            report = mine[0]
        for each in chosen if j.reports else [report]:
            if (j.reviewer, each.name) in named:
                raise RecordError(f"the {j.reviewer} report {each.name!r} is named by two runs")
            named.add((j.reviewer, each.name))
            ordinal_of[(j.reviewer, each.name)] = j.ordinal
        if not j.reports:
            unnamed.append((j.reviewer, j.ordinal))
        runs.append(Run(j.reviewer, j.ordinal, j.scope, j.tokens, j.runs, report.estimate))
    for who, mine in by_reviewer.items():
        if len(mine) == 1 and not any(r.reviewer == who for r in runs):
            raise RecordError(f"the {who} reviewer has a report and no run in the judgments")
        for r in mine:
            if (who, r.name) not in named:
                raise RecordError(f"the {who} report {r.name!r} is named by no run")
    for who in by_reviewer:
        ordinals = {run.ordinal for run in runs if run.reviewer == who}
        if len(ordinals) > 1 and any(u[0] == who for u in unnamed):
            raise RecordError(f"the {who} reviewer has runs of ordinals {', '.join(map(str, sorted(ordinals)))}; "
                              f"each run names its reports with \"report\"")
    ids = [f"R{n}-{k}" for k in range(1, len(judgments.findings) + 1)]
    used: set[tuple[str, str, str]] = set()
    findings = []

    def pick(who: str, fid: str, where: str) -> tuple[Report, ReportFinding]:
        mine = by_reviewer.get(who)
        if not mine:
            raise RecordError(f"{where}: there is no report from the {who} reviewer")
        if len(mine) == 1:
            report, plain = mine[0], fid
        else:
            hit = [r for r in mine if fid.startswith(r.name + "#")]
            if not hit:
                raise RecordError(f"{where}: the {who} reviewer has {len(mine)} reports, so {fid!r} is ambiguous; "
                                  f"write <report file name>#<id>")
            report, plain = max(hit, key=lambda r: len(r.name)), None
            plain = fid[len(report.name) + 1:]
        if plain not in report.findings:
            raise RecordError(f"{where}: the {who} report holds no finding {fid!r}")
        return report, report.findings[plain]

    for i, j in enumerate(judgments.findings):
        where = f"judgments findings[{i}]"
        picked = []
        pairs = set()
        for who, fid in j.sources:
            report, found = pick(who, fid, where)
            key = (who, report.name, found.id)
            if key in used:
                raise RecordError(f"{where}: the {who} finding {fid!r} is judged twice")
            used.add(key)
            picked.append(found)
            if (who, report.name) in ordinal_of:
                pairs.add((who, ordinal_of[(who, report.name)]))
            else:
                only = {run.ordinal for run in runs if run.reviewer == who}
                if len(only) != 1:
                    raise RecordError(f"{where}: the {who} report {report.name!r} is named by no run, so its "
                                      f"finding has no ordinal")
                pairs.add((who, only.pop()))
        first = picked[0]
        caused = j.caused_by
        if caused is not None and caused.startswith("#"):
            if not re.fullmatch(r"#(0|[1-9]\d*)", caused) or int(caused[1:]) >= len(ids):
                raise RecordError(f"{where}.caused_by: {caused} names no entry of this file")
            caused = ids[int(caused[1:])]
        findings.append(Finding(ids[i], tuple(sorted(pairs)),
                                j.overrides.get("rule", first.rule), j.overrides.get("text", first.text),
                                j.overrides["document"] if "document" in j.overrides else first.document,
                                j.count, caused, j.on_resume, j.missed_in))
    rounds = tuple(sorted((*base.rounds, Round(n, tuple(runs), tuple(findings))), key=lambda r: r.n))
    return finalize(replace(base, documents=tuple(documents), rounds=rounds))


def _held(record: Record | None, what: str) -> Record:
    if not holds_rounds(record):
        raise RecordError(f"there is no review of rounds on this change to {what}")
    return record


def set_owner(record: Record | None, result: str) -> Record:
    """The owner's result `not reviewed` or `reviewed, none`; refused where his findings are recorded."""
    held = _held(record, "set the owner's result on")
    if held.owner.findings:
        raise RecordError("the owner's findings are recorded; a result is not set over them")
    return finalize(replace(held, owner=Owner(result, ())))


def add_owner_finding(record: Record | None, rule: str, text: str, count: int, after_merge: str | None) -> Record:
    """The record with the owner's finding added, or the record itself where a finding with the
    same rule, text and `after_merge` is already there, so the same command run again adds nothing."""
    held = _held(record, "add the owner's finding to")
    finding = OwnerFinding(rule, text, count, after_merge)
    if any((f.rule, f.text, f.after_merge) == (rule, text, after_merge) for f in held.owner.findings):
        return held
    return finalize(replace(held, owner=Owner("findings", (*held.owner.findings, finding))))


def leave_holder(holder: Record | None, change: str) -> Record | None:
    """The holder's record without `change` among its changes, or None where there is nothing to
    change: it holds no rounds, or does not list it. Refused (`RecordError`) where a document of
    the holder's belongs to `change`, as the record would then be false."""
    if not holds_rounds(holder) or change not in holder.changes or change == holder.change.ref:
        return None
    try:
        return finalize(replace(holder, changes=tuple(c for c in holder.changes if c != change)))
    except RecordError as exc:
        raise RecordError(f"{change} cannot be taken out of {holder.change.ref}'s changes: {exc}") from exc


def none_owed(record: Record | None, change: str, reason: str) -> Record:
    if holds_rounds(record):
        raise RecordError("this change already holds rounds, so it cannot be marked as owing none")
    return finalize(Record(VERSION, Change(change, "none", reason), None, (change,), (), (), None))


def recorded_on(record: Record | None, change: str, holder: str) -> Record:
    """This change's record where its review is held on `holder`."""
    if holds_rounds(record):
        raise RecordError("this change already holds rounds, so its review cannot be recorded on another")
    return finalize(Record(VERSION, Change(change, "rounds", None), holder, (), (), (), None))


def add_change(holder: Record | None, change: str) -> Record:
    """The holder's record with `change` among its changes."""
    held = _held(holder, "record another change on")
    if change in held.changes:
        return held
    return finalize(replace(held, changes=(*held.changes, change)))


# --------------------------------------------------------------------------
# the helper's write commands: where the record sits
# --------------------------------------------------------------------------

def _split_keep(text: str) -> list[str]:
    return re.split(r"(?<=\n)", text)[:-1] if text.endswith("\n") else re.split(r"(?<=\n)", text)


def _section_span(lines: Sequence[str]) -> tuple[int, int] | None:
    """The line numbers of the `## Review rounds` heading and of the heading after its section
    (or the number of lines), as `section` reads them."""
    start, fenced = None, False
    for i, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if _FENCE.match(line):
            fenced = not fenced
        m = None if fenced else _HEADING.match(line)
        if start is not None:
            if m:
                return start, i
        elif m and len(m.group(1)) == 2 and m.group(2).lower() == HEADING.lower():
            start = i
    return None if start is None else (start, len(lines))


def old_form(body: str | None) -> str | None:
    """The text of the body's section where it is not empty and holds no data block, so it is an
    old-form section and no record; else None. A section with a data block, however broken, is a
    record and is never old-form."""
    if not holds_section(body):
        return None
    text = owes.without_trailing_footers(section(body))
    return None if "<!-- review-record" in text else text


def current(body: str | None, *, view: bool = True) -> Record | None:
    """The record the body holds, or None where it has no section or an empty one. A section that
    is there and is no record is refused (`RecordError`), so no writer overwrites what it cannot read;
    a writer asked to replace an old-form one (`old_form`) does not ask."""
    return read(body, view=view) if holds_section(body) else None


def _with_ending(text: str, ending: str) -> str:
    return text.replace("\n", ending) if ending != "\n" else text


def splice_section(body: str | None, record: Record) -> str:
    """The body with its `## Review rounds` section replaced by the record's, or added at the end,
    every other byte kept. The footer lines a section ends with (`owes.without_footers`) are kept,
    after the record. The body is read back and must give the record."""
    body = body or ""
    lines = _split_keep(body)
    span = _section_span(lines)
    composed = compose(record)
    if span is None:
        glue = "" if not body else ("\n" if not body.endswith("\n") else "") + "\n"
        new = f"{body}{glue}## {HEADING}\n\n{composed}\n"
    else:
        start, end = span
        heading = lines[start]
        ending = "\r\n" if heading.endswith("\r\n") else "\n"
        footers, fenced = [], False
        for raw in lines[start + 1:end]:
            line = raw.rstrip("\r\n")
            if owes.FENCE.match(line):
                fenced = not fenced
            if not fenced and owes.is_footer(line):
                footers.append(line)
        block = "\n" + composed + "\n" + ("".join("\n" + f for f in footers) + "\n" if footers else "")
        block = _with_ending(block, ending) + (ending if end < len(lines) else "")
        if not heading.endswith("\n"):
            heading += ending
        new = "".join(lines[:start]) + heading + block + "".join(lines[end:])
    if read(new) != record:
        raise RecordError("the section as written does not read back as the record (it holds a heading or fence the "
                          "record's text cannot sit in); nothing was written")
    return new


def too_long(body: str) -> bool:
    return len(body) > MAX_BODY


def note_ref(line: str) -> str | None:
    """The ref of a note's top-level bullet that holds a record, `- OWNER/REPO@SHA` for a commit
    straight to `main` or `- OWNER/REPO#N` for a pull request's owner findings after its merge,
    else None."""
    m = _NOTE_BULLET.fullmatch(line)
    return m.group(1) if m else None


def note_section(text: str, ref: str) -> str | None:
    """The record's text under the `- REF` bullet of a note, dedented, or None where there is none."""
    found = _note_span(text, ref)
    if found is None:
        return None
    lines, start, end = found
    inner = "\n".join(line[2:] if line.startswith("  ") else line for line in lines[start:end]).strip()
    return inner or None


def _note_span(text: str, ref: str) -> tuple[list[str], int, int] | None:
    """The lines of a note, and the line numbers after the `- REF` bullet's line to the last
    non-blank line of its entry (exclusive), or None where the note has no such bullet."""
    lines = text.replace("\r\n", "\n").split("\n")
    at = [i for i, line in enumerate(lines) if note_ref(line) == ref]
    if not at:
        return None
    if len(at) > 1:
        raise RecordError(f"the note has {len(at)} bullets for {ref}; it takes one")
    end = at[0] + 1
    for j in range(at[0] + 1, len(lines)):
        if lines[j].strip() and not lines[j].startswith(" "):
            break
        if lines[j].strip():
            end = j + 1
    return lines, at[0] + 1, end


def old_form_note(text: str, ref: str) -> str | None:
    """`old_form` for the entry under a note's `- REF` bullet."""
    inner = note_section(text, ref)
    return None if inner is None else old_form(f"## {HEADING}\n\n{inner}\n")


def current_note(text: str, ref: str, *, view: bool = True) -> Record | None:
    """The record under the `- REF` bullet of a note (its lines indented two spaces), or None where
    the bullet is absent or has nothing under it."""
    inner = note_section(text, ref)
    return None if inner is None else current(f"## {HEADING}\n\n{inner}\n", view=view)


def splice_note(text: str, ref: str, record: Record) -> str:
    """The note with the record under its `- REF` bullet, the bullet added at the end where absent."""
    indented = "\n".join(("  " + line) if line else "" for line in compose(record).split("\n"))
    found = _note_span(text, ref)
    if found is None:
        lead = text if not text or text.endswith("\n") else text + "\n"
        new = f"{lead}{chr(10) if lead.strip() else ''}- {ref}\n{indented}\n"
    else:
        lines, start, end = found
        new = "\n".join([*lines[:start], indented, *lines[end:]])
        if not new.endswith("\n"):
            new += "\n"
    if current_note(new, ref) != record:
        raise RecordError("the note as written does not read back as the record; nothing was written")
    return new
