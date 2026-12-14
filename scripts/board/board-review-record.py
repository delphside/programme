#!/usr/bin/env python3
"""board-review-record.py — the review record's check, and the helper that writes it.

    board-review-record.py [check] ...      what the section leaves the digest unable to read (below)
    board-review-record.py round ...        add a Round from the reviewers' reports and Claude's judgments
    board-review-record.py owner ...        set the owner's result, or add one of his findings
    board-review-record.py recorded-on ...  record this change on the review another holds
    board-review-record.py none-owed ...    record that this change owes no rounds

With no command it is `check`, exactly as it was. Each write command takes `--pr OWNER/REPO#N`,
or `--note PATH --commit OWNER/REPO@SHA` for a commit straight to `main` (its record is under the
note's top-level `- OWNER/REPO@SHA` bullet, indented two spaces, the bullet added at the end where
absent); `-h` after a command says the rest. A write reads the body by REST, replaces or adds
the `## Review rounds` section, keeps every other byte, and writes it back by REST. It refuses,
writing nothing and exiting 2, with a reason, and exits 75 where a retry may work. `round`:

    round --round N --reports FILE... --judgments FILE [--repo-root OWNER/REPO=PATH ...] [--base REV] [--head REV]

  Each report ends with a ```json review-findings block (docs/1.1 *The review record*); the
  judgments file is JSON, `{"documents": [...], "runs": [...], "findings": [...]}`: `documents`
  the first time a path appears (`path`, `change`, `type`, `kind`, `last_review`, `terms_added`),
  `runs` (`reviewer`, `scope`, `tokens` as a whole number, `runs`, and `report`, a report's file name, where the reviewer has several), `findings` each with `from`, a
  list of `[reviewer, id]` pairs and optionally `rule`, `text`, `document`, `count`, `caused_by` (an
  id, `"owner"`, or `"#<index>"`, the 0-based place of another entry of this list), `on_resume`,
  `missed_in`. Only the findings listed are recorded. A reviewer may give several reports (one per document, say): a `from` id is then `<report file name>#<id>`, a plain id is refused, and each run names its report. `words`, `lines`
  and `places` are measured: the file at `--head` (default `HEAD`), and `git diff -U0 BASE...HEAD`,
  in the current directory for this change's documents and in the `--repo-root` checkout for
  another repository's (where `--base` and `--head` are the defaults); `--base` defaults to the
  merge base with `origin/main`. Existing documents are measured again.

    owner (--not-reviewed | --none | --finding RULE TEXT [--count N]) [--after-merge YYYY-MM-DD]
    owner --pr OWNER/REPO#N --finding RULE TEXT [--count N] --after-merge YYYY-MM-DD --note PATH
                                            also writes the record under the note's `- OWNER/REPO#N`
                                            bullet, after the pull request is written
    recorded-on --holder OWNER/REPO#N       also adds this change to the holder's changes, written first
    none-owed --reason TEXT

The check:

    board-review-record.py < body-file                  # a pull request body on stdin
    board-review-record.py --pr OWNER/REPO#N            # the body, read through GitHub's REST API,
                                                        # from an application's checkout, whose
                                                        # profile sets the read's time limit
    board-review-record.py --files-from PATH ...        # the paths the pull request changes, one per
                                                        # line (blank lines ignored); with --pr and
                                                        # no --files-from they are read through REST
    board-review-record.py --exit-code ...              # exit 1 when it finds anything

Reads the section through the review model (`board/review.py`), which takes one
form: a `<!-- review-record {json} -->` data block first in the `## Review
rounds` section, then a blank line, then the view the model renders from it
(docs/1.1 *The review record*). It prints one line per finding, `WARN review
record: <finding>`, or `ok review record` when there is none. It refuses a
section with no data block or with two, text before the block, data that is
not valid JSON, is of another `version` than 1 or is not the model (an unknown,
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

It changes nothing, so it has no pivot.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile  # noqa: E402
from board.cli import EX_TEMPFAIL, PR_REF, REPO, Parser  # noqa: E402
from board import review  # noqa: E402
from board.sources import Unavailable, pull_files, rest_get, rest_patch, run_detached  # noqa: E402

COMMANDS = ("check", "round", "owner", "recorded-on", "none-owed")
COMMIT_REF = re.compile(rf"({REPO})@([0-9a-f]{{40}})")
GIT_TIMEOUT = 60


def _body(pr: str | None) -> str:
    """The body to judge: stdin, or the pull request's through REST."""
    if pr is None:
        return sys.stdin.read()
    owner, name, number = PR_REF.fullmatch(pr).groups()
    data = rest_get(f"repos/{owner}/{name}/pulls/{number}")
    if data is None:
        raise Unavailable(f"there is no pull request {pr}")
    return data.get("body") or ""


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
    ap.add_argument("--exit-code", action="store_true", help="exit 1 when it finds anything")
    args = ap.parse_args(argv)
    if args.pr is not None and not PR_REF.fullmatch(args.pr):
        ap.error(f"--pr takes OWNER/REPO#N, not {args.pr!r}")
    try:
        files = _files(args.pr, args.files_from)
        body = _body(args.pr)
    except Unavailable as exc:
        print(f"board-review-record.py: cannot judge: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2
    problems = review.problems(body, files)
    for problem in problems:
        print(f"WARN review record: {problem}")
    if not problems:
        print("ok review record: the data block reads and its view matches")
    return 1 if problems and args.exit_code else 0


# --------------------------------------------------------------------------
# the write commands
# --------------------------------------------------------------------------

class Refusal(Exception):
    """A write refused for a reason the user can act on."""


class Place:
    """Where a record is kept: a pull request's body, or a commit's bullet in a note file."""

    def __init__(self, pr: str | None, note: str | None, commit: str | None):
        self.pr, self.note, self.commit = pr, note, commit
        self.ref = pr if pr is not None else commit

    def get(self) -> str:
        if self.pr is not None:
            owner, name, number = PR_REF.fullmatch(self.pr).groups()
            data = rest_get(f"repos/{owner}/{name}/pulls/{number}")
            if data is None:
                raise Unavailable(f"there is no pull request {self.pr}")
            return data.get("body") or ""
        try:
            path = Path(self.note)
            return path.read_text(encoding="utf-8") if path.exists() else ""
        except (OSError, UnicodeDecodeError) as exc:
            raise Unavailable(f"cannot read the note {self.note}: {exc}") from exc

    def record(self, raw: str):
        return review.current(raw) if self.pr is not None else review.current_note(raw, self.commit)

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
        raise Refusal(f"git could not run in {cwd}: {exc}") from exc
    if run.returncode != 0:
        raise Refusal(f"git {' '.join(args[:2])} failed in {cwd}: {run.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return run.stdout


def measure(cwd: Path, path: str, base: str | None, head: str) -> tuple[int, int, int]:
    """(words, lines, places) of a document: `wc -w` of the file at `head`; the lines added plus
    removed, and the `@@` hunks, of `git diff -U0 BASE...HEAD -- path`."""
    words = len(_git(cwd, "show", f"{head}:{path}").split())
    base = base or _git(cwd, "merge-base", "origin/main", head).decode().strip()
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
    """The checkout of a document's change, and whether it is this change's own."""
    repo = re.split(r"[#@]", change)[0]
    if change == mine:
        return Path("."), True
    if repo in roots:
        return roots[repo], False
    if repo == re.split(r"[#@]", mine)[0]:
        return Path("."), True
    raise Refusal(f"a document belongs to {change}, whose checkout is not given: add --repo-root {repo}=PATH")


def _read_json(path: str, what: str):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise Refusal(f"cannot read {what} {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise Refusal(f"{what} {path} is not JSON: {exc.msg} (at character {exc.pos})") from exc


def _round(place: Place, raw: str, record, args) -> object:
    reports = []
    for path in args.reports:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise Refusal(f"cannot read the report {path}: {exc}") from exc
        try:
            reports.append(replace(review.parse_report(text), name=Path(path).name))
        except review.RecordError as exc:
            raise Refusal(f"report {path}: {exc}") from exc
    judgments = review.parse_judgments(_read_json(args.judgments, "the judgments"))
    roots = _roots(args.repo_root)
    measures = {}
    for path, change in review.measure_targets(record, judgments):
        cwd, mine = _checkout(change, place.ref, roots)
        measures[path] = measure(cwd, path, args.base if mine else None, args.head if mine else "HEAD")
    return review.add_round(record, place.ref, args.round, reports, judgments, measures)


def _holder_write(holder: str, record_for) -> tuple[Place, str, str]:
    """The holder's place, its body, and the body with `record_for(its record)` in its section."""
    place = Place(holder, None, None)
    raw = place.get()
    return place, raw, place.put(raw, record_for(place.record(raw)))


def write(command: str, args) -> int:
    place = Place(args.pr, args.note, args.commit)
    raw = place.get()
    record = place.record(raw)
    if command == "round":
        new_record = _round(place, raw, record, args)
    elif command == "owner":
        if args.finding:
            new_record = review.add_owner_finding(record, args.finding[0], args.finding[1], args.count, args.after_merge)
        else:
            new_record = review.set_owner(record, "not reviewed" if args.not_reviewed else "reviewed, none")
    elif command == "none-owed":
        new_record = review.none_owed(record, place.ref, args.reason)
    else:
        new_record = review.recorded_on(record, place.ref, args.holder)
    new = place.put(raw, new_record)
    if command == "recorded-on":
        holder, holder_raw, holder_new = _holder_write(args.holder, lambda r: review.add_change(r, place.ref))
        if holder_new != holder_raw:
            holder.write(holder_new)
        try:
            place.write(new)
        except Unavailable:
            if holder_new != holder_raw:      # the holder lists this change and this one is not recorded: undo it
                try:
                    holder.write(holder_raw)
                except Unavailable:
                    print(f"board-review-record.py: {args.holder} now lists {place.ref} and could not be put back; "
                          "restore its body by hand", file=sys.stderr)
            raise
    elif args.pr is not None and args.note is not None:
        # an owner finding after a merge in an earlier week: the pull request first, then the digest's note
        note = Place(None, args.note, args.pr)
        note_raw = note.get()
        note_new = note.put(note_raw, new_record)
        place.write(new)
        note.write(note_new)
    else:
        place.write(new)
    print(f"wrote review record: {command} on {place.ref}")
    return 0


def _write_parser(command: str) -> Parser:
    ap = Parser(prog=f"board-review-record.py {command}", description=__doc__,
                formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pr", metavar="OWNER/REPO#N", help="the pull request whose body holds the record")
    ap.add_argument("--note", metavar="PATH", help="the note file holding a commit's record (with --commit)")
    ap.add_argument("--commit", metavar="OWNER/REPO@SHA", help="the commit straight to main (with --note)")
    if command == "round":
        ap.add_argument("--round", type=int, required=True, metavar="N", help="the round's number, 0 for the reference reviewer")
        ap.add_argument("--reports", nargs="+", required=True, metavar="FILE", help="each reviewer's report, one for each")
        ap.add_argument("--judgments", required=True, metavar="FILE", help="Claude's judgments, JSON")
        ap.add_argument("--repo-root", action="append", default=[], metavar="OWNER/REPO=PATH",
                        help="the checkout of another repository, for its documents' sizes")
        ap.add_argument("--base", metavar="REV", help="default: the merge base with origin/main")
        ap.add_argument("--head", default="HEAD", metavar="REV")
    elif command == "owner":
        group = ap.add_mutually_exclusive_group(required=True)
        group.add_argument("--not-reviewed", action="store_true")
        group.add_argument("--none", action="store_true", help="the owner reviewed and found nothing")
        group.add_argument("--finding", nargs=2, metavar=("RULE", "TEXT"))
        ap.add_argument("--count", type=int, default=1, metavar="N")
        ap.add_argument("--after-merge", metavar="YYYY-MM-DD", help="with --finding: it came after the merge")
    elif command == "recorded-on":
        ap.add_argument("--holder", required=True, metavar="OWNER/REPO#N", help="the pull request holding the review")
    else:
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
        if args.commit is not None or command != "owner" or not args.finding or args.after_merge is None:
            ap.error("--note goes with --pr only for owner --finding ... --after-merge ...; "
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
    if command == "recorded-on" and not review._PR_REF.fullmatch(args.holder):
        ap.error(f"--holder takes OWNER/REPO#N, not {args.holder!r}")
    try:
        return write(command, args)
    except (review.RecordError, Refusal) as exc:
        print(f"board-review-record.py {command}: refused, nothing written: {exc}", file=sys.stderr)
        return 2
    except Unavailable as exc:
        print(f"board-review-record.py {command}: not written: {exc}", file=sys.stderr)
        return EX_TEMPFAIL if exc.transient else 2


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
