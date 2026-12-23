#!/usr/bin/env python3
"""board-review-record.py — the review record's check, and the helper that writes it.

    board-review-record.py [check] ...      what the section leaves the digest unable to read (below)
    board-review-record.py round ...        add a Round from the reviewers' reports and Claude's judgments
    board-review-record.py owner ...        set the owner's result, or add one of his findings
    board-review-record.py recorded-on ...  record this change on the review another holds
    board-review-record.py none-owed ...    record that this change owes no rounds
    board-review-record.py repair ...       write the view again from a data block that reads

With no command it is `check`, exactly as it was. Each write command takes `--pr OWNER/REPO#N`,
or `--note PATH --commit OWNER/REPO@SHA` for a commit straight to `main` (its record is under the
note's top-level `- OWNER/REPO@SHA` bullet, indented two spaces, the bullet added at the end where
absent); `-h` after a command says the rest. A write reads the body by REST, replaces or adds
the `## Review rounds` section, keeps every other byte, and writes it back by REST. Each takes
`--replace-old`: where the section holds text that is no record (an old-form one: it has no data
block), the command replaces it, printing the old text on stderr first; without the flag it refuses,
and a section with a data block, however broken, is never replaced. A write refuses, writing nothing,
and exits 1 for a business reason (a round already recorded, a judgment naming no finding, a result
that cannot be set), 2 for a technical one (a file, git or GitHub refusing) and 75 where a retry may
work; it exits 3 where an error follows its pivot (below). `round`:

    round --round N --reports FILE... --judgments FILE [--repo-root OWNER/REPO=PATH ...] [--base REV] [--head REV]

  Each report ends with a ```json review-findings block (`.claude/agents-common.md` *The findings block*); the
  judgments file is JSON, `{"documents": [...], "runs": [...], "findings": [...]}`: `documents`
  the first time a path appears (`path`, `change`, `type`, `kind`, `last_review`, `terms_added`),
  `runs` (`reviewer`, `scope`, `tokens` as a whole number, `runs`, `ordinal` where the run is a
  second, independent reviewer of the same reviewer and scope (2, then 3; 1 where left out), and
  `report`, a report's file name or a list of them, the first the reviewer's own and the rest its
  resumed checks, where the reviewer has several: `runs` is then at least the number of reports;
  a finding's reviewer takes the ordinal of the run naming the report it is from, so a reviewer
  with runs of two ordinals names each run's reports), `findings` each with `from`, a
  list of `[reviewer, id]` pairs and optionally `rule`, `text`, `document`, `count`, `caused_by` (an
  id, `"owner"`, or `"#<index>"`, the 0-based place of another entry of this list), `on_resume`,
  `missed_in`. Only the findings listed are recorded. A reviewer may give several reports (one per document, say): a `from` id is then `<report file name>#<id>`, a plain id is refused, and each run names its report. `words`, `lines`
  and `places` are measured, from git and `wc`: a pull request's documents (this change's, and another
  pull request's from its `--repo-root` checkout) against the pull request itself, read by REST: the
  file at its `head.sha`, and `git diff -U0 BASE...HEAD` with BASE the merge base of its `base.sha` and
  `head.sha`, not the checkout's `HEAD` or `origin/main`; a commit not in the checkout is fetched from
  `origin`, and the command refuses where that fails. The change's own documents are measured in the
  current directory, another change's in its checkout, whether in another repository or this one (the
  change's own checkout must be given: this directory is only for its own change). A document of a pull
  request that has merged keeps the sizes an earlier round recorded and is not measured again; one first
  seen after the merge is measured as above. For this change `--head` names the commit
  instead (with `--base`, default the merge base with `origin/main`), and `--base` alone replaces only the
  merge base. A commit straight to
  `main` (`--commit OWNER/REPO@SHA`) is `SHA^` and `SHA`.
  A document the change deletes is recorded with 0 words and its removed lines. Documents already held are measured
  again, as above.

    owner (--not-reviewed | --none | --finding RULE TEXT [--count N]) [--after-merge YYYY-MM-DD]
    owner --pr OWNER/REPO#N --finding RULE TEXT [--count N] --after-merge YYYY-MM-DD --note PATH
                                            also writes the record under the note's `- OWNER/REPO#N`
                                            bullet, after the pull request is written
                                            (a finding already recorded, with the same rule, text
                                            and date, is not added again, and the command says so)
    recorded-on --holder OWNER/REPO#N       also adds this change to the holder's changes, written first
                                            (and takes it out of a previous holder's, before that)
    none-owed --reason TEXT                 over a record held on another change, takes this change
                                            out of that holder's changes first
    repair [--pr OWNER/REPO#N --note PATH]  where the data block reads and is a valid record but the
                                            view differs (a hand edit of the view), writes the view
                                            again from the data; refuses anything else

The check:

    board-review-record.py < body-file                  # a pull request body on stdin
    board-review-record.py --pr OWNER/REPO#N            # the body, read through GitHub's REST API,
                                                        # from an application's checkout, whose
                                                        # profile sets the read's time limit
    board-review-record.py --files-from PATH ...        # the paths the pull request changes, one per
                                                        # line (blank lines ignored); with --pr and
                                                        # no --files-from they are read through REST
    board-review-record.py --ref OWNER/REPO#N ...       # also refuse a record written for another change
    board-review-record.py --exit-code ...              # exit 1 when it finds anything

Reads the section through the review model (`board/review.py`), which takes one
form: a `<!-- review-record {json} -->` data block first in the `## Review
rounds` section, then a blank line, then the view the model renders from it
(docs/1.1 *The review record*). It prints one line per finding, `WARN review
record: <finding>`, or `ok review record` when there is none. It refuses a
section with no data block or with two, text before the block, data that is
not valid JSON, is of another `version` than 2 or is not the model (an unknown,
missing or mistyped key, or fields that contradict each other), and a view that
differs from what the data renders as, so a hand edit is refused. The older line
forms, `None owed`, `Recorded on` and the round lines, are refused too, as a
section with no data block. A pull request with no section, or an empty one, is
judged as before: it passes where every changed file owes no review rounds
(`owes.owes_no_rounds`, from the programme file's `review_record`) and is a
finding otherwise, naming up to three changed files that owe a record; with the
files not given, a missing section is a finding.

A check run to report, so it exits 0 whatever it finds, unless it is asked for
a gate with --exit-code, as `.github/workflows/review-record.yml` does
(docs/1.10):

    0   completed, with findings or without; with --exit-code, without
    1   with --exit-code only: it found something
    2   could not judge: GitHub refused the read, or there is no such pull request,
        or the --files-from file cannot be read
    64  usage error: a bad flag, or a --pr that is not OWNER/REPO#N
    70  unexpected error (`profile.run`)
    75  could not judge, and a retry may work: GitHub did not answer in time

The check changes nothing, so it has no pivot. A write command's pivot is the write that makes the
change live: the pull request's body, or the note where there is no pull request; `recorded-on`
writes the holder first, and puts it back if this change's write then fails. Only `owner --pr ...
--note` has a step after its pivot, the note; if that fails the pull request is already written, the
command exits 3 saying so, and running the same command again is safe: the finding is not added a
second time and the note is written. It refuses a note bullet holding text that is no record unless
`--replace-old` is given.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import re
import subprocess
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile  # noqa: E402
from board.cli import EX_BUSINESS, EX_ERRORS, EX_PERMANENT, EX_TEMPFAIL, PR_REF, REPO, Parser  # noqa: E402
from board import review  # noqa: E402
from board.sources import Unavailable, pull_files, rest_get, rest_patch, run_detached  # noqa: E402

COMMANDS = ("check", "round", "owner", "recorded-on", "none-owed", "repair")
COMMIT_REF = review.COMMIT_REF
GIT_TIMEOUT = 60


def pull(pr: str) -> dict:
    """The pull request's JSON through REST."""
    owner, name, number = PR_REF.fullmatch(pr).groups()
    data = rest_get(f"repos/{owner}/{name}/pulls/{number}")
    if data is None:
        raise Unavailable(f"there is no pull request {pr}")
    return data


