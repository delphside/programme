#!/usr/bin/env python3
"""board-check.py — R4: is each issue complete for its type and step?

The first piece of the board model, built beside the existing scripts rather
than replacing them. Nothing retires until the model is trusted.

    programme/scripts/board/board-check.py                 # every open issue with something missing
    programme/scripts/board/board-check.py --all           # every obligation, met or not
    programme/scripts/board/board-check.py 383             # one issue
    programme/scripts/board/board-check.py --exit-code     # non-zero if anything is missing
    programme/scripts/board/board-check.py --vocabulary    # does each field and option the tooling matches still exist?
    programme/scripts/board/board-check.py --vocabulary -v # the same, saying so when all do, and what it skipped

Reports and does not refuse. Thirty-four obligations exist and twenty-eight are
enforceable today; the rest answer **not checked**, which is not a pass. A
gate refuses and work stops; a check reports and a person decides, and this is
the second until the diff against the old scripts has been quiet.

Exit statuses. 0: the report ran (with `--exit-code`, nothing missing). 1: with
`--exit-code`, something is missing; also, before this is mapped, a missing live
programme checkout or an uncaught crash. 2: a source did not answer, so nothing
was checked, which is not a pass. 70: a profile that cannot be read
(`ProfileError`). `--vocabulary` follows the same and prints nothing on a pass
unless `-v`.

Design: programme/records/2.5-changes/programme-tooling/383-one-board-model/
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile                 # noqa: E402
from board.report import render          # noqa: E402
from board.branches import check as check_branches
from board.branches import render as render_branches
from board.branches import named_numbers
from board.context import render_findings as render_context
from board.context import missing_members, stale, undeclared_links, wanted_titles
from board.milestone import carried
from board.milestone import render as render_milestone
from board.milestone import unbuilt
from board.model import PROJECT_STATE, classify
from board.overtaken import candidates
from board.overtaken import check as check_overtaken
from board.overtaken import render as render_overtaken
from board.release import outstanding as tests_outstanding
from board.release import render as render_tests
from board.size import oversized, size_of
from board.size import render as render_size
from board.repo import last_release_at, mentions_on
from board.vocabcheck import check as check_vocabulary
from board.vocabcheck import render as render_vocabulary
from board.sources import (Unavailable, fetch, issue_field_names, issues_by_number,
                           issues_in_full, project_field_names, remote_branches,
                           step_ages)  # noqa: E402
from board.vocabulary import (PROJ_POST_DEPLOYMENT, TYPE_PULL_REQUEST)  # noqa: E402


def _app_version() -> str | None:
    """The version being built, which names the milestone under construction:
    read where the technical profile's `versions.app` says. An application whose profile
    has no `versions.app` table has no milestone under construction: the sections
    that name one are left out."""
    if not profile.technical().has_table("versions.app"):
        return None
    return profile.current_version("app")


def vocabulary_main(args) -> int:
    """`--vocabulary`: the names the tooling matches, against the live fields.
    Only this section runs: it reads fields, not the board. A source that does
    not answer (GraphQL is refused to a cloud session) is *not checked*, exit 2,
    as the report's other unreachable sources are; it is never a pass."""
    try:
        issue_fields = issue_field_names()
        if not issue_fields:
            # An unreadable list and an empty one look the same from here.
            raise Unavailable("GitHub returned no issue fields")
        found = check_vocabulary(issue_fields, project_field_names())
    except Unavailable as exc:
        print(f"vocabulary: not checked — {exc}", file=sys.stderr)
        return 2
    text = render_vocabulary(found, verbose=args.verbose)
    if args.no_colour:
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    if text:
        print(text)
    return 1 if (args.exit_code and found) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("issue", nargs="?", type=int, default=None,
                    help="one issue number; omit for the whole board")
    ap.add_argument("--all", action="store_true",
                    help="show every obligation, not only what is missing")
    ap.add_argument("--closed", action="store_true",
                    help="read closed issues instead of open ones")
    ap.add_argument("--exit-code", action="store_true",
                    help="exit non-zero when something is missing")
    ap.add_argument("--no-colour", action="store_true",
                    help="plain text, for a caller that captures the output")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="with --vocabulary: say so when every name exists, and what was not checked")
    ap.add_argument("--vocabulary", action="store_true",
                    help="check each field and option name the tooling matches "
                         "(board/vocabulary.py) still exists in GitHub, and nothing else")
    args = ap.parse_args(argv)

    if args.vocabulary:
        return vocabulary_main(args)

    started = time.time()
    try:
        snapshot = fetch(states="CLOSED" if args.closed else "OPEN")
    except Unavailable as exc:
        # A source that did not answer is not a clean bill of health.
        print(f"cannot say: {exc}", file=sys.stderr)
        return 2

    text, failing = render(snapshot, args.issue, args.all)

    # **R9, and only for the whole board.** Asked about one issue, the branches
    # are not the question; printing them anyway is how a report starts being
    # skimmed. A branch source that cannot answer is reported, not silently
    # treated as no branches -- the distinction the whole module keeps.
    if args.issue is None:
        try:
            names = remote_branches()
            board = {i.number: i for i in snapshot.issues}
            # Only the numbers the branches name, and only those the open
            # snapshot does not already hold. Fetching the whole closed board
            # for this took the report from 3.4s to 15s.
            wanted = [n for n in named_numbers(names) if n not in board]
            board.update(issues_by_number(wanted))
            found = check_branches(names, board)
            text += "\n\n" + render_branches(found, len(names))
            failing = failing or bool(found)
        except Unavailable as exc:
            text += f"\n\n  branches: cannot say — {exc}"

        # A shipped project still open when the next release went out. Moved
        # here from `verify.sh`'s `check_reviews`, which asked GitHub twice for
        # what the model already holds -- the second of those calls, per issue,
        # is the same timeline read `step_ages` does.
        try:
            typed = [classify(raw) for raw in snapshot.issues]
            wanted = [(i.number, PROJECT_STATE, PROJ_POST_DEPLOYMENT)
                      for i in candidates(typed)]
            ages = step_ages(wanted) if wanted else {}
            now = time.time()
            shipped_at = {n: now - days * 86400.0 for n, days in ages.items()}
            found = check_overtaken(typed, shipped_at, last_release_at())
            text += "\n\n" + render_overtaken(found)
            failing = failing or bool(found)
        except Unavailable as exc:
            text += f"\n\n  overtaken: cannot say — {exc}"

        # What the milestone being built still owes. Moved from `verify.sh`'s
        # `check_approach`, which asked GitHub for the milestone's projects,
        # then each body, then each one's sub-issues to tell a parent from a
        # package -- all of it in the snapshot already.
        version = _app_version()
        if version:
            promised = tests_outstanding(typed, version)
            text += "\n\n" + render_tests(promised, version)
            failing = failing or bool(promised)

            # Whether the milestone carries only work that exists. Moved from
            # `verify.sh`'s `check_milestone`, which asked GitHub for the
            # milestone, then per issue for its sub-issues and its parent.
            #
            # **The one section here that joins the board to git**, so it is
            # the one whose answer can be wrong without looking wrong: an
            # issue with no commit reads exactly like an issue whose commits
            # were not counted. `repo.mentions_on` therefore counts as the
            # release gate does (`release.milestone_gate`): the same trailers,
            # merges included, and reverts through `repo.reverted_in`.
            # Over the whole of `main`, where the gate counts from the release
            # production runs. A revert naming an ambiguous prefix cannot be
            # read, so the section says it cannot say.
            try:
                rows = carried(typed, version, mentions_on().count)
                text += "\n\n" + render_milestone(rows, version)
                failing = failing or bool(unbuilt(rows))
            except Unavailable as exc:
                text += f"\n\n  milestone: cannot say — {exc}"

        # R10 and R11: the generated header, and the dependencies it shows.
        # Titles outside the open board are fetched only for the numbers a
        # dependency names, for the same reason R9 fetches only its handful.
        try:
            typed = [classify(raw) for raw in snapshot.issues]
            board = {i.number: i for i in typed}
            # The same closed packages board-context.py writes into a header,
            # or every header naming one would read as stale here.
            board.update({n: classify(r) for n, r in
                          issues_in_full(missing_members(board)).items()})
            titles = {n: i.title for n, i in board.items()}
            missing = [n for n in wanted_titles(typed) if n not in titles]
            titles.update({n: r.title for n, r in issues_by_number(missing).items()})
            stale_found = stale(board, titles)
            links = undeclared_links(board)
            text += "\n\n" + render_context(stale_found, links)
            failing = failing or bool(stale_found) or bool(links)
        except Unavailable as exc:
            text += f"\n\n  context: cannot say — {exc}"

        # Issue bodies over the size limit (the programme's docs/1.5), the
        # documents' measure applied to the board. A measure, so it never sets
        # `failing`: the weekly document-review proposes the restructure.
        # Open issues only: a closed issue is history and is not edited.
        if not args.closed:
            bodies = [(r.title if r.title.startswith(f"#{r.number} ") else f"#{r.number} {r.title}",
                       size_of(r.body))
                      for r in snapshot.issues if r.issue_type != TYPE_PULL_REQUEST]
            text += "\n\n" + render_size(oversized(bodies), "issue bodies")

    # Stripped at the boundary rather than threaded through the renderer:
    # nineteen call sites would each have to remember, and one that forgot
    # would put escape codes into a caller's captured output.
    if args.no_colour:
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    print(text)
    print(f"\033[2mfetched in {snapshot.window:.1f}s, "
          f"reported in {time.time() - started:.1f}s total\033[0m")

    return 1 if (args.exit_code and failing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
