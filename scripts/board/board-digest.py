#!/usr/bin/env python3
"""board-digest.py — D54's weekly digest.

    programme/scripts/board/board-digest.py                      # the last seven days, printed
    programme/scripts/board/board-digest.py --since <tag>        # since a tag, sha or date
    programme/scripts/board/board-digest.py --write              # <PROGRAMME_DIR>/records/2.4-weekly-digest/PRG_WD_<year>_W<week>.md

The brake's two measures, what landed, what was deleted, and anything decided
that the owner might have decided differently. #382 asked for an issue comment
a week; since 2026-09-27 it is a report file, the `weekly-digest` activity in
the programme's docs/1.4, whose report docs/1.11 defines, under CLAUDE.md's rule for reports the programme produces on a
cadence. Owner: the file, not the comment, so the series outlives #382.

Three of the four parts are derived from git and the board. The fourth is a
judgement about someone else's preferences, so `--decided` supplies it and an
empty one says it was not written rather than that there was nothing.

`--write` also checks, after it has written, for an open pull request of the
programme's repository (`programme.repository`) that changes or names, on its
`Claims:` line (`board/claims.py`), the report it wrote: its notes are not in the
report until it merges. It prints one `WARN` line to stderr for each, and a
hint: once it has merged, pull `main` into the live checkout, then delete the
report and run `--write` again, which is allowed while it is still in review.
A pull request that cannot be read is said on stderr too, never passed over in
silence. It is a check that reports: the report is written and the exit status
is 0 either way. Without `--write` it reads no pull requests for this.

The registers (records/2.7) are read from, and the digests written to, the live
checkout (`PROGRAMME_DIR`), both through `records.py`.

Design: programme/records/2.5-changes/programme-tooling/383-one-board-model/
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from board import profile, records  # noqa: E402
from board.claims import against  # noqa: E402
from board.digest import (build, draft, elsewhere, notes_for_write, render, report_code,  # noqa: E402
                          window_start, without_section)
from board.sources import (Unavailable, changed_files, fetch, merged_pull_requests, open_pull_requests,  # noqa: E402
                           open_pulls, removed_files, visibility)


def claiming(report: str) -> list[str]:
    """The lines to warn with: one for each open pull request of the programme's
    repository that changes or names `report` (a path in that repository), then
    a hint; or one line saying the pull requests could not be read."""
    repository = profile.programme_file().string("programme.repository")
    try:
        pulls = open_pulls(repository)
    except Unavailable as exc:
        return [f"board-digest: WARN could not check for open pull requests in {repository} claiming "
                f"{report}, so its notes may not be in this report: {exc}"]
    lines = [f"board-digest: WARN {pull.ref} {pull.title} names or changes {report}: "
             "its notes are not in this report until it merges"
             for pull, _ in against([report], pulls)]
    if lines:
        lines.append(f"board-digest: WARN once they have merged, pull main into the live checkout, "
                     f"then delete {report} and run --write again")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default=str(date.today() - timedelta(days=7)),
                    help="tag, sha or YYYY-MM-DD (default: %(default)s)")
    ap.add_argument("--decided", action="append", metavar="TEXT",
                    help="a judgement call the owner might have made "
                         "differently; repeatable")
    ap.add_argument("--write", action="store_true",
                    help="write it to records/2.4-weekly-digest/ in the live checkout for this ISO week")
    args = ap.parse_args(argv)

    # Before the board is fetched: no point asking GitHub for a digest that has
    # nowhere to go. Both need the live checkout.
    reports = records.weekly_digests() if args.write else None
    registers_file = records.improvement_registers()

    try:
        # Pull requests are excluded: the share is about issues on the board.
        # Bodies and pull requests: what is waiting on the owner reads both.
        open_snapshot = fetch("OPEN", with_bodies=True, with_pull_requests=True)
        # Bodies, for each closed issue's lessons learnt.
        closed = fetch("CLOSED", with_bodies=True, with_pull_requests=False)
    except Unavailable as exc:
        print(f"cannot say: {exc}", file=sys.stderr)
        return 2

    # Whether each repository is private, read once for everything below.
    own = profile.repository_name()
    seen = visibility([own, *profile.watched_repositories()])
    private = [r for r, is_private in seen.items() if is_private is not False]
    # The week's review rounds. A search that does not answer is reported in
    # the digest, not read as a week with no reviews.
    try:
        merged = merged_pull_requests(window_start(args.since), seen)
    except Unavailable:
        merged = None
    # What the other repositories' merged pull requests removed: one read each.
    removed, removed_unread = removed_files(elsewhere(merged or ()))
    # The files of the pull requests with no record of their own, which may owe
    # none (docs/1.1): a read each, for those only. One unread stays unrecorded.
    changed, changed_unread = changed_files(without_section([p for p in merged or () if not p.private]))

    # Pull requests waiting on the owner in the programme's and every other
    # repository the programme file names. This application's are in the snapshot.
    other_prs, unread = {}, []
    for repository in profile.watched_repositories():
        if repository == own:
            continue
        try:
            other_prs[repository] = open_pull_requests(repository)
        except Unavailable:
            unread.append(repository)

    registers = registers_file.read_text()
    digest = build(open_snapshot, closed, since=args.since, registers=registers,
                   merged_prs=merged, other_prs=other_prs, unread=unread,
                   removed=removed, removed_unread=removed_unread, changed=changed,
                   changed_unread=changed_unread,
                   private_repositories=private,
                   unread_repositories=merged.unread if merged is not None else ())
    text = render(digest, args.decided)

    if args.write:
        # Named for the ISO week it closes, like a capacity plan names its month.
        today = date.today()
        code = report_code(today)
        path = reports / f"{code}.md"
        notes = notes_for_write(path.read_text() if path.exists() else None)
        if notes is None:
            print(f"board-digest: {path.relative_to(records.live())} is written; "
                  "delete it to regenerate one still in review", file=sys.stderr)
            return 1
        text = render(digest, args.decided, notes)
        path.parent.mkdir(parents=True, exist_ok=True)
        heading, rest = text.split("\n", 1)
        path.write_text(f"{heading}\n\n`{code}`\n{rest}\n")
        # And next week's draft, for the notes (the programme's docs/1.11).
        ncode = report_code(today + timedelta(days=7))
        npath = reports / f"{ncode}.md"
        if not npath.exists():
            npath.write_text(draft(ncode, (today + timedelta(days=1)).isoformat()))
        print(path.relative_to(records.live()))
        print(npath.relative_to(records.live()))
        for line in claiming(path.relative_to(records.live()).as_posix()):
            print(line, file=sys.stderr)
        return 0

    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