def _body(pr: str | None) -> str:
    """The body to judge: stdin, or the pull request's through REST."""
    if pr is None:
        return sys.stdin.read()
    return pull(pr).get("body") or ""


def _files(pr: str | None, path: str | None) -> list[str] | None:
    """The paths the pull request changes: from the file `path` where given, else
    through REST for `pr`, else unknown (None)."""
    if path is not None:
        try:
            lines = Path(path).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as exc:
            raise Unavailable(f"cannot read the list of changed files {path}: {exc}") from exc
        return [line.strip() for line in lines if line.strip()]
    if pr is None:
        return None
    owner, name, number = PR_REF.fullmatch(pr).groups()
    return list(pull_files(f"{owner}/{name}", int(number)))


def check(argv: list[str]) -> int:
    ap = Parser(prog="board-review-record.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pr", metavar="OWNER/REPO#N", help="read this pull request's body instead of stdin")
    ap.add_argument("--files-from", metavar="PATH",
                    help="a file of the paths the pull request changes, one per line; with --pr and "
                         "without it they are read through REST, and with neither they are unknown")
    ap.add_argument("--ref", metavar="OWNER/REPO#N",
                    help="the pull request the body belongs to: refuse a record written for another change")
    ap.add_argument("--exit-code", action="store_true", help="exit 1 when it finds anything")
    args = ap.parse_args(argv)
    for flag, value in (("--pr", args.pr), ("--ref", args.ref)):
        if value is not None and not PR_REF.fullmatch(value):
            ap.error(f"{flag} takes OWNER/REPO#N, not {value!r}")
    try:
        files = _files(args.pr, args.files_from)
        body = _body(args.pr)
    except Unavailable as exc:
        print(f"board-review-record.py: cannot judge: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2
    problems = review.problems(body, files, args.ref)
    for problem in problems:
        print(f"WARN review record: {problem}")
    if not problems:
        print("ok review record: the data block reads and its view matches")
    return 1 if problems and args.exit_code else 0


# --------------------------------------------------------------------------
# the write commands
# --------------------------------------------------------------------------

class Refusal(Exception):
    """A write refused for a business reason the user can act on: exit 1."""
    status = EX_BUSINESS


class Failure(Refusal):
    """A write that could not go on for a technical, permanent reason (a file or git failing): exit 2."""
    status = EX_PERMANENT


class AfterPivot(Exception):
    """An error after the write that made the change live: exit 3, saying what was written."""


class Place:
    """Where a record is kept: a pull request's body, or a commit's bullet in a note file."""

    def __init__(self, pr: str | None, note: str | None, commit: str | None, replace_old: bool = False):
        self.pr, self.note, self.commit, self.replace_old = pr, note, commit, replace_old
        self.ref = pr if pr is not None else commit

    def get(self) -> str:
        if self.pr is not None:
            return pull(self.pr).get("body") or ""
        try:
            path = Path(self.note)
            return path.read_text(encoding="utf-8") if path.exists() else ""
        except (OSError, UnicodeDecodeError) as exc:
            raise Unavailable(f"cannot read the note {self.note}: {exc}") from exc

    def record(self, raw: str, view: bool = True):
        """The record held, or None where there is none; with `replace_old`, an old-form section is
        printed on stderr and taken as none. With `view` false its view is not compared (`repair`)."""
        if self.replace_old:
            old = review.old_form(raw) if self.pr is not None else review.old_form_note(raw, self.commit)
            if old is not None:
                print(f"board-review-record.py: replacing the old-form section of {self.ref}, which read:\n{old}",
                      file=sys.stderr)
                return None
        return (review.current(raw, view=view) if self.pr is not None
                else review.current_note(raw, self.commit, view=view))

    def put(self, raw: str, record) -> str:
        new = review.splice_section(raw, record) if self.pr is not None else review.splice_note(raw, self.commit, record)
        if self.pr is not None and review.too_long(new):
            raise review.RecordError(f"the body would be {len(new)} characters, past GitHub's limit of {review.MAX_BODY}")
        return new

    def write(self, text: str) -> None:
        if self.pr is not None:
            owner, name, number = PR_REF.fullmatch(self.pr).groups()
            rest_patch(f"repos/{owner}/{name}/pulls/{number}", {"body": text})
            return
        try:
            target = Path(self.note)
            tmp = target.with_name(target.name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(target)
        except OSError as exc:
            raise Unavailable(f"cannot write the note {self.note}: {exc}") from exc


def _git(cwd: Path, *args: str) -> bytes:
    try:
        run = run_detached(["git", "-C", str(cwd), *args], capture_output=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Failure(f"git could not run in {cwd}: {exc}") from exc
    if run.returncode != 0:
        raise Failure(f"git {' '.join(args[:2])} failed in {cwd}: {run.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return run.stdout


def _has(cwd: Path, rev: str, path: str) -> bool:
    """Whether `path` is in the tree of `rev`."""
    try:
        run = run_detached(["git", "-C", str(cwd), "cat-file", "-e", f"{rev}:{path}"], capture_output=True,
                           timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Failure(f"git could not run in {cwd}: {exc}") from exc
    return run.returncode == 0


def measure(cwd: Path, path: str, base: str | None, head: str) -> tuple[int, int, int]:
    """(words, lines, places) of a document: `wc -w` of the file at `head` (0 for an empty one, and for
    one the change deletes, present at the base and absent at the head); the lines added plus
    removed, and the `@@` hunks, of `git diff -U0 BASE...HEAD -- path`. A path in neither is refused."""
    base = base or _git(cwd, "merge-base", "origin/main", head).decode().strip()
    if _has(cwd, head, path):
        words = len(_git(cwd, "show", f"{head}:{path}").split())
    elif _has(cwd, _git(cwd, "merge-base", base, head).decode().strip(), path):
        words = 0
    else:
        raise Refusal(f"{path} is in neither the base ({base}) nor the head ({head}) of {cwd}")
    diff = _git(cwd, "diff", "-U0", "--no-color", "--no-ext-diff", f"{base}...{head}", "--", path)
    lines = places = 0
    for line in diff.decode("utf-8", "replace").split("\n"):
        if line.startswith("@@"):
            places += 1
        elif places and line[:1] in ("+", "-"):
            lines += 1
    return words, lines, places


def _roots(items: list[str]) -> dict[str, Path]:
    roots = {}
    for item in items:
        repo, sep, where = item.partition("=")
        if not sep or not re.fullmatch(REPO, repo) or not where:
            raise Refusal(f"--repo-root takes OWNER/REPO=PATH, not {item!r}")
        roots[repo] = Path(where)
    return roots


def _checkout(change: str, mine: str, roots: dict[str, Path]) -> tuple[Path, bool]:
    """The checkout of a document's change, and whether it is this change's own: this directory
    holds this change only, so any other change's, in this repository or another, needs `--repo-root`."""
    if change == mine:
        return Path("."), True
    repo = re.split(r"[#@]", change)[0]
    if repo in roots:
        return roots[repo], False
    raise Refusal(f"a document belongs to {change}, whose checkout is not given: add --repo-root {repo}=PATH")


def _read_json(path: str, what: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise Failure(f"cannot read {what} {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise Failure(f"{what} {path} is not JSON: {exc.msg} (at character {exc.pos})") from exc


def _has_commit(cwd: Path, sha: str) -> bool:
    try:
        run = run_detached(["git", "-C", str(cwd), "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True,
                           timeout=GIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Failure(f"git could not run in {cwd}: {exc}") from exc
    return run.returncode == 0


def _span(cwd: Path, pr: str, data: dict) -> tuple[str, str]:
    """The (base, head) of the pull request `pr`, from its own JSON and not from the checkout's
    `origin/main` or `HEAD`: head is `head.sha`, base the merge base of `base.sha` and `head.sha`.
    Both commits must be in the checkout `cwd`; one that is not is fetched from `origin`, and where
    that fails the command fails (exit 2), saying which."""
    head = (data.get("head") or {}).get("sha")
    base = (data.get("base") or {}).get("sha")
    if not head or not base:
        raise Refusal(f"GitHub gave no base and head commits for {pr}, so its documents cannot be measured")
    for sha in (base, head):
        if not _has_commit(cwd, sha):
            try:
                _git(cwd, "fetch", "--quiet", "origin", sha)
            except Failure:
                pass
            if not _has_commit(cwd, sha):
                where = "this directory" if cwd == Path(".") else str(cwd)
                raise Failure(f"{where} has no commit {sha[:12]} of {pr} and could not fetch it from origin; "
                              "run from, or name with --repo-root, a checkout of the pull request's repository")
    return _git(cwd, "merge-base", base, head).decode().strip(), head


def _round(place: Place, raw: str, record, args) -> object:
    review.check_open_to_rounds(record, place.ref)
    reports = []
    for path in args.reports:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise Failure(f"cannot read the report {path}: {exc}") from exc
        try:
            reports.append(replace(review.parse_report(text), name=Path(path).name))
        except review.RecordError as exc:
            raise Refusal(f"report {path}: {exc}") from exc
    judgments = review.parse_judgments(_read_json(args.judgments, "the judgments"))
    roots = _roots(args.repo_root)
    measures = {}
    # a commit straight to main is measured as that commit, whatever HEAD and origin/main now are
    sha = place.commit.split("@")[1] if place.commit else None
    base = args.base or (f"{sha}^" if sha else None)
    head = args.head or (sha or "HEAD")
    held = {(d.path, d.change): d for d in record.documents} if review.holds_rounds(record) else {}
    pulls: dict[str, dict] = {}
    for path, change in review.measure_targets(record, judgments):
        cwd, mine = _checkout(change, place.ref, roots)
        if "@" in change and not mine:  # another commit straight to main: that commit, in its checkout
            other = change.split("@")[1]
            measures[path] = measure(cwd, path, f"{other}^", other)
        elif mine and (place.pr is None or args.head is not None):
            measures[path] = measure(cwd, path, base, head)
        else:
            # a pull request's documents are measured from the pull request: its own base and head
            if change not in pulls:
                pulls[change] = pull(change)
            data = pulls[change]
            earlier = held.get((path, change))
            if earlier is not None and (data.get("merged") or data.get("merged_at")):
                # merged: the sizes of the round before the merge stand, not measured again
                measures[path] = (earlier.words, earlier.lines, earlier.places)
                continue
            span_base, span_head = _span(cwd, change, data)
            measures[path] = measure(cwd, path, (args.base if mine else None) or span_base, span_head)
    return review.add_round(record, place.ref, args.round, reports, judgments, measures)


def _holder_write(holder: str, record_for) -> tuple[Place, str, str]:
    """The holder's place, its body, and the body with `record_for(its record)` in its section, which
    returns None where the holder needs no change. An old-form section on the holder is never
    replaced: it is another change's."""
    place = Place(holder, None, None)
    raw = place.get()
    changed = record_for(place.record(raw))
    return place, raw, raw if changed is None else place.put(raw, changed)


def _rerun(command: str, args, place: Place) -> str:
    """The command that finishes a write left half done, as it was typed."""
    if place.pr is not None:
        parts = ["board-review-record.py", command, "--pr", place.ref]
    else:
        parts = ["board-review-record.py", command, "--note", place.note, "--commit", place.commit]
    if command == "recorded-on":
        parts += ["--holder", args.holder]
    elif command == "none-owed":
        parts += ["--reason", args.reason]
    if getattr(args, "replace_old", False):
        parts.append("--replace-old")
    return shlex.join(parts)


def _write_with_holders(command: str, args, place: Place, new: str, holders) -> None:
    """Write each of `holders` (place, raw, new) in order, then this change's body, the pivot; if the
    pivot fails put the holders back, last first, and where one cannot be put back say which, and the
    command to run again, which finishes the job."""
    done = []
    try:
        for holder, raw, new_raw in holders:
            if new_raw != raw:
                holder.write(new_raw)
                done.append((holder, raw))
        place.write(new)
    except Unavailable:
        for holder, raw in reversed(done):
            try:
                holder.write(raw)
            except Unavailable:
                print(f"board-review-record.py: {holder.ref} was changed for {place.ref} and could not be put back; "
                      f"run `{_rerun(command, args, place)}` again, which finishes it, or restore {holder.ref}'s "
                      "body by hand", file=sys.stderr)
        raise


def write(command: str, args) -> int:
    if command == "repair" and args.pr is not None and args.note is not None:
        place = Place(None, args.note, args.pr)      # an owner's finding after a merge: the note's `- OWNER/REPO#N` bullet
    else:
        place = Place(args.pr, args.note, args.commit, getattr(args, "replace_old", False))
    raw = place.get()
    if command == "repair":
        return repair(place, raw)
    record = place.record(raw)
    already = False
    old_holder = record.holder if record is not None and record.holder is not None else None
    if command == "round":
        new_record = _round(place, raw, record, args)
    elif command == "owner":
        if args.finding:
            new_record = review.add_owner_finding(record, args.finding[0], args.finding[1], args.count, args.after_merge)
            already = new_record is record
            if already:
                print(f"{place.ref} already holds this finding (same rule, text and date), so it is not added again")
        else:
            new_record = review.set_owner(record, "not reviewed" if args.not_reviewed else "reviewed, none")
    elif command == "none-owed":
        new_record = review.none_owed(record, place.ref, args.reason)
    else:
        new_record = review.recorded_on(record, place.ref, args.holder)
    new = place.put(raw, new_record)
    if command in ("recorded-on", "none-owed"):
        holders = []
        if old_holder is not None and old_holder != getattr(args, "holder", None):
            holders.append(_holder_write(old_holder, lambda r: review.leave_holder(r, place.ref)))
        if command == "recorded-on":
            holders.append(_holder_write(args.holder, lambda r: review.add_change(r, place.ref)))
        _write_with_holders(command, args, place, new, holders)
    elif args.pr is not None and args.note is not None:
        # an owner finding after a merge in an earlier week: the pull request (the pivot), then the
        # digest's note. The finding is added once, so the same command run again is safe.
        note = Place(None, args.note, args.pr, args.replace_old)
        note_raw = note.get()
        note.record(note_raw)          # refuses a bullet that is no record, unless --replace-old
        note_new = note.put(note_raw, new_record)
        if not already:
            place.write(new)
        try:
            note.write(note_new)
        except Unavailable as exc:
            raise AfterPivot(f"{place.ref} is written, but the note {args.note} is not ({exc}); run the same "
                             "command again, which is safe: the finding is not added twice") from exc
    elif already:
        return 0
    else:
        place.write(new)
    print(f"wrote review record: {command} on {place.ref}")
    return 0


def repair(place: Place, raw: str) -> int:
    """Write the view again from the data block, where the block reads and is a valid record but
    the view is not what it renders as. Nothing else is repaired."""
    try:
        matched = place.record(raw) is not None
    except review.RecordError:
        matched = False
    if matched:
        print(f"{place.ref}: the record's view already matches its data; nothing to repair")
        return 0
    try:
        record = place.record(raw, view=False)
    except review.RecordError as exc:
        raise review.RecordError(f"the data cannot be repaired by the helper: {exc}") from exc
    if record is None:
        raise review.RecordError("the data cannot be repaired by the helper: there is no record here")
    if not review.belongs_to(record, place.ref):
        raise review.RecordError(review.not_for(record, place.ref))
    new = place.put(raw, record)
    old = review.section(raw) if place.pr is not None else review.note_section(raw, place.commit)
    print(f"board-review-record.py: replacing the view of {place.ref}; the section read:\n{old}", file=sys.stderr)
    place.write(new)
    print(f"wrote review record: repair on {place.ref}")
    return 0


def _write_parser(command: str) -> Parser:
    ap = Parser(prog=f"board-review-record.py {command}", description=__doc__,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pr", metavar="OWNER/REPO#N", help="the pull request whose body holds the record")
    ap.add_argument("--note", metavar="PATH", help="the note file holding a commit's record (with --commit)")
    ap.add_argument("--commit", metavar="OWNER/REPO@SHA", help="the commit straight to main (with --note)")
    if command != "repair":
        ap.add_argument("--replace-old", action="store_true",
                        help="replace a section that is no record (an old-form one), printing it on stderr first")
    if command == "round":
        ap.add_argument("--round", type=int, required=True, metavar="N", help="the round's number, 0 for the reference reviewer")
        ap.add_argument("--reports", nargs="+", required=True, metavar="FILE", help="each reviewer's report, one for each")
        ap.add_argument("--judgments", required=True, metavar="FILE", help="Claude's judgments, JSON (a run may carry an `ordinal`, 1 by default, for a second, independent reviewer of the same reviewer and scope)")
        ap.add_argument("--repo-root", action="append", default=[], metavar="OWNER/REPO=PATH",
                        help="the checkout of another repository, for its documents' sizes")
        ap.add_argument("--base", metavar="REV", help="default: the merge base with origin/main, or SHA^ with --commit")
        ap.add_argument("--head", metavar="REV", help="default: HEAD, or SHA with --commit")
    elif command == "owner":
        group = ap.add_mutually_exclusive_group(required=True)
        group.add_argument("--not-reviewed", action="store_true")
        group.add_argument("--none", action="store_true", help="the owner reviewed and found nothing")
        group.add_argument("--finding", nargs=2, metavar=("RULE", "TEXT"))
        ap.add_argument("--count", type=int, default=1, metavar="N")
        ap.add_argument("--after-merge", metavar="YYYY-MM-DD", help="with --finding: it came after the merge")
    elif command == "recorded-on":
        ap.add_argument("--holder", required=True, metavar="OWNER/REPO#N", help="the pull request holding the review")
    elif command == "none-owed":
        ap.add_argument("--reason", required=True)
    return ap


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in COMMANDS[1:]:
        return check(argv[1:] if argv and argv[0] == "check" else argv)
    command = argv[0]
    ap = _write_parser(command)
    args = ap.parse_args(argv[1:])
    if args.pr is not None and not PR_REF.fullmatch(args.pr):
        ap.error(f"--pr takes OWNER/REPO#N, not {args.pr!r}")
    if args.commit is not None and not COMMIT_REF.fullmatch(args.commit):
        ap.error(f"--commit takes OWNER/REPO@SHA with the whole 40-character SHA, not {args.commit!r}")
    if args.pr is not None and args.note is not None:
        owner_after_merge = command == "owner" and args.finding and args.after_merge is not None
        if args.commit is not None or not (owner_after_merge or command == "repair"):
            ap.error("--note goes with --pr only for owner --finding ... --after-merge ... and for repair, "
                     "which then work on the note's `- OWNER/REPO#N` bullet; "
                     "otherwise it goes with --commit OWNER/REPO@SHA, without --pr")
    elif (args.pr is None) == (args.note is None and args.commit is None) or (args.pr is None and (args.note is None or args.commit is None)):
        ap.error("give --pr OWNER/REPO#N, or --note PATH with --commit OWNER/REPO@SHA")
    if command == "owner":
        if args.after_merge is not None and not args.finding:
            ap.error("--after-merge goes with --finding")
        if args.count != 1 and not args.finding:
            ap.error("--count goes with --finding")
        if args.after_merge is not None and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.after_merge):
            ap.error("--after-merge takes YYYY-MM-DD")
    if command == "recorded-on" and not PR_REF.fullmatch(args.holder):
        ap.error(f"--holder takes OWNER/REPO#N, not {args.holder!r}")
    try:
        return write(command, args)
    except review.RecordError as exc:
        print(f"board-review-record.py {command}: refused, nothing written: {exc}", file=sys.stderr)
        return EX_BUSINESS
    except Refusal as exc:
        print(f"board-review-record.py {command}: refused, nothing written: {exc}", file=sys.stderr)
        return exc.status
    except AfterPivot as exc:
        print(f"board-review-record.py {command}: {exc}", file=sys.stderr)
        return EX_ERRORS
    except Unavailable as exc:
        print(f"board-review-record.py {command}: not written: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
