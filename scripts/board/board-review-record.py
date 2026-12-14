#!/usr/bin/env python3
"""board-review-record.py — what a pull request's *Review rounds* section leaves the digest unable to read.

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
(`digest.owes_no_rounds`, from the programme file's `review_record`) and is a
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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile  # noqa: E402
from board.cli import EX_TEMPFAIL, PR_REF, Parser  # noqa: E402
from board import review  # noqa: E402
from board.sources import Unavailable, pull_files, rest_get  # noqa: E402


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


def main(argv: list[str]) -> int:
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


if __name__ == "__main__":
    raise SystemExit(profile.run(main, sys.argv[1:]))
